"""The tutor's side of the conversation. Owner: tutor & planner."""
import json

import config
from analysis import placement
from data import db
from tutor import llm, planner


def build_system_prompt(learner: dict, session: dict, extra_memory: str = "") -> str:
    """extra_memory: memories retrieved for this turn (see planner.turn_memory)."""
    if session["scenario"] == placement.SCENARIO:
        turns = sum(m["role"] == "user" for m in db.get_messages(session["id"]))
        stage = min(turns + 1, 4)
        return (
            f"You are a warm, patient {learner['target_language']} tutor having a spoken conversation "
            "for a short CEFR placement assessment.\n"
            f"- Name: {learner['name']}\n- Scenario: {placement.SCENARIO}\n"
            "Ask one open question at a time in the target language. Do not reveal or guess a level. "
            "Do not correct or answer for the learner. Keep replies short. "
            "Stage 1: introduce yourself and daily life (A1). Stage 2: describe yesterday (A2). "
            "Stage 3: explain an opinion or experience (B1). Stage 4: discuss a hypothetical choice "
            "and give reasons (B2). Adapt wording naturally but increase difficulty. "
            f"The next question is stage {stage}. Ask it without naming the stage."
        )
    targets = json.loads(session.get("targets") or "[]")
    memory = "\n\n".join(part for part in (session.get("memory") or "", extra_memory) if part)
    return llm.load_prompt(
        "tutor_system",
        name=learner["name"],
        level=learner["level"],
        goal=learner["goal"] or "general conversation",
        target_language=learner["target_language"],
        explanation_language=learner["explanation_language"],
        scenario=session["scenario"],
        max_sentences=config.MAX_TUTOR_SENTENCES,
        targets_block=planner.targets_block(targets),
        memory_block=memory,
    )


def _history(session_id: int) -> list[dict]:
    role_map = {"user": "user", "tutor": "assistant"}
    return [{"role": role_map[m["role"]], "content": m["text"]} for m in db.get_messages(session_id)]


def opening_line(learner: dict, session: dict) -> str:
    """The tutor's greeting at the start of a session."""
    messages = [
        {"role": "system", "content": build_system_prompt(learner, session)},
        {"role": "user", "content": "(The learner has just joined. Greet them by name and open the scenario with a question.)"},
    ]
    return llm.call_llm(messages)


def tutor_reply(learner: dict, session: dict, extra_memory: str = "") -> str:
    """Reply to the latest learner message, using the whole session history."""
    system = build_system_prompt(learner, session, extra_memory)
    messages = [{"role": "system", "content": system}] + _history(session["id"])
    return llm.call_llm(messages)


def transcript_text(session_id: int) -> str:
    """Plain transcript used by the error extractor and the evaluation."""
    lines = []
    for m in db.get_messages(session_id):
        who = "LEARNER" if m["role"] == "user" else "TUTOR"
        lines.append(f"{who}: {m['text']}")
    return "\n".join(lines)
