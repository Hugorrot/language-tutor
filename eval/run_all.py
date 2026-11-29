"""Run the evaluation experiments in one go and keep every output.

Each experiment is run as its own process (exactly as you would run it by hand) and its output is
saved to eval/results/run_<date>/<name>.txt, with a summary.md listing what ran, how long it took
and whether it failed. Scripts that already save JSON (simulate, scenarios) still do so in
eval/results/. Nothing is skipped silently: a failed experiment is reported and the others go on.

Usage (from repo root, backend virtualenv active, API key in backend/.env):
  python eval/run_all.py                    # 1, 1 (comparison model), 2, 3, 7  (minutes, cheap)
  python eval/run_all.py --simulate         # also 4, the memory ablation (~15 min, see eval/README.md)
  python eval/run_all.py --only errors scenarios
  FAKE_LLM=1 python eval/run_all.py         # offline smoke test of the scripts themselves

Experiment 5 (cards) needs people to score the cards, and 6 (latency) needs real voice sessions,
so they are not run here: see eval/README.md.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import config  # noqa: E402

PY = sys.executable

# name -> (experiment number, command)
EXPERIMENTS = {
    "errors": ("1", [PY, "eval/eval_errors.py"]),
    "errors_comparison": ("1 baseline", [PY, "eval/eval_errors.py", "--model", config.EVAL_COMPARISON_MODEL]),
    "concepts": ("2", [PY, "eval/eval_concepts.py"]),
    "retrieval": ("3", [PY, "eval/eval_retrieval.py"]),
    "scenarios": ("7", [PY, "eval/eval_scenarios.py"]),
    "latency": ("6", [PY, "eval/eval_latency.py"]),
    "simulate": ("4", [PY, "eval/simulate.py"]),
}
DEFAULT = ["errors", "errors_comparison", "concepts", "retrieval", "scenarios", "latency"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", choices=list(EXPERIMENTS), help="run only these")
    parser.add_argument("--simulate", action="store_true", help="also run the memory ablation (slow)")
    args = parser.parse_args()

    names = args.only or DEFAULT + (["simulate"] if args.simulate else [])
    out_dir = ROOT / "eval" / "results" / f"run_{time.strftime('%Y%m%d_%H%M')}"
    out_dir.mkdir(parents=True, exist_ok=True)
    mode = "offline (FAKE_LLM=1)" if config.FAKE_LLM else f"live, LLM_MODEL={config.LLM_MODEL}"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}

    rows = []
    for name in names:
        number, cmd = EXPERIMENTS[name]
        print(f"== {number}: {name} ...", flush=True)
        start = time.perf_counter()
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        seconds = time.perf_counter() - start
        output = proc.stdout + (f"\n--- stderr ---\n{proc.stderr}" if proc.stderr.strip() else "")
        (out_dir / f"{name}.txt").write_text(f"$ {' '.join(cmd[1:])}\n\n{output}", encoding="utf-8")
        status = "ok" if proc.returncode == 0 else f"FAILED (exit {proc.returncode})"
        last = [line for line in proc.stdout.strip().splitlines() if line.strip()][-3:]
        print(f"   {status} in {seconds:.0f} s")
        for line in last:
            print(f"   | {line}")
        rows.append((number, name, status, seconds, last))

    lines = [f"# Evaluation run {out_dir.name}", "", f"Mode: {mode}  ", f"MEMORY_MODE: {config.MEMORY_MODE}", "",
             "| # | Experiment | Status | Time | Last lines of output |", "|---|---|---|---|---|"]
    for number, name, status, seconds, last in rows:
        tail = "<br>".join(line.replace("|", "\\|") for line in last)
        lines.append(f"| {number} | [{name}]({name}.txt) | {status} | {seconds:.0f} s | `{tail}` |" if tail
                     else f"| {number} | [{name}]({name}.txt) | {status} | {seconds:.0f} s | |")
    if config.FAKE_LLM:
        lines += ["", "**Offline run: the numbers measure the canned answers, not the model. Do not report them.**"]
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    failed = [r[1] for r in rows if r[2] != "ok"]
    print(f"\nSaved to {out_dir.relative_to(ROOT)}/ (summary.md + one .txt per experiment)")
    if failed:
        print(f"Failed: {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
