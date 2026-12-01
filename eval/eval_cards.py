"""Flashcard quality: human rubric + LLM-as-a-judge, and how much they agree.

Steps (from repo root):
0. python eval/eval_cards.py generate
     makes cards to score: the 101 sentences of datasets/errors_it.jsonl go through the app's own
     pipeline (error extraction -> card generation) into eval/results/cards_eval.db.
     Grouped by level, 4 sentences per session, one learner per level. Concept grouping is skipped,
     so each mistake gets its own cards. Then: export --db eval/results/cards_eval.db
1. python eval/eval_cards.py export [--db PATH] [--n 50]
     writes eval/cards_rubric_TEMPLATE.csv (read by the judge) and eval/cards_rubric_TEMPLATE.xlsx.
     Each scorer copies the .xlsx to cards_rubric_<name>.xlsx (or the .csv to .csv) and fills
     correct / useful / level_ok with 1-3, without looking at the others' scores.
2. python eval/eval_cards.py judge
     the LLM judge (EVAL_COMPARISON_MODEL) scores the same cards -> eval/cards_rubric_judge.csv
3. python eval/eval_cards.py report
     mean score per criterion per scorer, and agreement (exact match %, Cohen's kappa)
     for every pair of scorers, including human vs judge.

--db can point to a database made by eval/simulate.py (path printed at the start of a run),
so there are enough cards even before real users.
"""
import argparse
import csv
import itertools
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import config  # noqa: E402
from data import db  # noqa: E402
from tutor import llm  # noqa: E402
from analysis.error_extractor import extract_errors  # noqa: E402
from cards import scheduler  # noqa: E402
from cards.generator import generate_cards  # noqa: E402
import xlsx  # noqa: E402  (eval/xlsx.py, next to this file)

EVAL_DIR = ROOT / "eval"
TEMPLATE = EVAL_DIR / "cards_rubric_TEMPLATE.csv"
TEMPLATE_XLSX = EVAL_DIR / "cards_rubric_TEMPLATE.xlsx"
# Spreadsheet column order: what a scorer reads, left to right, then the scores.
SHEET_COLUMNS = ["card_id", "level", "kind", "original", "correction", "front", "back", "explanation",
                 "correct", "useful", "level_ok", "target_language", "explanation_language"]
SHEET_WIDTHS = [8, 7, 9, 28, 28, 38, 26, 50, 10, 10, 10, 14, 14]
RUBRIC = [
    ["How to score", ""],
    ["", "Read the learner's sentence (original), the right form (correction), then the card: front (the question), "
         "back (the answer) and the explanation. Fill the three yellow columns with 1, 2 or 3. "
         "Do not look at the other scorers' sheets."],
    ["Card kinds", "cloze = fill the gap (___) with the back; reverse = translate the front into the target language; "
                   "vocab = give the meaning of a word."],
    ["correct", "3 = front, back and explanation are all correct; 2 = a small problem (awkward wording, the back "
                "has two possible answers); 1 = a real error."],
    ["useful", "3 = it practises exactly the learner's mistake; 2 = related but not quite the mistake; "
               "1 = does not help with this mistake."],
    ["level_ok", "3 = right for the learner's level; 2 = a bit too easy or too hard; 1 = clearly the wrong level."],
    ["Saving", "Keep the .xlsx format and the column names. File name: cards_rubric_<yourname>.xlsx in eval/."],
]
JUDGE = EVAL_DIR / "cards_rubric_judge.csv"
CRITERIA = ["correct", "useful", "level_ok"]
CARD_COLUMNS = ["card_id", "kind", "front", "back", "explanation", "original", "correction",
                "level", "target_language", "explanation_language"]


GENERATED_DB = EVAL_DIR / "results" / "cards_eval.db"
SENTENCES = EVAL_DIR / "datasets" / "errors_it.jsonl"


