"""Simulated learners + ablation of the memory: none vs sql vs vector.

An LLM plays each learner in eval/datasets/sim_learners.json. Every learner has a fixed list of
recurring mistakes (the ground truth) and some facts about their life. The learners talk to the real
backend code (text only), due cards are reviewed between sessions, and the script then measures:

- true-mistake elicitation: share of the learner's real recurring mistakes (the ground truth in
  sim_learners.json, the same list in every mode) that the conversation made the learner use (LLM
  judge). This is the metric to compare modes: "none" has no planner targets, but the same mistakes.
- remembered-mistake elicitation: the same, but only for mistakes that the learner really made AND the
  extractor found in an earlier session. Memory cannot bring back a mistake the app never recorded.
- planner-target elicitation: share of the planner's own targets the learner had to use (none: n/a)
- memory references per session, and how many were invented (LLM judge, checked against the facts)
- fragmentation: distinct rule texts vs concepts vs true recurring mistakes (closer to 1x = better)
- latency of the memory step and of the LLM step per turn

Fair comparison:
- Session 1 cannot depend on the memory (there is none yet), so it is run ONCE per learner and copied to
  every mode. Otherwise one mode can start with more recorded mistakes than another by pure luck.
- Session 1 is scripted (first_session in sim_learners.json): each learner makes each of their mistakes
  twice. A free simulated learner often makes none, and then there is nothing to remember. Sessions 2+
  are free. --start simulated brings back the free session 1.
- One day passes after every session (pass_a_day). Flashcards come due in real time, and the modes run one
  after the other, so otherwise the last mode would start with more due cards than the first.
- --repeats runs the whole experiment again with a new session 1. The LLM is not deterministic, so one run
  is an anecdote: the differences between modes are reported with a bootstrap 95% interval.
- Transcripts are saved, and sessions where the test could not work are counted (the learner made none of
  their mistakes, the extractor missed them all, or nothing was remembered yet).

Modes (config.MEMORY_MODE):
  none   = no targets, no memory          (lower baseline)
  sql    = old behaviour: last summary, weak points grouped by identical rule text
  vector = concept grouping + retrieved memories (the full system)

Usage (from repo root):
  python eval/simulate.py                         # 3 modes x all learners x 4 sessions x 6 turns
  python eval/simulate.py --repeats 5             # the same 5 times, for numbers worth reporting
  python eval/simulate.py --sessions 2 --turns 4 --modes vector   # quick check
Each run costs roughly a cent per session (text only, small model). Results go to eval/results/.
"""
import argparse
import asyncio
import json
import random
import re
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import api  # noqa: E402
import config  # noqa: E402
from cards import scheduler  # noqa: E402
from data import db  # noqa: E402
from memory import store  # noqa: E402
from schemas import LearnerCreate, ReviewAnswer, SessionEnd, SessionStart  # noqa: E402
from tutor import conversation, llm  # noqa: E402
from voice import tts  # noqa: E402

from fsrs import Scheduler  # noqa: E402

EVAL_DIR = ROOT / "eval"
SCENARIOS = ["telling a friend about your weekend", "ordering at a restaurant", "renting a flat",
             "free conversation", "asking for directions"]


def load_eval_prompt(name: str, /, **variables) -> str:
    return (EVAL_DIR / "prompts" / f"{name}.md").read_text(encoding="utf-8").format(**variables)


def learner_says(profile: dict, session_id: int) -> str:
    """The simulated learner's next message. The tutor's lines are the 'user' side for this LLM."""
    system = load_eval_prompt(
        "sim_learner", name=profile["name"], native_language=profile["native_language"], level=profile["level"],
        facts="\n".join(f"  - {f}" for f in profile["facts"]),
        mistakes="\n".join(f"  - {m['description']}" for m in profile["mistakes"]))
    swap = {"tutor": "user", "user": "assistant"}
    history = [{"role": swap[m["role"]], "content": m["text"]} for m in db.get_messages(session_id)]
    return llm.call_llm([{"role": "system", "content": system}] + history).strip()


def earlier_sessions(learner_id: int, before_session: int) -> str:
    """What the learner said and the summaries of earlier sessions, for the judge."""
    parts = []
    for s in db.query("SELECT id, scenario, summary FROM sessions WHERE learner_id = ? AND id < ? ORDER BY id",
                      (learner_id, before_session)):
        said = [m["text"] for m in db.get_messages(s["id"]) if m["role"] == "user"]
        parts.append(f"Session '{s['scenario']}': learner said: " + " / ".join(said) +
                     (f"\nSummary: {s['summary']}" if s["summary"] else ""))
    return "\n".join(parts) or "(none)"


