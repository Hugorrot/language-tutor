"""CEFR level estimate and level-up suggestion. Owner: tutor & planner.

Level up follows "the model proposes, code decides, the learner confirms":
suggest_level_up() first checks plain rules on the learner's data (config.LEVEL_UP_*); only if they
all pass does it ask the LLM to estimate the level of the last sessions; and it only returns a
suggestion, one level up. The level changes when the learner accepts it (PATCH /api/learner).
Nothing the learner says in a conversation can change the level by itself.

TODO: a placement session mode where the tutor asks gradually harder questions,
then calls estimate_level() on its transcript and saves the level on the learner.
"""
import config
from data import db
from tutor import llm

VALID_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}


def estimate_level(transcript: str, target_language: str) -> str:
    prompt = llm.load_prompt("placement", transcript=transcript, target_language=target_language)
    data = llm.call_llm_json([{"role": "user", "content": prompt}])
    level = str(data.get("level", "")).upper()
    return level if level in VALID_LEVELS else "A2"


def level_evidence(learner_id: int, language: str) -> dict:
    """What the rules look at, counted since the level in this language was last set."""
    since = db.level_changed_at(learner_id, language)
    sessions = db.query(
        """SELECT id FROM sessions WHERE learner_id = ? AND language = ? AND ended_at IS NOT NULL
           AND ended_at >= ? ORDER BY id DESC""", (learner_id, language, since))
    reviews = db.query_one(
        """SELECT COUNT(*) AS n, AVG(CASE WHEN r.rating >= 3 THEN 1.0 ELSE 0.0 END) AS acc
           FROM reviews r JOIN cards c ON c.id = r.card_id
           WHERE c.learner_id = ? AND c.language = ? AND r.reviewed_at >= ?""", (learner_id, language, since))
    return {"session_ids": [s["id"] for s in sessions], "reviews": reviews["n"],
            "review_accuracy": round(reviews["acc"], 2) if reviews["acc"] is not None else None}


def suggest_level_up(learner_id: int, language: str, current: str) -> dict | None:
    """A one-step level-up suggestion, or None. Called at the end of each session."""
    if current not in config.LEVELS or current == config.LEVELS[-1]:
        return None
    ev = level_evidence(learner_id, language)
    n, need = len(ev["session_ids"]), config.LEVEL_UP_MIN_SESSIONS
    # Rules first (free): enough sessions (and not again right after a "not now"), enough good reviews.
    if n < need or (n - need) % need != 0:
        return None
    if ev["reviews"] < config.LEVEL_UP_MIN_REVIEWS or (ev["review_accuracy"] or 0) < config.LEVEL_UP_MIN_ACCURACY:
        return None
    # Only now the LLM: how do the last sessions sound?
    from tutor.conversation import transcript_text   # local import: conversation imports the planner
    transcript = "\n".join(transcript_text(sid) for sid in reversed(ev["session_ids"][:need]))
    estimate = estimate_level(transcript, language)
    if config.LEVELS.index(estimate) <= config.LEVELS.index(current):
        return None
    return {"current": current, "suggested": config.LEVELS[config.LEVELS.index(current) + 1],
            "estimate": estimate, "sessions": n, "reviews": ev["reviews"],
            "review_accuracy": ev["review_accuracy"]}