def generate(per_session: int) -> None:
    """Run the dataset sentences through extraction and card generation, as the app does at session end."""
    import json
    if GENERATED_DB.exists():
        sys.exit(f"{GENERATED_DB} already exists: delete it first to make new cards.")
    db.DB_PATH = GENERATED_DB
    db.init_db()
    lang, expl = "Italian", "English"
    rows = [json.loads(line) for line in SENTENCES.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_level: dict[str, list[str]] = {}
    for r in rows:
        by_level.setdefault(r["level"], []).append(r["learner_text"])
    for level, sentences in sorted(by_level.items()):
        learner_id = db.execute("INSERT INTO learners (name, target_language, explanation_language, level) "
                                "VALUES (?, ?, ?, ?)", (f"eval {level}", lang, expl, level))
        db.set_level(learner_id, lang, level)
        for start in range(0, len(sentences), per_session):
            chunk = sentences[start:start + per_session]
            session_id = db.execute("INSERT INTO sessions (learner_id, scenario, language, ended_at) "
                                    "VALUES (?, 'free conversation', ?, datetime('now'))", (learner_id, lang))
            for s in chunk:
                db.add_message(session_id, "user", s)
            transcript = "\n".join(f"LEARNER: {s}" for s in chunk)
            errors = extract_errors(transcript, lang, expl, level)
            error_ids = [db.execute(
                """INSERT INTO errors (session_id, learner_id, language, type, original, correction, rule, target_word)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (session_id, learner_id, lang, e.type, e.original, e.correction, e.rule, e.target_word))
                for e in errors]
            drafts = generate_cards(errors, error_ids, lang, expl, level)
            for c in drafts:
                state, due = scheduler.new_card_state()
                db.execute("""INSERT INTO cards (learner_id, error_id, language, kind, front, back, explanation,
                                                 fsrs_state, due) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                           (learner_id, c.error_id, lang, c.kind, c.front, c.back, c.explanation, state, due))
            print(f"{level} session {start // per_session + 1}: {len(chunk)} sentences, "
                  f"{len(errors)} errors, {len(drafts)} cards")
    total = db.query_one("SELECT COUNT(*) AS n FROM cards")["n"]
    print(f"\n{total} cards in {GENERATED_DB}\n"
          f"Next: python eval/eval_cards.py export --db {GENERATED_DB.relative_to(ROOT)}")


def export(db_path: str | None, n: int, seed: int) -> None:
    if db_path:
        db.DB_PATH = Path(db_path)
    rows = db.query(
        """SELECT c.id AS card_id, c.kind, c.front, c.back, c.explanation, e.original, e.correction,
                  l.level, l.target_language, l.explanation_language
           FROM cards c JOIN learners l ON l.id = c.learner_id LEFT JOIN errors e ON e.id = c.error_id
           WHERE c.deleted = 0""")
    random.Random(seed).shuffle(rows)
    rows = sorted(rows[:n], key=lambda r: r["card_id"])
    with TEMPLATE.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CARD_COLUMNS + CRITERIA)
        w.writeheader()
        for r in rows:
            w.writerow({**{k: r[k] for k in CARD_COLUMNS}, **{c: "" for c in CRITERIA}})
    write_sheet(rows)
    print(f"Wrote {len(rows)} cards to {TEMPLATE} and {TEMPLATE_XLSX}.\n"
          f"Each scorer copies the .xlsx to cards_rubric_<yourname>.xlsx and fills the yellow columns.")


def write_sheet(rows: list[dict]) -> None:
    style_of = lambda col: xlsx.SCORE if col in CRITERIA else xlsx.WRAP   # noqa: E731
    data = [SHEET_COLUMNS] + [[r[c] if c not in CRITERIA else "" for c in SHEET_COLUMNS] for r in rows]
    styles = [[xlsx.HEADER] * len(SHEET_COLUMNS)] + [[style_of(c) for c in SHEET_COLUMNS] for _ in rows]
    first, last = SHEET_COLUMNS.index(CRITERIA[0]), SHEET_COLUMNS.index(CRITERIA[-1])
    validation = f"{xlsx._col(first)}2:{xlsx._col(last)}{len(rows) + 1}"
    xlsx.write(TEMPLATE_XLSX, [
        {"name": "Cards", "rows": data, "styles": styles, "widths": SHEET_WIDTHS,
         "freeze_header": True, "validation": validation},
        {"name": "Rubric", "rows": RUBRIC, "styles": [[xlsx.HEADER, xlsx.WRAP]] * len(RUBRIC), "widths": [16, 110]},
    ])


def load_scores(path: Path) -> list[dict]:
    if path.suffix == ".xlsx":
        return xlsx.read_first_sheet(path)
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def judge(model: str) -> None:
    rows = list(csv.DictReader(TEMPLATE.open(encoding="utf-8")))
    prompt_template = (EVAL_DIR / "prompts" / "judge_card.md").read_text(encoding="utf-8")
    out = []
    for r in rows:
        prompt = prompt_template.format(**{k: r.get(k) or "" for k in CARD_COLUMNS})
        data = llm.call_llm_json([{"role": "user", "content": prompt}], model=model)
        scores = {c: data.get(c, "") for c in CRITERIA}
        out.append({**{k: r[k] for k in CARD_COLUMNS}, **scores, "comment": data.get("comment", "")})
        print(f"card {r['card_id']}: {scores}")
    with JUDGE.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CARD_COLUMNS + CRITERIA + ["comment"])
        w.writeheader()
        w.writerows(out)
    print(f"Wrote {JUDGE}")


