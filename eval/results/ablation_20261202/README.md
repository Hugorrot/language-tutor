# Memory ablation before and after the planner fix (1–2 December)

Two live runs of `eval/simulate.py --repeats 5` (gpt-6-luna tutor and learners, gpt-6-sol judge,
3 learners × 4 sessions × 6 turns, scripted session 1 shared by all modes, one simulated day between
sessions). Code: PR #33 (`6da0f50`). The second run adds the planner change from this PR and
nothing else.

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
- Compare modes within one run, not across days. sql has the same code in both runs but fell from
  52% to 40%: its targets were used less often on 2 December, so the models behaved differently.
- The gain comes mostly from how the targets are worded, which the concept grouping makes
  possible. The sql baseline still shows rules only for its two most frequent mistakes; it was
  not tested with the same wording.
- It measures whether the tutor brings back known mistakes, not whether the learner improves.
  Three simulated learners, one model setup.
