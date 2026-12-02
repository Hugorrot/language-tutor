"""What the tutor is told to practise (tutor/planner.py). No API calls."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import api
import config
from cards import scheduler
from data import db
from schemas import LearnerCreate
from tutor import planner

sys.path.insert(0, str(Path(__file__).parent))
from isolated import IsolatedTest  # noqa: E402

AGE = "La edad se expresa con avere, no con essere."
MOTION = "Los verbos de movimiento usan essere en el passato prossimo."


class PlannerTargets(IsolatedTest):
    def setUp(self):
        super().setUp()
        for target, name, value in ((config, "FAKE_LLM", True), (db, "DB_PATH", self.data / "tutor.db")):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        self.learner = api.create_learner(LearnerCreate(name="Lucía"))["learner_id"]
        self.session = db.execute("INSERT INTO sessions (learner_id, language) VALUES (?, 'Italian')", (self.learner,))

    def mistake(self, rule, word, concept=None, back="___", failed=False, due=True):
        error = db.execute("""INSERT INTO errors (session_id, learner_id, language, type, original, correction, rule, target_word)
                              VALUES (?, ?, 'Italian', 'grammar', 'x', 'y', ?, ?)""", (self.session, self.learner, rule, word))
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

    def test_a_card_brings_its_rule_and_not_only_a_word(self):
        self.mistake(AGE, "avere")
        self.assertEqual(self.texts("vector"), [f"avere: {AGE}"])

    def test_a_cloze_without_target_word_is_understandable_too(self):
        self.mistake("Use a before the names of cities.", None, back="a", failed=True)
        self.assertEqual(self.texts("vector"), ["a: Use a before the names of cities."])

    def test_one_target_per_mistake_with_all_its_words(self):
        first = self.mistake(MOTION, "andare", failed=True)
        self.mistake("Same word, other card.", "Andare", concept=first, failed=True, due=False)
        for word in ("uscire", "tornare", "partire"):
            self.mistake("The latest wording.", word, concept=first)
        targets = self.targets("vector")
        self.assertEqual(len(targets), 1)
        self.assertEqual(targets[0]["concept_id"], first)
        words, rule = targets[0]["text"].split(": ")
        self.assertEqual((words.split(", ")[0], len(words.split(", ")), rule), ("andare", 3, "The latest wording."))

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

    def test_the_baselines_do_not_change(self):
        self.mistake(AGE, "avere", failed=True)
        self.mistake(MOTION, "andare")
        self.assertEqual(self.texts("sql"), ["avere", "andare", MOTION, AGE])
        self.assertEqual(self.targets("none"), [])

    def test_reworded_rules_do_not_take_the_failed_card_places_of_the_baseline(self):
        first = self.mistake("Wording 1.", "avere", back="ho", failed=True, due=False)
        for i in (2, 3):
            self.mistake(f"Wording {i}.", "avere", concept=first, back="ho", failed=True, due=False)
        self.mistake(MOTION, "andare", failed=True, due=False)
        self.assertEqual(self.texts("sql")[:2], ["avere", "andare"])

    def test_a_card_without_an_error_still_works(self):
        state, _ = scheduler.new_card_state()
        db.execute("""INSERT INTO cards (learner_id, language, kind, front, back, fsrs_state, due)
                      VALUES (?, 'Italian', 'vocab', 'f', 'prenotare', ?, ?)""",
                   (self.learner, state, (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()))
        self.assertEqual(self.targets("vector"), [{"text": "prenotare", "concept_id": None}])


if __name__ == "__main__":
    unittest.main()
