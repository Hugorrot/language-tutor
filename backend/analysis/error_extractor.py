"""Transcript -> structured errors. Owner: errors & cards.

The evaluation (eval/eval_errors.py) calls extract_errors() directly, so keep its signature stable.
"""
from pydantic import ValidationError
import logging

from schemas import LearnerError
from tutor import llm

log = logging.getLogger(__name__)
MALFORMED_ITEMS = {"count": 0}


def extract_errors(transcript: str, target_language: str, explanation_language: str,
                   level: str, model: str | None = None) -> list[LearnerError]:
    prompt = llm.load_prompt(
        "error_extraction",
        transcript=transcript,
        target_language=target_language,
        explanation_language=explanation_language,
        level=level,
    )
    data = llm.call_llm_json([{"role": "user", "content": prompt}], model=model)

    errors: list[LearnerError] = []
    items = data.get("errors", []) if isinstance(data, dict) else data
    if not isinstance(items, list):
        MALFORMED_ITEMS["count"] += 1
        log.warning("Error extraction returned a non-list errors field")
        return []
    for item in items:
        try:
            errors.append(LearnerError(**item))
        except (ValidationError, TypeError):
            MALFORMED_ITEMS["count"] += 1
            log.warning("Skipping malformed error extraction item")
            continue
    return errors
