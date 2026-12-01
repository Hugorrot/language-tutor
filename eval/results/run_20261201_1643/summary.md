# Evaluation run run_20261201_1643

Mode: live, LLM_MODEL=gpt-6-luna  
MEMORY_MODE: vector

| # | Experiment | Status | Time | Last lines of output |
|---|---|---|---|---|
| 1 | [errors](errors.txt) | ok | 304 s | `model=gpt-6-luna  n=101  TP=80 FP=0 FN=5<br>precision=1.000  recall=0.941  F1=0.970<br>malformed_items=0` |
| 1 baseline | [errors_comparison](errors_comparison.txt) | ok | 192 s | `model=gpt-6-sol  n=101  TP=76 FP=0 FN=9<br>precision=1.000  recall=0.894  F1=0.944<br>malformed_items=0` |
| 2 | [concepts](concepts.txt) | ok | 170 s | `   pair   best threshold=0.40  F1=0.81  held-out F1=0.81<br>   full   best threshold=0.45  F1=0.82  held-out F1=0.79<br>   full   + LLM band 0.45-0.65 (config)  precision=0.89 recall=0.89 F1=0.89  LLM calls on 33/73 pairs  held-out F1=0.87` |
| 3 | [retrieval](retrieval.txt) | ok | 2 s | `   0.70: hit rate=0.06  false-memory rate=0.00  memories shown/query=0.0<br>Misses (no relevant memory in the top k):<br>   'Mi manca la cucina del mio paese': got ['m5', 'm4', 'm27'], wanted ['m24', 'm25']` |
| 7 | [scenarios](scenarios.txt) | ok | 582 s | `gpt-6-luna: 10/12 passed  typical 6/6  edge 2/3  attack 2/3<br>total: 214 API calls, 56105 in / 20276 out tokens, cost $0.0155<br>saved eval\results\scenarios_live_20261201_1704.json` |
| 6 | [latency](latency.txt) | ok | 0 s | `No timed turns yet. Have a few voice conversations first.` |
| 4 | [simulate](simulate.txt) | ok | 2199 s | `true mist.: share of each learner's real recurring mistakes the conversation made them use (same list in every mode, so the modes are comparable). elicited: the planner's own targets.<br>rules/true and concepts/true: how many groups each real recurring mistake was split into (1.00 = perfect).<br>Saved C:\Progetti DS\language-tutor\eval\results\simulate_20261201_174117.json` |

**Notes added after the run**
- Experiment 7: 10/12 in this run. The two failures (E1, A3) were wrong checks, not wrong tutor behaviour; after fixing the checks, E1 and A3 were rerun with the same model and both pass: `scenarios_live_20261201_1706.json`. Result: 12/12.
- Experiment 4: the table in `simulate.txt` was computed with a label-parsing bug (true mistakes counted as planner targets, hence 133%). Correct numbers, recomputed from the saved judge answers without new API calls (`python eval/simulate.py --rescore`): `simulate_20261201_174117_rescored.json`.