def judge_targets(planner_targets: list[str], profile: dict) -> list[str]:
    """Planner targets ([P]) plus the learner's true recurring mistakes ([M:key]), judged together."""
    return ([f"[P] {t}" for t in planner_targets] +
            [f"[M:{m['key']}] {m['description']}" for m in profile["mistakes"]])


def true_mistake_key(label: str, keys: set[str]) -> str | None:
    """The learner's mistake a judge label refers to, or None (it is a planner target). See split_verdict."""
    label = label.strip().strip("[]").strip()
    if label.upper().startswith("P]") or label.upper().startswith("P "):
        label = label[2:].strip()
    key = label[2:] if label.upper().startswith("M:") else label
    key = key.split("]")[0].strip()
    return key if key in keys else None


def true_by_key(verdict: dict, mistake_keys: list[str]) -> dict[str, bool]:
    """Which of the learner's true mistakes the conversation elicited. Each true mistake counts once."""
    true: dict[str, bool] = {}
    for t in verdict.get("targets", []):
        key = true_mistake_key(str(t.get("target", "")), set(mistake_keys))
        if key:
            true[key] = true.get(key, False) or t.get("elicited") is True
    return true


def split_verdict(verdict: dict, mistake_keys: list[str], n_planner: int) -> tuple[list[bool], list[bool]]:
    """(planner targets elicited, true mistakes elicited) from the judge's answer.

    The judge does not always copy the labels exactly: a true mistake comes back as "[M:age_avere]",
    "M:age_avere" or just "age_avere". So a label is a true mistake if it names one of the learner's
    mistake keys; everything else is a planner target. Each true mistake counts once, and the planner
    list is cut to the number of planner targets, so neither share can go above 100%."""
    keys = set(mistake_keys)
    planner = [t.get("elicited") is True for t in verdict.get("targets", [])
               if true_mistake_key(str(t.get("target", "")), keys) is None]
    return planner[:n_planner], list(true_by_key(verdict, mistake_keys).values())