def cohen_kappa(a: list[int], b: list[int]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def report() -> None:
    files = sorted(p for p in [*EVAL_DIR.glob("cards_rubric_*.csv"), *EVAL_DIR.glob("cards_rubric_*.xlsx")]
                   if p.stem != "cards_rubric_TEMPLATE" and not p.name.startswith("~$"))
    by_name = {}
    for p in files:    # one file per scorer; a filled .xlsx wins over an untouched .csv copy
        name = p.stem.removeprefix("cards_rubric_")
        if name not in by_name or p.suffix == ".xlsx":
            by_name[name] = p
    if not by_name:
        print("No scored files yet (cards_rubric_<name>.xlsx or .csv).")
        return
    scores = {}   # scorer -> {card_id -> {criterion: int}}
    for name, p in sorted(by_name.items()):
        scores[name] = {}
        for r in load_scores(p):
            try:
                card = str(int(float(r["card_id"])))
                values = {c: int(float(r[c])) for c in CRITERIA}
            except (ValueError, TypeError, KeyError):
                continue   # not scored yet
            if all(v in (1, 2, 3) for v in values.values()):
                scores[name][card] = values

    print("Mean score (1-3) per scorer")
    print(f"{'scorer':<12} {'cards':>6} " + " ".join(f"{c:>9}" for c in CRITERIA))
    for name, s in scores.items():
        means = [sum(v[c] for v in s.values()) / len(s) if s else 0 for c in CRITERIA]
        print(f"{name:<12} {len(s):>6} " + " ".join(f"{m:>9.2f}" for m in means))

    print("\nAgreement per pair of scorers (exact match % / Cohen's kappa)")
    for x, y in itertools.combinations(scores, 2):
        common = sorted(set(scores[x]) & set(scores[y]))
        if not common:
            continue
        parts = []
        for c in CRITERIA:
            a = [scores[x][i][c] for i in common]
            b = [scores[y][i][c] for i in common]
            exact = sum(p == q for p, q in zip(a, b)) / len(common)
            parts.append(f"{c}: {exact:.0%} / {cohen_kappa(a, b):.2f}")
        print(f"{x} vs {y} ({len(common)} cards): " + "   ".join(parts))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--per-session", type=int, default=4)
    e = sub.add_parser("export")
    e.add_argument("--db")
    e.add_argument("--n", type=int, default=50)
    e.add_argument("--seed", type=int, default=0)
    j = sub.add_parser("judge")
    j.add_argument("--model", default=config.EVAL_COMPARISON_MODEL)
    sub.add_parser("report")
    args = parser.parse_args()
    if args.cmd == "generate":
        generate(args.per_session)
    elif args.cmd == "export":
        export(args.db, args.n, args.seed)
    elif args.cmd == "judge":
        judge(args.model)
    else:
        report()


if __name__ == "__main__":
    main()
