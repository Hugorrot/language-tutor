"""Practice targets: the tutor gets the rule behind a mistake, and never a spelling-only mistake."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
from cards import scheduler  # noqa: E402
from data import db  # noqa: E402
from tutor import planner  # noqa: E402
from isolated import IsolatedTest  # noqa: E402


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