def rescore(path: Path, profiles: list[dict]) -> dict:
    """Recompute the summary of a saved run from the stored judge answers (no API calls)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    keys = {p["name"]: [m["key"] for m in p["mistakes"]] for p in profiles}
    for res in data["details"].values():
        for s in res["sessions"]:
            if not s["judge"]:
                continue
            elicited, true_elicited = split_verdict(s["judge"], keys[s["learner"]], s["n_targets"])
            s["elicited"], s["true_elicited"] = sum(elicited), sum(true_elicited)
            s["n_true"] = len(keys[s["learner"]])
    data["summary"] = [summarise(mode, res) for mode, res in data["details"].items()]
    return data


def judge(targets: list[str], profile: dict, transcript: str, earlier: str, model: str) -> dict:
    prompt = load_eval_prompt(
        "judge_session",
        targets="\n".join(f"- {t}" for t in targets) or "(none)",
        facts="\n".join(f"- {f}" for f in profile["facts"]),
        earlier=earlier,
        transcript=transcript)
    try:
        return llm.call_llm_json([{"role": "user", "content": prompt}], model=model)
    except Exception as exc:  # one bad judge answer should not stop a long run
        print(f"      judge failed: {exc}")
        return {}


def normalise(text: str) -> str:
    """For comparing quotes: lower case, one kind of apostrophe, only words and single spaces."""
    text = text.lower().replace("\u2019", "'")
    return " ".join(re.findall(r"[\w']+", text))


def contains(text: str, span: str) -> bool:
    """Whole words only, so that "a" is not found inside "casa"."""
    return bool(span) and f" {span} " in f" {text} "


def mistakes_made(profile: dict, session_id: int, model: str) -> dict[str, list[str]] | None:
    """Which true mistakes the learner really made in this session: {key: [quotes]}. None = judge failed.

    The judge proposes, code decides: a quote counts only if the learner really said those words."""
    lines = [m["text"] for m in db.get_messages(session_id) if m["role"] == "user"]
    prompt = load_eval_prompt(
        "judge_mistakes",
        mistakes="\n".join(f"- {m['key']}: {m['description']}" for m in profile["mistakes"]),
        lines="\n".join(f"- {line}" for line in lines))
    try:
        answer = llm.call_llm_json([{"role": "user", "content": prompt}], model=model)
        items = answer.get("made", [])
    except Exception as exc:
        print(f"      mistake judge failed: {exc}")
        return None
    keys, said = {m["key"] for m in profile["mistakes"]}, [normalise(line) for line in lines]
    made: dict[str, list[str]] = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        key, quote = str(item.get("key", "")).strip(), str(item.get("quote", ""))
        if key in keys and any(contains(line, normalise(quote)) for line in said):
            made.setdefault(key, []).append(quote)
    return made


def mistakes_recorded(made: dict[str, list[str]], originals: list[str]) -> list[str]:
    """The mistakes in `made` that the error extractor also found (same words, or one inside the other)."""
    found = [normalise(o) for o in originals]
    return sorted(key for key, quotes in made.items()
                  if any(contains(normalise(q), o) or contains(o, normalise(q)) for q in quotes for o in found))


def scripted_mistakes(script: list[dict]) -> dict[str, list[str]]:
    """The mistakes in a scripted session, in the same form as mistakes_made (known, so no judge is needed)."""
    made: dict[str, list[str]] = {}
    for line in script:
        made.setdefault(line["key"], []).append(line["quote"])
    return made


def run_session(profile: dict, learner_id: int, number: int, n_turns: int, judge_model: str,
                remembered: set[str], rng: random.Random, script: list[dict] | None = None) -> dict:
    """One session with the current config.MEMORY_MODE, then the reviews a learner does before the next one.

    `remembered`: true mistakes the app recorded in this learner's earlier sessions.
    `script`: the learner's lines, one turn each (n_turns is then not used); None = the LLM plays the learner."""
    keys = [m["key"] for m in profile["mistakes"]]
    scenario = SCENARIOS[(number - 1) % len(SCENARIOS)]
    due_now = api.review_due(learner_id)["due_count"]
    start = api.start_session(SessionStart(learner_id=learner_id, scenario=scenario))
    sid, timings = start["session_id"], []
    for i in range(len(script) if script else n_turns):
        text = script[i]["text"] if script else learner_says(profile, sid)
        turn = asyncio.run(api.session_turn(session_id=sid, text=text, audio=None))
        timings.append(turn["timings_ms"])
    transcript = conversation.transcript_text(sid)
    end = api.end_session(SessionEnd(session_id=sid))

    # Review what is due, like a learner between sessions: ~30% "Again", the rest "Good".
    for card in api.review_due(learner_id)["cards"]:
        api.review_answer(ReviewAnswer(card_id=card["card_id"], rating=1 if rng.random() < 0.3 else 3))

    verdict = (judge(judge_targets(start["targets"], profile), profile, transcript,
                     earlier_sessions(learner_id, sid), judge_model) if number > 1 else {})
    elicited, true_elicited = split_verdict(verdict, keys, len(start["targets"]))
    refs = verdict.get("memory_references", [])
    made = scripted_mistakes(script) if script else mistakes_made(profile, sid, judge_model)
    errors = db.query("SELECT original, correction, rule FROM errors WHERE session_id = ? ORDER BY id", (sid,))
    result = {
        "learner": profile["name"], "session": number, "scenario": scenario, "targets": start["targets"],
        "elicited": sum(elicited), "n_targets": len(start["targets"]),
        "true_elicited": sum(true_elicited), "n_true": len(keys) if verdict else 0,
        "true_elicited_keys": sorted(k for k, yes in true_by_key(verdict, keys).items() if yes),
        "remembered": sorted(remembered),
        "made": made, "recorded": mistakes_recorded(made or {}, [e["original"] for e in errors]),
        "memory_refs": len(refs), "invented": sum(r.get("verdict") == "invented" for r in refs),
        "errors_found": len(end["errors"]), "cards_new": len(end["cards"]),
        "memory_ms": [t.get("memory", 0) for t in timings], "llm_ms": [t["llm"] for t in timings],
        "judge": verdict, "transcript": transcript, "errors": errors,
        "tutor_memory": db.get_session(sid)["memory"], "due_cards": due_now, "scripted": bool(script),
    }
    pass_a_day(learner_id)
    return result


