"""Latency per tutor turn, from timings stored in the database by real sessions.

Usage (from repo root):  python eval/eval_latency.py [--since 2026-12-02]
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from data import db  # noqa: E402

# "memory" = vector DB retrieval for the turn (embedding + search). Older turns don't have it (counted as 0).


def p90(values: list[int]) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(round(0.9 * (len(s) - 1))))]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", default="", help="only turns from this UTC date/time on, e.g. 2026-12-02 or '2026-12-02 15:00'")
    args = parser.parse_args()
    rows = db.query("SELECT timings FROM messages WHERE role = 'tutor' AND timings != '{}' AND created_at >= ?",
                    (args.since,))
    timings = [json.loads(r["timings"]) for r in rows]
    timings = [t for t in timings if t.get("total")]
    if not timings:
        print("No timed turns yet. Have a few voice conversations first.")
        return
    print(f"turns={len(timings)}" + (f" since {args.since}" if args.since else ""))
    for key in ("asr", "memory", "llm", "tts", "total"):
        vals = [t.get(key, 0) for t in timings]
        print(f"{key:>12}: median={statistics.median(vals):7.0f}  mean={statistics.mean(vals):7.0f}  "
              f"p90={p90(vals):7.0f} ms")
    # Wait until the tutor's voice starts: what the learner feels. Stored since 2 December (turns before have none).
    first = [t["first_audio"] for t in timings if "first_audio" in t]
    if first:
        print(f"{'first_audio':>12}: median={statistics.median(first):7.0f}  mean={statistics.mean(first):7.0f}  "
              f"p90={p90(first):7.0f} ms   (n={len(first)})")
        slow = sum(t.get("tts_timeouts", 0) for t in timings)
        print(f"sentences read by the browser because the voice was too slow: {slow}")
    print("tts and total run until the LAST sentence is synthesised; later sentences overlap with playback.")


if __name__ == "__main__":
    main()
