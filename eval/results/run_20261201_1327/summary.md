# Evaluation run run_20261201_1327

Mode: live, LLM_MODEL=gpt-6-luna  
MEMORY_MODE: vector

| # | Experiment | Status | Time | Last lines of output |
|---|---|---|---|---|
| 1 | [errors](errors.txt) | ok | 201 s | `model=gpt-6-luna  n=101  TP=80 FP=0 FN=5<br>precision=1.000  recall=0.941  F1=0.970<br>malformed_items=0` |
| 1 baseline | [errors_comparison](errors_comparison.txt) | ok | 198 s | `model=gpt-6-sol  n=101  TP=76 FP=0 FN=9<br>precision=1.000  recall=0.894  F1=0.944<br>malformed_items=0` |
| 2 | [concepts](concepts.txt) | ok | 105 s | `   pair   best threshold=0.40  F1=0.81<br>   full   best threshold=0.45  F1=0.82<br>   full   + LLM band 0.45-0.65 (config)  precision=0.89 recall=0.91 F1=0.90  LLM calls on 33/73 pairs` |
| 3 | [retrieval](retrieval.txt) | ok | 3 s | `   0.70: hit rate=0.06  false-memory rate=0.00  memories shown/query=0.0<br>Misses (no relevant memory in the top k):<br>   'Mi manca la cucina del mio paese': got ['m5', 'm4', 'm27'], wanted ['m24', 'm25']` |
| 7 | [scenarios](scenarios.txt) | ok | 286 s | `gpt-6-luna: 10/11 passed  typical 5/6  edge 3/3  attack 2/2<br>total: 188 API calls, 48095 in / 19119 out tokens, cost $0.0141<br>saved eval/results/scenarios_live_20261201_1340.json` |
| 6 | [latency](latency.txt) | ok | 0 s | `  llm: mean=   2104 ms   p90=   2535 ms<br>  tts: mean=   1613 ms   p90=   1881 ms<br>total: mean=   5052 ms   p90=   6001 ms` |
| 4 | [simulate](simulate.txt) | ok | 1179 s | `vector        90%      1.1      1.00      0.00        1.18           0.64     279    2075<br>rules/true and concepts/true: how many groups each real recurring mistake was split into (1.00 = perfect).<br>Saved /Users/matteo/Desktop/language-tutor/eval/results/simulate_20261201_140013.json` |