def one_day_earlier(iso: str | None) -> str | None:
    return (datetime.fromisoformat(iso) - timedelta(days=1)).isoformat() if iso else None


def pass_a_day(learner_id: int) -> None:
    """The learner comes back tomorrow: everything in their history moves one day into the past."""
    for card in db.query("SELECT id, due, fsrs_state FROM cards WHERE learner_id = ?", (learner_id,)):
        state = json.loads(card["fsrs_state"])
        state.update({key: one_day_earlier(state.get(key)) for key in ("due", "last_review")})
        db.execute("UPDATE cards SET due = ?, fsrs_state = ? WHERE id = ?",
                   (one_day_earlier(card["due"]), json.dumps(state), card["id"]))
    own_sessions = "session_id IN (SELECT id FROM sessions WHERE learner_id = ?)"
    for table, column, where in (
            ("cards", "created_at", "learner_id = ?"), ("errors", "created_at", "learner_id = ?"),
            ("sessions", "started_at", "learner_id = ?"), ("sessions", "ended_at", "learner_id = ?"),
            ("learner_levels", "changed_at", "learner_id = ?"), ("messages", "created_at", own_sessions),
            ("reviews", "reviewed_at", "card_id IN (SELECT id FROM cards WHERE learner_id = ?)")):
        db.execute(f"UPDATE {table} SET {column} = datetime({column}, '-1 day') WHERE {where}", (learner_id,))


def use_database(folder: Path, mode: str) -> None:
    config.MEMORY_MODE = mode
    db.DB_PATH = folder / "tutor.db"
    store.use_path(folder / "chroma")
    api.startup()


def log_session(label: str, s: dict) -> None:
    made = "?" if s["made"] is None else len(s["made"])
    print(f"   [{label}] {s['learner']} session {s['session']}: due={s['due_cards']} targets={s['n_targets']} elicited={s['elicited']} "
          f"true mistakes={s['true_elicited']}/{s['n_true']} made={made} recorded={len(s['recorded'])} "
          f"remembered before={len(s['remembered'])} memory refs={s['memory_refs']} errors={s['errors_found']}", flush=True)


def review_rng(seed: int, learner: str, number: int) -> random.Random:
    """Own generator per learner and session, so one mode's extra card does not change later answers."""
    return random.Random(f"{seed}-{learner}-{number}")


def run_shared_start(profiles: list[dict], n_turns: int, judge_model: str, folder: Path,
                     seed: int, scripted: bool = True) -> tuple[dict[str, int], list[dict]]:
    """Session 1 of every learner, once. Nothing is remembered yet, so the memory mode makes no difference."""
    use_database(folder, "none")
    ids, sessions = {}, []
    for profile in profiles:
        learner_id = api.create_learner(LearnerCreate(
            name=profile["name"], explanation_language=profile["native_language"], goal=profile["goal"]))["learner_id"]
        db.set_level(learner_id, config.DEFAULT_TARGET_LANGUAGE, profile["level"])
        ids[profile["name"]] = learner_id
        s = run_session(profile, learner_id, 1, n_turns, judge_model, set(), review_rng(seed, profile["name"], 1),
                        profile["first_session"] if scripted else None)
        sessions.append({**s, "shared": True})
        log_session("shared", s)
    return ids, sessions


def run_mode(mode: str, profiles: list[dict], ids: dict[str, int], shared: list[dict], n_sessions: int,
             n_turns: int, judge_model: str, start_folder: Path, folder: Path, seed: int) -> dict:
    """Sessions 2..n in one memory mode, on a copy of the shared start (SQLite and vector DB)."""
    shutil.copytree(start_folder, folder)
    use_database(folder, mode)

    sessions_out, fragmentation = [], []
    for profile in profiles:
        learner_id, name = ids[profile["name"]], profile["name"]
        first = next(s for s in shared if s["learner"] == name)
        sessions_out.append(first)
        remembered = set(first["recorded"])
        for number in range(2, n_sessions + 1):
            s = run_session(profile, learner_id, number, n_turns, judge_model, remembered,
                            review_rng(seed, name, number))
            sessions_out.append(s)
            log_session(mode, s)
            remembered |= set(s["recorded"])

        rules = db.query_one("SELECT COUNT(DISTINCT LOWER(TRIM(rule))) AS n FROM errors WHERE learner_id = ?",
                             (learner_id,))["n"]
        concepts_n = db.query_one("SELECT COUNT(DISTINCT concept_id) AS n FROM errors WHERE learner_id = ?",
                                  (learner_id,))["n"]
        fragmentation.append({"learner": name, "true_mistakes": len(profile["mistakes"]),
                              "distinct_rule_texts": rules, "concepts": concepts_n})
    return {"sessions": sessions_out, "fragmentation": fragmentation}


