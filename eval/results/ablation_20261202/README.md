# Memory ablation before and after the planner fix (1–2 December)

Two live runs of `eval/simulate.py --repeats 5` (gpt-6-luna tutor and learners, gpt-6-sol judge,
3 learners × 4 sessions × 6 turns, scripted session 1 shared by all modes, one simulated day between
sessions). Code: PR #33 (`6da0f50`). The second run adds the first version of the planner change
in PR #35 (`8011e40`, targets like "avere: La edad se expresa con avere.") and nothing else.

**Superseded by the run on `main`.** On 2 December Matteo changed the planner on `main` so that every
target is the rule with its key word in both sql and vector mode, and reran the ablation
(`eval/results/simulate_20261202_115737.json`: none 4%, sql 72%, vector 68%; vector − sql −3
[−11, +4]). That run is the fair comparison and the one the report uses. PR #35 now builds on that
version, so neither run below measures its final code. They show why the wording matters.

| Run | none | sql | vector | vector − sql (95% interval) | Cost |
|---|---|---|---|---|---|
| before (1 Dec) | 7% | 52% | 31% | −20.6 [−30.1, −12.1] | $1.71 |
| after (2 Dec) | 5% | 40% | 64% | +24.2 [+14.3, +34.0] | $1.89 |

Metric: share of each learner's real recurring mistakes the conversation made them use again in
sessions 2–4. Both runs: 0 judge failures, and every later session had recorded mistakes to remember.

**What changed.** In vector mode the planner merged the targets of one mistake and kept the card's
word ("avere"), which dropped the rule. Both modes' plans cover about the same mistakes (before:
vector 118 of 164 checks, sql 120), but a mistake shown with its rule was used again about 80% of the
time, and one shown with only a word about 35%. Before the fix, vector showed the rule for 15
covered mistakes; after it, for all 117.

**Read with care.**
- Compare modes within one run, not across runs. sql has the same code in both runs but fell from
  52% to 40%. Each run writes its own shared session 1, so two runs start from different recorded
  mistakes and card words; the intervals only cover the variation inside one run.
- The gain came from how the targets are worded, not from the vector memory itself: in these runs
  sql showed rules only for its two most frequent mistakes. Once both modes got the rule (the run
  on `main`), vector and sql were on par.
- It measures whether the tutor brings back known mistakes, not whether the learner improves.
  Three simulated learners, one model setup.
