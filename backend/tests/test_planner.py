"""Practice targets (tutor/planner.py): the tutor gets the rule behind a mistake, never a spelling-only
mistake, and with the vector DB one target per recurring mistake. No API calls."""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import api  # noqa: E402
import config  # noqa: E402
from cards import scheduler  # noqa: E402
from data import db  # noqa: E402
from schemas import LearnerCreate  # noqa: E402
from tutor import planner  # noqa: E402
from isolated import IsolatedTest  # noqa: E402

AGE = "La edad se expresa con avere, no con essere."
MOTION = "Los verbos de movimiento usan essere en el passato prossimo."


class PlannerTargets(IsolatedTest):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        for target, name, value in ((db, "DB_PATH", Path(folder.name) / "tutor.db"), (config, "MEMORY_MODE", "sql")):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        self.learner = db.execute("INSERT INTO learners (name) VALUES ('Test')")
        self.session = db.execute("INSERT INTO sessions (learner_id, language) VALUES (?, 'Italian')", (self.learner,))

    def mistake(self, kind: str, rule: str, target_word: str | None, back: str) -> None:
        """One error from the last session with a card that is due now."""
        error = db.execute(
            """INSERT INTO errors (session_id, learner_id, language, type, original, correction, rule, target_word)
               VALUES (?, ?, 'Italian', ?, 'x', 'y', ?, ?)""", (self.session, self.learner, kind, rule, target_word))
        state, _ = scheduler.new_card_state()
        db.execute("""INSERT INTO cards (learner_id, error_id, language, kind, front, back, fsrs_state, due)
                      VALUES (?, ?, 'Italian', 'cloze', 'front', ?, ?, '2000-01-01T00:00:00+00:00')""",
                   (self.learner, error, back, state))

    def targets(self) -> list[str]:
        return [t["text"] for t in planner.plan(self.learner, "Italian")]

    def test_a_due_card_gives_its_rule_not_a_bare_word(self):
        self.mistake("grammar", "Verbs of motion take essere in the passato prossimo.", "andare", "sono")
        targets = self.targets()
        self.assertIn("Verbs of motion take essere in the passato prossimo. (key word: andare)", targets)
        self.assertNotIn("andare", targets)
        self.assertNotIn("sono", targets)

    def test_spelling_mistakes_are_never_targets(self):
        self.mistake("spelling", "Città has a grave accent on its final a.", "città", "città")
        self.mistake("grammar", "Possessives take an article.", None, "la")
        targets = self.targets()
        self.assertEqual(targets, ["Possessives take an article."])

    def test_none_mode_still_has_no_targets(self):
        self.mistake("grammar", "Possessives take an article.", None, "la")
        with patch.object(config, "MEMORY_MODE", "none"):
            self.assertEqual(self.targets(), [])


class OneTargetPerMistake(IsolatedTest):
    """With the vector DB, reworded versions of one mistake are one target: its latest rule and its key words."""
    def setUp(self):
        super().setUp()
        for target, name, value in ((config, "FAKE_LLM", True), (db, "DB_PATH", self.data / "tutor.db")):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        self.learner = api.create_learner(LearnerCreate(name="Lucía"))["learner_id"]
        self.session = db.execute("INSERT INTO sessions (learner_id, language) VALUES (?, 'Italian')", (self.learner,))

    def mistake(self, rule, word, concept=None, back="___", failed=False, due=True, kind="grammar"):
        error = db.execute("""INSERT INTO errors (session_id, learner_id, language, type, original, correction, rule, target_word)
                              VALUES (?, ?, 'Italian', ?, 'x', 'y', ?, ?)""", (self.session, self.learner, kind, rule, word))
        db.execute("UPDATE errors SET concept_id = ? WHERE id = ?", (concept or error, error))
        state, _ = scheduler.new_card_state()
        when = datetime.now(timezone.utc) + timedelta(days=-1 if due else 5)
        card = db.execute("""INSERT INTO cards (learner_id, error_id, language, kind, front, back, fsrs_state, due)
                             VALUES (?, ?, 'Italian', 'cloze', 'f', ?, ?, ?)""", (self.learner, error, back, state, when.isoformat()))
        if failed:
            db.execute("INSERT INTO reviews (card_id, rating) VALUES (?, 1)", (card,))
        return error

    def targets(self, mode):
        with patch.object(config, "MEMORY_MODE", mode):
            return planner.plan(self.learner, "Italian")

    def texts(self, mode):
        return [t["text"] for t in self.targets(mode)]

    def test_a_card_brings_its_rule_and_its_word(self):
        self.mistake(AGE, "avere")
        self.assertEqual(self.texts("vector"), [f"{AGE} (key word: avere)"])

    def test_a_cloze_without_target_word_gives_the_rule(self):
        self.mistake("Use a before the names of cities.", None, back="a", failed=True)
        self.assertEqual(self.texts("vector"), ["Use a before the names of cities."])

    def test_one_target_per_mistake_with_its_latest_rule_and_up_to_three_words(self):
        first = self.mistake(MOTION, "andare", failed=True)
        self.mistake("Same word, other card.", "Andare", concept=first, failed=True, due=False)
        for word in ("uscire", "tornare", "partire"):
            self.mistake("The latest wording.", word, concept=first)
        targets = self.targets("vector")
        self.assertEqual(targets, [{"text": "The latest wording. (key words: andare, uscire, tornare)",
                                    "concept_id": first}])

    def test_a_spelling_mistake_in_the_same_group_does_not_become_the_rule(self):
        first = self.mistake(AGE, "avere")
        self.mistake("Avere is spelled with one v.", "avere", concept=first, kind="spelling", due=False)
        self.assertEqual(self.texts("vector"), [f"{AGE} (key word: avere)"])

    def test_an_open_mistake_without_a_due_card_is_its_rule(self):
        self.mistake(AGE, "avere", due=False)
        self.assertEqual(self.texts("vector"), [AGE])

    def test_order_failed_then_due_and_the_concepts_are_saved(self):
        due, failed = self.mistake(AGE, "avere"), self.mistake(MOTION, "andare", failed=True)
        self.assertEqual([t["concept_id"] for t in self.targets("vector")], [failed, due])

    def test_never_more_than_the_maximum(self):
        for i in range(10):
            self.mistake(f"Rule {i}.", f"word{i}", failed=i < 5)
        self.assertLessEqual(len(self.targets("vector")), config.MAX_PLANNER_TARGETS)
        self.assertEqual(len(set(self.texts("vector"))), len(self.texts("vector")))

    def test_the_baselines_keep_one_target_per_card_and_rule(self):
        self.mistake(AGE, "avere", failed=True)
        self.mistake(MOTION, "andare")
        self.assertEqual(self.texts("sql"), [f"{AGE} (key word: avere)", f"{MOTION} (key word: andare)", MOTION, AGE])
        self.assertEqual(self.targets("none"), [])

    def test_a_card_without_an_error_still_works(self):
        state, _ = scheduler.new_card_state()
        db.execute("""INSERT INTO cards (learner_id, language, kind, front, back, fsrs_state, due)
                      VALUES (?, 'Italian', 'vocab', 'f', 'prenotare', ?, ?)""",
                   (self.learner, state, (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()))
        self.assertEqual(self.targets("vector"), [{"text": "prenotare", "concept_id": None}])


if __name__ == "__main__":
    unittest.main()