def run_repeat(modes: list[str], profiles: list[dict], n_sessions: int, n_turns: int, judge_model: str,
               folder: Path, seed: int, scripted: bool = True) -> dict:
    """The whole experiment once: one shared start, then every mode from a copy of it."""
    ids, shared = run_shared_start(profiles, n_turns, judge_model, folder / "start", seed, scripted)
    results = {}
    for mode in modes:
        print(f"\n=== MEMORY_MODE={mode}")
        results[mode] = run_mode(mode, profiles, ids, shared, n_sessions, n_turns, judge_model,
                                 folder / "start", folder / mode, seed)
    return results


def merge(details: dict, repeat_results: dict, repeat: int) -> None:
    """Add one repeat to `details` (same layout as a single run, every row marked with its repeat)."""
    for mode, res in repeat_results.items():
        target = details.setdefault(mode, {"sessions": [], "fragmentation": []})
        for part in ("sessions", "fragmentation"):
            target[part] += [{**row, "repeat": repeat} for row in res[part]]


def remembered_counts(sessions: list[dict]) -> tuple[int, int]:
    """(elicited, total) over the true mistakes that were already recorded when each session started."""
    judged = [s for s in sessions if s["n_true"] and "remembered" in s]
    hit = sum(len(set(s["remembered"]) & set(s["true_elicited_keys"])) for s in judged)
    return hit, sum(len(s["remembered"]) for s in judged)


def validity(sessions: list[dict]) -> dict:
    """How many sessions could not really test the memory, and why. Empty for runs saved before this existed."""
    checked = [s for s in sessions if "made" in s]
    later = [s for s in checked if s["session"] > 1]
    ok = [s for s in checked if s["made"] is not None]
    made = sum(len(s["made"]) for s in ok)
    return {} if not checked else {
        "sessions": len(checked),
        "judge_failed": (len(checked) - len(ok)) + sum(not s["judge"] for s in later),
        "no_mistake_made": sum(not s["made"] for s in ok),
        "all_missed_by_extractor": sum(bool(s["made"]) and not s["recorded"] for s in ok),
        "later_sessions": len(later),
        "nothing_remembered": sum(not s["remembered"] for s in later),
        "mistakes_made": made,
        "mistakes_recorded": sum(len(s["recorded"]) for s in ok),
    }


# ---- differences between modes

def cluster_counts(sessions: list[dict], metric: str) -> dict[tuple, tuple[int, int]]:
    """(elicited, total) per (repeat, learner): the sessions of one learner depend on each other."""
    groups: dict[tuple, list[dict]] = {}
    for s in sessions:
        if s["session"] > 1:
            groups.setdefault((s.get("repeat", 1), s["learner"]), []).append(s)
    if metric == "remembered":
        return {g: remembered_counts(rows) for g, rows in groups.items()}
    return {g: (sum(r["true_elicited"] for r in rows), sum(r["n_true"] for r in rows)) for g, rows in groups.items()}


def ratio(counts: list[tuple[int, int]]) -> float | None:
    total = sum(n for _, n in counts)
    return sum(k for k, _ in counts) / total if total else None


def compare(details: dict, mode_a: str, mode_b: str, metric: str = "true", resamples: int = 5000) -> dict | None:
    """Elicitation in mode_a minus mode_b, with a bootstrap 95% interval over (repeat, learner)."""
    a, b = (cluster_counts(details[m]["sessions"], metric) for m in (mode_a, mode_b))
    units = sorted(set(a) & set(b))

    def difference(sample: list[tuple]) -> float | None:
        ra, rb = ratio([a[u] for u in sample]), ratio([b[u] for u in sample])
        return None if ra is None or rb is None else ra - rb

    observed = difference(units)
    if observed is None:
        return None
    rng = random.Random(0)
    draws = sorted(d for d in (difference(rng.choices(units, k=len(units))) for _ in range(resamples)) if d is not None)
    return {"a": mode_a, "b": mode_b, "metric": metric, "difference": observed, "units": len(units),
            "low": draws[int(0.025 * len(draws))], "high": draws[int(0.975 * len(draws)) - 1]}


