"""Errors -> flashcards. Owner: errors & cards."""
import json
import logging
import re

from pydantic import ValidationError

from schemas import CardDraft, LearnerError
from tutor import llm

log = logging.getLogger(__name__)


def _usable_card(card: CardDraft) -> bool:
    """Reject structurally ambiguous cards before they reach the review queue."""
    front, back = card.front.strip(), card.back.strip()
    if not front or not back or front == back:
        return False
    if card.kind == "cloze":
        # Exactly one gap, with a single answer rather than alternatives.
        return front.count("___") == 1 and not re.search(r"\s(?:or|oppure)\s|[/|]", back, re.I)
    return "___" not in front


def generate_cards(errors: list[LearnerError], error_ids: list[int], target_language: str,
                   explanation_language: str, level: str) -> list[CardDraft]:
    """error_ids[i] is the database id of errors[i], so each card can point to its error."""
    if not errors:
        return []
    numbered = "\n".join(f"{i}. {json.dumps(e.model_dump(), ensure_ascii=False)}" for i, e in enumerate(errors))
    prompt = llm.load_prompt(
        "card_generation",
        errors=numbered,
        target_language=target_language,
        explanation_language=explanation_language,
        level=level,
    )
    data = llm.call_llm_json([{"role": "user", "content": prompt}])

    cards: list[CardDraft] = []
    items = data.get("cards", []) if isinstance(data, dict) else []
    if not isinstance(items, list):
        log.warning("Skipping non-list flashcard output")
        return []
    for item in items:
        if not isinstance(item, dict):
            log.warning("Skipping malformed flashcard item")
            continue
        idx = item.get("error_index")
        if type(idx) is not int or not 0 <= idx < len(error_ids):
            log.warning("Skipping flashcard with missing or invalid error_index")
            continue
        try:
            card = CardDraft(**{k: v for k, v in item.items() if k != "error_index"})
        except ValidationError:
            log.warning("Skipping malformed flashcard fields")
            continue
        if not _usable_card(card):
            log.warning("Skipping empty or structurally ambiguous flashcard")
            continue
        card.error_id = error_ids[idx]
        cards.append(card)
    return cards
