"""The memory ablation (eval/simulate.py): is the comparison between memory modes fair? No API calls."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import api
import config
from data import db
from memory import store
from schemas import LearnerCreate, SessionStart

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))
import simulate  # noqa: E402

PROFILES = json.loads((ROOT / "eval" / "datasets" / "sim_learners.json").read_text(encoding="utf-8"))["learners"]
LUCIA, ANA = PROFILES[0], PROFILES[2]


def later(session=2, learner="A", repeat=1, elicited=(), remembered=(), n_true=4, **extra):
    return {"session": session, "learner": learner, "repeat": repeat, "n_true": n_true,
            "true_elicited": len(elicited), "true_elicited_keys": list(elicited),
            "remembered": list(remembered), **extra}


class Offline(unittest.TestCase):
    """Runs the real backend offline in a temporary folder, and puts the global settings back."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        old_db, old_client, old_path = db.DB_PATH, store._client, store._path
        self.addCleanup(lambda: (setattr(db, "DB_PATH", old_db), setattr(store, "_client", old_client),
                                 setattr(store, "_path", old_path)))
        for target, name, value in ((config, "FAKE_LLM", True), (config, "MEMORY_MODE", config.MEMORY_MODE),
                                    (config, "USAGE_LOG", self.folder / "usage.jsonl"),
                                    (simulate.tts, "text_to_speech_b64", lambda text, language: "")):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def quiet(self, function, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return function(*args)


class SharedStart(Offline):
    def test_session_1_does_not_depend_on_the_memory_mode(self):
        """The reason session 1 may be shared: the tutor gets the same targets, memory and extra memory."""
        seen = []
        for mode in ("none", "sql", "vector"):
            simulate.use_database(self.folder / f"s1_{mode}", mode)
            learner = api.create_learner(LearnerCreate(name="Lucía"))["learner_id"]
            start = api.start_session(SessionStart(learner_id=learner, scenario="free conversation"))
            extra = simulate.api.planner.turn_memory(learner, "Italian", "Ieri ho andato al cinema con mia amica")
            seen.append((start["targets"], db.get_session(start["session_id"])["memory"], extra))
        self.assertEqual(seen, [([], "", "")] * 3)

    def test_every_mode_starts_from_the_same_session_and_modes_do_not_mix(self):
        details = {}
        results = self.quiet(simulate.run_repeat, ["none", "sql", "vector"], PROFILES, 2, 3, "judge", self.folder, 0)
        simulate.merge(details, results, 1)
        first = {m: [s for s in r["sessions"] if s["session"] == 1] for m, r in details.items()}
        self.assertEqual(first["none"], first["sql"])
        self.assertEqual(first["sql"], first["vector"])
        self.assertTrue(all(s["shared"] and "LEARNER:" in s["transcript"] for s in first["vector"]))
        ids = []
        for mode in ("start", "none", "sql", "vector"):
            simulate.use_database(self.folder / mode, "none")
            rows = db.query("SELECT COUNT(*) AS n FROM sessions")[0]["n"]
            self.assertEqual(rows, 3 if mode == "start" else 6, mode)
            ids.append(set(store.collection("memories").get()["ids"]))
        self.assertTrue(ids[0] and all(ids[0] < later_ids for later_ids in ids[1:]))   # vectors copied, then own ones added
        self.assertEqual(details["none"]["sessions"][1]["targets"], [])
        self.assertTrue(any(s["targets"] for s in details["vector"]["sessions"]))

    def test_the_simulated_learner_is_tutored_at_their_own_level(self):
        seen = []
        real = simulate.conversation.build_system_prompt
        with patch.object(simulate.conversation, "build_system_prompt",
                          side_effect=lambda learner, *a, **k: seen.append(learner["level"]) or real(learner, *a, **k)):
            self.quiet(simulate.run_shared_start, [ANA], 1, "judge", self.folder / "level", 0)
        self.assertEqual(set(seen), {"B1"})


class ScriptedStart(Offline):
    def test_the_learner_says_the_script_and_its_mistakes_need_no_judge(self):
        with patch.object(simulate, "learner_says", side_effect=AssertionError("LLM played the learner")), \
             patch.object(simulate, "mistakes_made", side_effect=AssertionError("judge called")):
            _, sessions = self.quiet(simulate.run_shared_start, [LUCIA], 1, "judge", self.folder / "s", 0)
        said = [line[9:] for line in sessions[0]["transcript"].splitlines() if line.startswith("LEARNER: ")]
        self.assertEqual(said, [line["text"] for line in LUCIA["first_session"]])
        self.assertEqual(set(sessions[0]["made"]), {m["key"] for m in LUCIA["mistakes"]})
        self.assertIn("aux_essere_motion", sessions[0]["recorded"])      # the offline extractor knows this one
        self.assertNotIn("tavola_tavolo", sessions[0]["recorded"])       # ... but not this one

    def test_what_the_script_recorded_is_remembered_in_every_mode(self):
        results = self.quiet(simulate.run_repeat, ["none", "vector"], [LUCIA], 2, 1, "judge", self.folder, 0)
        for mode in results.values():
            first, second = mode["sessions"]
            self.assertTrue(first["scripted"] and not second["scripted"])
            self.assertTrue(second["remembered"])
            self.assertEqual(second["remembered"], first["recorded"])

    def test_the_free_start_is_still_there(self):
        with patch.object(simulate, "learner_says", return_value="Ciao, tutto bene oggi?") as says:
            _, sessions = self.quiet(simulate.run_shared_start, [LUCIA], 2, "judge", self.folder / "f", 0, False)
        self.assertEqual((says.call_count, sessions[0]["scripted"]), (2, False))


class Clock(Offline):
    def start(self):
        ids, _ = self.quiet(simulate.run_shared_start, [LUCIA, ANA], 4, "judge", self.folder / "c", 0, False)
        return ids

    def test_the_same_cards_are_due_however_late_a_mode_starts(self):
        ids = self.start()
        learner = ids["Lucía"]
        def due(hours):
            at = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()
            return {r["id"] for r in db.query("SELECT id FROM cards WHERE learner_id = ? AND due <= ?", (learner, at))}
        self.assertTrue(due(0))
        self.assertEqual(due(0), due(12))

    def test_a_day_passes_for_one_learner_and_the_card_stays_consistent(self):
        ids = self.start()
        def snapshot(learner):
            return (db.query("SELECT id, due, fsrs_state FROM cards WHERE learner_id = ? ORDER BY id", (learner,)),
                    db.query("SELECT started_at, ended_at FROM sessions WHERE learner_id = ?", (learner,)),
                    db.query("SELECT changed_at FROM learner_levels WHERE learner_id = ?", (learner,)),
                    db.query("""SELECT reviewed_at FROM reviews WHERE card_id IN
                                (SELECT id FROM cards WHERE learner_id = ?) ORDER BY id""", (learner,)))
        before, other = snapshot(ids["Lucía"]), snapshot(ids["Ana"])
        simulate.pass_a_day(ids["Lucía"])
        after = snapshot(ids["Lucía"])
        self.assertEqual(snapshot(ids["Ana"]), other)
        for old_rows, new_rows in zip(before, after, strict=True):
            self.assertTrue(old_rows)
            for old, new in zip(old_rows, new_rows, strict=True):
                for column in set(old) - {"id", "fsrs_state"}:
                    self.assertEqual(datetime.fromisoformat(old[column]) - datetime.fromisoformat(new[column]),
                                     timedelta(days=1), column)
        for old, new in zip(before[0], after[0], strict=True):
            was, now = json.loads(old["fsrs_state"]), json.loads(new["fsrs_state"])
            self.assertEqual(now["due"], new["due"])
            self.assertEqual(datetime.fromisoformat(was["last_review"]) - datetime.fromisoformat(now["last_review"]),
                             timedelta(days=1))
            simulate.scheduler.review(new["fsrs_state"], 3)      # FSRS still accepts the card

    def test_every_mode_starts_session_2_with_the_same_due_cards(self):
        results = self.quiet(simulate.run_repeat, ["none", "sql", "vector"], PROFILES, 2, 3, "judge", self.folder, 0)
        due = [[s["due_cards"] for s in r["sessions"] if s["session"] == 2] for r in results.values()]
        self.assertEqual(due[0], due[1])
        self.assertEqual(due[1], due[2])
        self.assertTrue(any(due[0]))


class ScriptLines(unittest.TestCase):
    """The lines in sim_learners.json. Whether the Italian is right needs a person."""
    def test_every_mistake_twice_and_only_in_its_own_lines(self):
        for p in PROFILES:
            lines = p["first_session"]
            self.assertEqual(sorted(line["key"] for line in lines), sorted([m["key"] for m in p["mistakes"]] * 2), p["name"])
            for line in lines:
                text, quote = simulate.normalise(line["text"]), simulate.normalise(line["quote"])
                self.assertTrue(simulate.contains(text, quote), line)
                self.assertFalse(simulate.contains(simulate.normalise(line["correct"]), quote), line)
                for other in lines:
                    if other["key"] != line["key"]:      # else an error found in one line could count for another
                        self.assertFalse(simulate.contains(simulate.normalise(other["text"]), quote), (line, other))

    def test_no_line_uses_the_example_of_the_extraction_prompt(self):
        prompt = simulate.normalise((ROOT / "backend" / "prompts" / "error_extraction.md").read_text(encoding="utf-8"))
        for p in PROFILES:
            for line in p["first_session"]:
                self.assertFalse(simulate.contains(prompt, simulate.normalise(line["quote"])), line)


class MistakesMade(Offline):
    def judged(self, made, lines=("Ieri ho andato al cinema con mia amica.", "Bella casa!")):
        with patch.object(simulate.db, "get_messages", return_value=[{"role": "user", "text": t} for t in lines]
                          + [{"role": "tutor", "text": "Sono 22 anni?"}]), \
             patch.object(simulate.llm, "call_llm_json", return_value={"made": made}):
            return simulate.mistakes_made(LUCIA, 1, "judge")

    def test_only_quotes_the_learner_said_and_known_mistakes_count(self):
        made = self.judged([{"key": "aux_essere_motion", "quote": "Ho andato"},
                            {"key": "age_avere", "quote": "sono 22 anni"},        # the tutor's words
                            {"key": "not_a_key", "quote": "mia amica"},
                            {"key": "possessive_article", "quote": ""},
                            {"key": "possessive_article", "quote": "a"},          # only inside other words
                            "nonsense"])
        self.assertEqual(made, {"aux_essere_motion": ["Ho andato"]})

    def test_a_broken_judge_is_reported_and_not_counted_as_no_mistakes(self):
        with patch.object(simulate.db, "get_messages", return_value=[{"role": "user", "text": "Ciao"}]), \
             patch.object(simulate.llm, "call_llm_json", side_effect=ValueError("bad json")):
            self.assertIsNone(self.quiet(simulate.mistakes_made, LUCIA, 1, "judge"))

    def test_recorded_means_the_extractor_found_the_same_words(self):
        made = {"aux_essere_motion": ["ho andato"], "possessive_article": ["con mia amica"], "age_avere": ["sono 22 anni"]}
        self.assertEqual(simulate.mistakes_recorded(made, ["Ho andato al cinema", "mia amica", ""]),
                         ["aux_essere_motion", "possessive_article"])


class Numbers(unittest.TestCase):
    def test_remembered_only_counts_mistakes_recorded_before_the_session(self):
        rows = [later(elicited=["x", "y"], remembered=["x", "z"]), later(session=3, elicited=["y"], remembered=[]),
                later(session=4, elicited=[], remembered=["x"], n_true=0)]      # judge failed: not counted
        self.assertEqual(simulate.remembered_counts(rows), (1, 2))

    def test_validity_counts_the_sessions_that_cannot_test_the_memory(self):
        v = simulate.validity([
            {"session": 1, "made": {}, "recorded": [], "remembered": [], "judge": {}},
            {"session": 2, "made": {"x": ["q"]}, "recorded": [], "remembered": [], "judge": {"targets": []}},
            {"session": 3, "made": {"x": ["q"]}, "recorded": ["x"], "remembered": ["x"], "judge": {"targets": []}},
            {"session": 4, "made": None, "recorded": [], "remembered": ["x"], "judge": {}}])
        self.assertEqual(v, {"sessions": 4, "judge_failed": 2, "no_mistake_made": 1, "all_missed_by_extractor": 1,
                             "later_sessions": 3, "nothing_remembered": 1, "mistakes_made": 2, "mistakes_recorded": 1})

    def details(self, a, b, repeats):
        def mode(k):
            return {"sessions": [later(learner=n, repeat=r, elicited="wxyz"[:k]) for r in range(repeats) for n in "ABC"]}
        return {"vector": mode(a), "sql": mode(b)}

    def test_difference_and_interval(self):
        c = simulate.compare(self.details(3, 1, 4), "vector", "sql")
        self.assertEqual((c["difference"], c["low"], c["high"], c["units"]), (0.5, 0.5, 0.5, 12))
        c = simulate.compare(self.details(2, 2, 4), "vector", "sql")
        self.assertEqual(c["difference"], 0)
        self.assertIsNone(simulate.compare(self.details(2, 2, 4), "vector", "sql", "remembered"))   # nothing to compare

    def test_few_units_are_called_too_little_data_and_not_a_clear_difference(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            simulate.print_comparisons([simulate.compare(self.details(3, 1, 1), "vector", "sql")])
        self.assertIn("too little data (3 units", out.getvalue())
        self.assertNotIn("clear difference", out.getvalue())

    def test_the_saved_run_of_1_december_still_gives_the_numbers_in_the_report(self):
        results = ROOT / "eval" / "results"
        saved = json.loads((results / "simulate_20261201_174117_rescored.json").read_text(encoding="utf-8"))["summary"]
        again = simulate.rescore(results / "simulate_20261201_174117.json", PROFILES)["summary"]
        for old, new in zip(saved, again, strict=True):
            self.assertEqual(old, {k: new[k] for k in old})


if __name__ == "__main__":
    unittest.main()