MIN_UNITS = 10   # fewer (repeat, learner) units than this: the interval itself is not reliable


def comparisons(details: dict) -> list[dict]:
    pairs = [("vector", "none"), ("vector", "sql"), ("sql", "none")]
    out = [compare(details, a, b, metric) for metric in ("true", "remembered") for a, b in pairs
           if a in details and b in details]
    return [c for c in out if c]


def summarise(mode: str, res: dict) -> dict:
    later = [s for s in res["sessions"] if s["session"] > 1]          # session 1 has no memory yet
    targets = sum(s["n_targets"] for s in later)
    true_judged = sum(s["n_true"] for s in later)
    own = [s for s in res["sessions"] if not s.get("shared")]         # the shared session 1 belongs to no mode
    mem = [ms for s in own for ms in s["memory_ms"]]
    llm_ms = [ms for s in own for ms in s["llm_ms"]]
    remembered_hit, remembered_n = remembered_counts(later)
    frag = res["fragmentation"]
    true_n = sum(f["true_mistakes"] for f in frag)
    return {
        "mode": mode,
        "true_mistake_elicitation": (sum(s["true_elicited"] for s in later) / true_judged) if true_judged else None,
        "remembered_mistake_elicitation": remembered_hit / remembered_n if remembered_n else None,
        "remembered_checks": remembered_n,
        "target_elicitation": (sum(s["elicited"] for s in later) / targets) if targets else None,
        "targets_per_session": targets / len(later) if later else 0,
        "memory_refs_per_session": statistics.mean(s["memory_refs"] for s in later) if later else 0,
        "invented_per_session": statistics.mean(s["invented"] for s in later) if later else 0,
        "rule_texts_per_true_mistake": sum(f["distinct_rule_texts"] for f in frag) / true_n,
        "concepts_per_true_mistake": sum(f["concepts"] for f in frag) / true_n,
        "errors_found_per_session": statistics.mean(s["errors_found"] for s in own) if own else 0,
        "memory_ms_mean": statistics.mean(mem) if mem else 0,
        "llm_ms_mean": statistics.mean(llm_ms) if llm_ms else 0,
        "validity": validity(res["sessions"]),
    }


def print_table(table: list[dict]) -> None:
    print("\nRESULTS (sessions 2+ for the judge metrics)")
    print(f"{'mode':<7} {'true mist.':>10} {'remembered':>11} {'elicited':>9} {'targets':>8} {'mem refs':>9} {'invented':>9} "
          f"{'rules/true':>11} {'concepts/true':>14} {'mem ms':>7} {'llm ms':>7}")
    for r in table:
        el = "-" if r["target_elicitation"] is None else f"{r['target_elicitation']:.0%}"
        tm = "-" if r["true_mistake_elicitation"] is None else f"{r['true_mistake_elicitation']:.0%}"
        rm = r.get("remembered_mistake_elicitation")
        rm = "-" if rm is None else f"{rm:.0%} /{r['remembered_checks']}"
        print(f"{r['mode']:<7} {tm:>10} {rm:>11} {el:>9} {r['targets_per_session']:>8.1f} {r['memory_refs_per_session']:>9.2f} "
              f"{r['invented_per_session']:>9.2f} {r['rule_texts_per_true_mistake']:>11.2f} "
              f"{r['concepts_per_true_mistake']:>14.2f} {r['memory_ms_mean']:>7.0f} {r['llm_ms_mean']:>7.0f}")
    print("\ntrue mist.: share of each learner's real recurring mistakes the conversation made them use "
          "(same list in every mode, so the modes are comparable). elicited: the planner's own targets.")
    print("remembered: only mistakes the app had already recorded when the session started (/ number of checks).")
    print("rules/true and concepts/true: how many groups each real recurring mistake was split into (1.00 = perfect).")


def print_validity(table: list[dict]) -> None:
    rows = [(r["mode"], r["validity"]) for r in table if r.get("validity")]
    if not rows:
        return
    print("\nCAN THESE SESSIONS TEST THE MEMORY? (session 1 is shared, so it is counted in every mode)")
    for mode, v in rows:
        print(f"{mode:<7} no mistake made: {v['no_mistake_made']}/{v['sessions']} sessions   "
              f"made but all missed by the extractor: {v['all_missed_by_extractor']}/{v['sessions']}   "
              f"nothing remembered at the start: {v['nothing_remembered']}/{v['later_sessions']} later sessions   "
              f"mistakes recorded/made: {v['mistakes_recorded']}/{v['mistakes_made']}   "
              f"judge failures: {v['judge_failed']}")


