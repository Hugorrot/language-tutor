"""Chooses what the next session should practise. Owner: tutor & planner.

This is where the closed loop happens: cards and errors from past sessions shape the next one.
How much memory is used depends on config.MEMORY_MODE ("vector", "sql" or "none"), so the
evaluation can compare the full system with simpler baselines.
"""
import json
from datetime import datetime, timedelta, timezone

import config
from data import db
from memory import concepts, retrieval


def _target_text(rule: str | None, target_word: str | None, back: str | None) -> str:
    """What the tutor is asked to practise: the rule, with the key word as an example.
    A bare word ("andare", "amica", taken from a card's answer) does not tell the tutor which
    structure to steer towards, so it is only the fallback for cards without an error."""
    if rule:
        return f"{rule} (key word: {target_word})" if target_word else rule
    return back or ""


def plan(learner_id: int, language: str) -> list[dict]:
    """Up to MAX_PLANNER_TARGETS targets in `language`, most important first: [{"text", "concept_id"}].

    Spelling mistakes (accents, apostrophes, capitals) become cards but never conversation targets:
    in a spoken conversation the learner cannot practise them (the transcription decides the spelling)."""
    if config.MEMORY_MODE == "none":
        return []
    now = datetime.now(timezone.utc)
    candidates: list[dict] = []

    # 1. Cards the learner failed recently (rated Again in the last 7 days)
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    failed = db.query(
        """SELECT DISTINCT c.back, e.rule, e.target_word, e.concept_id FROM reviews r
           JOIN cards c ON c.id = r.card_id
           LEFT JOIN errors e ON e.id = c.error_id
           WHERE c.learner_id = ? AND c.language = ? AND r.rating = 1 AND r.reviewed_at >= ? AND c.deleted = 0
             AND COALESCE(e.type, '') != 'spelling'
           LIMIT 3""",
        (learner_id, language, week_ago),
    )
    candidates += [{"text": _target_text(r["rule"], r["target_word"], r["back"]), "word": r["target_word"],
                    "concept_id": r["concept_id"]} for r in failed]

    # 2. Cards due today
    due = db.query(
        """SELECT c.back, e.rule, e.target_word, e.concept_id FROM cards c LEFT JOIN errors e ON e.id = c.error_id
           WHERE c.learner_id = ? AND c.language = ? AND c.deleted = 0 AND c.due <= ?
             AND COALESCE(e.type, '') != 'spelling'
           ORDER BY c.due LIMIT 4""",
        (learner_id, language, now.isoformat()),
    )
    candidates += [{"text": _target_text(r["rule"], r["target_word"], r["back"]), "word": r["target_word"],
                    "concept_id": r["concept_id"]} for r in due]

    # 3. Most frequent mistakes still not fixed. With the vector DB, reworded versions of the same
    #    mistake are counted together; the "sql" baseline groups identical rule text only.
    by = "concept" if config.MEMORY_MODE == "vector" else "rule"
    for m in concepts.top_mistakes(learner_id, language, limit=2, only_open=True, by=by, skip_spelling=True):
        candidates.append({"text": m["rule"], "concept_id": m["concept_id"]})

    if config.MEMORY_MODE == "vector":
        candidates = _one_per_concept(learner_id, candidates)

    # Deduplicate by text, and (with the vector DB) by concept, keeping order
    seen_text, seen_concept, unique = set(), set(), []
    for c in candidates:
        text = (c["text"] or "").strip()
        cid = c["concept_id"] if config.MEMORY_MODE == "vector" else None
        if not text or text.lower() in seen_text or (cid is not None and cid in seen_concept):
            continue
        seen_text.add(text.lower())
        if cid is not None:
            seen_concept.add(cid)
        unique.append({"text": text, "concept_id": c["concept_id"]})
    return unique[: config.MAX_PLANNER_TARGETS]


MAX_TARGET_WORDS = 3   # key words shown for one mistake


def _one_per_concept(learner_id: int, candidates: list[dict]) -> list[dict]:
    """With the vector DB: one target per recurring mistake, in the order of its first candidate.

    Its text is the latest wording of the rule with the key words of all its candidate cards
    ("... (key words: andare, uscire)"), instead of the rule and word of whichever card came first."""
    words: dict[int, list[str]] = {}
    out = []
    for c in candidates:                                # most important first
        cid = c["concept_id"]
        if cid is None:
            out.append(c)
            continue
        if cid not in words:
            words[cid] = []
            out.append({"text": c["text"], "concept_id": cid})
        word = (c.get("word") or "").strip()
        if word and word.lower() not in (w.lower() for w in words[cid]):
            words[cid].append(word)
    for target in out:
        cid = target["concept_id"]
        if cid is None:
            continue
        latest = db.query_one(
            """SELECT rule FROM errors WHERE learner_id = ? AND concept_id = ? AND type != 'spelling'
               ORDER BY id DESC LIMIT 1""", (learner_id, cid))
        if latest:
            shown = words[cid][:MAX_TARGET_WORDS]
            label = "key words" if len(shown) > 1 else "key word"
            target["text"] = f"{latest['rule']} ({label}: {', '.join(shown)})" if shown else latest["rule"]
    return out


def save_plan(session_id: int, targets: list[dict]) -> None:
    db.execute(
        "UPDATE sessions SET targets = ?, target_concepts = ? WHERE id = ?",
        (json.dumps([t["text"] for t in targets], ensure_ascii=False),
         json.dumps([t["concept_id"] for t in targets if t["concept_id"] is not None]),
         session_id),
    )


def targets_block(targets: list[str]) -> str:
    if not targets:
        return "No specific targets. Get to know the learner and notice their mistakes."
    return "\n".join(f"- {t}" for t in targets)


def memory_block(learner_id: int, language: str, scenario: str) -> str:
    """What the tutor remembers at the start of a session (stored in sessions.memory)."""
    if config.MEMORY_MODE == "none":
        return ""
    if config.MEMORY_MODE == "sql":
        last = db.query_one(
            """SELECT scenario, summary FROM sessions
               WHERE learner_id = ? AND language = ? AND summary IS NOT NULL ORDER BY id DESC LIMIT 1""",
            (learner_id, language),
        )
        if not last:
            return ""
        return (f"## Last session\nScenario: {last['scenario']}. Summary: {last['summary']}\n"
                "You may briefly refer back to it when greeting.")
    return retrieval.session_memory_block(learner_id, language, scenario)


def turn_memory(learner_id: int, language: str, latest_message: str) -> str:
    """Extra memory for one turn, retrieved with the learner's latest message (vector mode only)."""
    if config.MEMORY_MODE != "vector" or not config.RETRIEVE_EACH_TURN:
        return ""
    return retrieval.turn_memory_block(learner_id, language, latest_message)
