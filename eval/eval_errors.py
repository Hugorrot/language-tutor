"""Precision / recall / F1 of the error extractor on the annotated Italian dataset.

Usage (from repo root):  python eval/eval_errors.py [--model MODEL] [--data eval/datasets/errors_it.jsonl]
                                                  [--prompt eval/prompts/error_extraction_minimal.md]

--prompt replaces the app's prompt (backend/prompts/error_extraction.md) for this run only, to compare
prompt versions. eval/prompts/error_extraction_minimal.md is the same task without the rules
("only clear errors", merge repeats, smallest span) and without the example.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import config  # noqa: E402
from analysis.error_extractor import MALFORMED_ITEMS, extract_errors  # noqa: E402
from tutor import llm  # noqa: E402


def overlaps(a: str, b: str) -> bool:
    a, b = a.lower().strip(" .,!?"), b.lower().strip(" .,!?")
    return bool(a and b) and (a in b or b in a)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=config.LLM_MODEL)
    parser.add_argument("--data", default=str(ROOT / "eval" / "datasets" / "errors_it.jsonl"))
    parser.add_argument("--prompt", help="another prompt file for the error extractor (default: the app's)")
    args = parser.parse_args()
    if args.prompt:
        template, app_load_prompt = Path(args.prompt).read_text(encoding="utf-8"), llm.load_prompt
        llm.load_prompt = lambda name, /, **v: (template.format(**v) if name == "error_extraction"
                                                else app_load_prompt(name, **v))

    tp = fp = fn = 0
    MALFORMED_ITEMS["count"] = 0
    rows = [json.loads(line) for line in Path(args.data).read_text(encoding="utf-8").splitlines() if line.strip()]
    for row in rows:
        transcript = f"LEARNER: {row['learner_text']}"
        predicted = extract_errors(transcript, "Italian", "English", row.get("level", "A2"), model=args.model)
        gold = row["errors"]

        matched_gold = set()
        for p in predicted:
            hit = next((i for i, g in enumerate(gold) if i not in matched_gold and overlaps(p.original, g["original"])), None)
            if hit is None:
                fp += 1
            else:
                tp += 1
                matched_gold.add(hit)
        fn += len(gold) - len(matched_gold)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    print(f"model={args.model}  prompt={Path(args.prompt).name if args.prompt else 'app'}  n={len(rows)}  "
          f"TP={tp} FP={fp} FN={fn}")
    print(f"precision={precision:.3f}  recall={recall:.3f}  F1={f1:.3f}")
    print(f"malformed_items={MALFORMED_ITEMS['count']}")


if __name__ == "__main__":
    main()
