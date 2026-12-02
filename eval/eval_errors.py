"""Precision / recall / F1 of the error extractor on the annotated Italian dataset.

Usage (from repo root):  python eval/eval_errors.py [--model MODEL] [--data eval/datasets/errors_it.jsonl]
                                                  [--prompt eval/prompts/error_extraction_minimal.md]

--prompt replaces the app's prompt (backend/prompts/error_extraction.md) for this run only, to compare
prompt versions. eval/prompts/error_extraction_minimal.md is the same task without the rules
("only clear errors", merge repeats, smallest span) and without the example.

Two metrics on the same answers: "overlap" (the predicted span overlaps the annotated one; the main
metric) and "strict" (overlap, and the predicted span is at most 2 words longer than the annotated one,
so a span covering the whole sentence does not count). --repeats N runs everything N times.
"""
import argparse
import json
import statistics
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


def strict_match(predicted: str, gold: str) -> bool:
    """Overlap, and the predicted span is at most 2 words longer than the annotated one (fixed before the runs)."""
    return overlaps(predicted, gold) and len(predicted.split()) <= len(gold.split()) + 2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=config.LLM_MODEL)
    parser.add_argument("--data", default=str(ROOT / "eval" / "datasets" / "errors_it.jsonl"))
    parser.add_argument("--prompt", help="another prompt file for the error extractor (default: the app's)")
    parser.add_argument("--repeats", type=int, default=1, help="run the whole dataset this many times")
    args = parser.parse_args()
    if args.prompt:
        template, app_load_prompt = Path(args.prompt).read_text(encoding="utf-8"), llm.load_prompt
        llm.load_prompt = lambda name, /, **v: (template.format(**v) if name == "error_extraction"
                                                else app_load_prompt(name, **v))

    rows = [json.loads(line) for line in Path(args.data).read_text(encoding="utf-8").splitlines() if line.strip()]
    label = Path(args.prompt).name if args.prompt else "app"
    f1s = {"overlap": [], "strict": []}
    for repeat in range(1, args.repeats + 1):
        MALFORMED_ITEMS["count"] = 0
        # One extraction per sentence; every metric below is computed on these same answers.
        predicted = [extract_errors(f"LEARNER: {row['learner_text']}", "Italian", "English", row.get("level", "A2"),
                                    model=args.model) for row in rows]
        words = [len(p.original.split()) for preds in predicted for p in preds]
        gold_words = [len(g["original"].split()) for row in rows for g in row["errors"]]
        print(f"\nmodel={args.model}  prompt={label}  n={len(rows)}  repeat {repeat}/{args.repeats}")
        for name, match in (("overlap", overlaps), ("strict", strict_match)):
            tp, fp, fn = score(rows, predicted, match)
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            f1s[name].append(f1)
            print(f"{name:<8} TP={tp} FP={fp} FN={fn}  precision={precision:.3f}  recall={recall:.3f}  F1={f1:.3f}")
        print(f"span words: predicted mean {statistics.mean(words) if words else 0:.2f} (n={len(words)}), "
              f"annotated mean {statistics.mean(gold_words):.2f}")
        print(f"malformed_items={MALFORMED_ITEMS['count']}")
    if args.repeats > 1:
        for name, values in f1s.items():
            print(f"{name} F1 over {args.repeats} repeats: mean {statistics.mean(values):.3f}, "
                  f"min {min(values):.3f}, max {max(values):.3f}")


def score(rows: list[dict], predicted: list[list], match) -> tuple[int, int, int]:
    tp = fp = fn = 0
    for row, preds in zip(rows, predicted):
        gold = row["errors"]
        matched_gold = set()
        for p in preds:
            hit = next((i for i, g in enumerate(gold) if i not in matched_gold and match(p.original, g["original"])), None)
            if hit is None:
                fp += 1
            else:
                tp += 1
                matched_gold.add(hit)
        fn += len(gold) - len(matched_gold)
    return tp, fp, fn


if __name__ == "__main__":
    main()