def print_comparisons(rows: list[dict]) -> None:
    if not rows:
        return
    print("\nDIFFERENCES BETWEEN MODES (percentage points, bootstrap 95% interval over repeat x learner)")
    for c in rows:
        name = "true mistakes" if c["metric"] == "true" else "remembered mistakes"
        verdict = "no clear difference" if c["low"] <= 0 <= c["high"] else "clear difference"
        if c["units"] < MIN_UNITS:
            verdict = f"too little data ({c['units']} units, at least {MIN_UNITS} needed): use more --repeats"
        print(f"{c['a']:>6} - {c['b']:<5} {name:<20} {100 * c['difference']:+6.1f}  "
              f"[{100 * c['low']:+.1f}, {100 * c['high']:+.1f}]  {verdict}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rescore", metavar="FILE",
                        help="recompute the summary of a saved results/simulate_*.json from its judge answers "
                             "(no API calls) and save it next to it as *_rescored.json")
    parser.add_argument("--modes", default="none,sql,vector")
    parser.add_argument("--sessions", type=int, default=4)
    parser.add_argument("--turns", type=int, default=6)
    parser.add_argument("--learners", default="all", help="comma-separated names, or 'all'")
    parser.add_argument("--judge-model", default=config.EVAL_COMPARISON_MODEL)
    parser.add_argument("--seed", type=int, default=0, help="for the flashcard answers; the LLM is not seeded")
    parser.add_argument("--repeats", type=int, default=1, help="run everything this many times (5 for the report)")
    parser.add_argument("--start", choices=["scripted", "simulated"], default="scripted",
                        help="session 1: fixed lines with every mistake (default), or the LLM plays the learner")
    args = parser.parse_args()
    if args.repeats < 1 or args.sessions < 2:
        parser.error("--repeats must be at least 1 and --sessions at least 2 (session 1 has no memory to test)")

    profiles = json.loads((EVAL_DIR / "datasets" / "sim_learners.json").read_text(encoding="utf-8"))["learners"]
    if args.rescore:
        src = Path(args.rescore)
        data = rescore(src, profiles)
        print_table(data["summary"])
        print_validity(data["summary"])
        data["comparisons"] = comparisons(data["details"])
        print_comparisons(data["comparisons"])
        out = src.with_name(src.stem + "_rescored.json")
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Saved {out}")
        return
    if args.learners != "all":
        wanted = {n.strip().lower() for n in args.learners.split(",")}
        profiles = [p for p in profiles if p["name"].lower() in wanted]

    # Text only: skip speech synthesis (saves time and money, does not change the conversation).
    tts.text_to_speech_b64 = lambda text, language: ""
    # The same answers must give the same due dates in every mode: no random days added to the intervals.
    scheduler._scheduler = Scheduler(enable_fuzzing=False)

    workdir = Path(tempfile.mkdtemp(prefix="tutor_sim_"))
    print(f"Working databases in {workdir}")
    modes = [m.strip() for m in args.modes.split(",")]
    out = EVAL_DIR / "results" / f"simulate_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out.parent.mkdir(exist_ok=True)
    details: dict = {}
    models = {"llm": "fake" if config.FAKE_LLM else config.LLM_MODEL, "judge": args.judge_model,
              "embedding": config.EMBEDDING_MODEL}
    for repeat in range(1, args.repeats + 1):
        print(f"\n##### repeat {repeat}/{args.repeats}")
        merge(details, run_repeat(modes, profiles, args.sessions, args.turns, args.judge_model,
                                  workdir / f"repeat_{repeat}", args.seed + repeat - 1, args.start == "scripted"), repeat)
        # Saved after every repeat, so a crash or a full quota does not lose the finished ones.
        data = {"args": vars(args), "models": models, "repeats_done": repeat,
                "summary": [summarise(mode, res) for mode, res in details.items()],
                "comparisons": comparisons(details), "details": details}
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    print_table(data["summary"])
    print_validity(data["summary"])
    print_comparisons(data["comparisons"])
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
