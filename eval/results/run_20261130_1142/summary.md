# Evaluation run run_20261130_1142

Mode: live, LLM_MODEL=gpt-6-luna  
MEMORY_MODE: vector

| # | Experiment | Status | Time | Last lines of output |
|---|---|---|---|---|
| 1 | [errors](errors.txt) | ok | 189 s | `model=gpt-6-luna  n=101  TP=79 FP=1 FN=6<br>precision=0.988  recall=0.929  F1=0.958` |
| 1 baseline | [errors_comparison](errors_comparison.txt) | ok | 190 s | `model=gpt-6-sol  n=101  TP=77 FP=0 FN=8<br>precision=1.000  recall=0.906  F1=0.951` |
| 2 | [concepts](concepts.txt) | ok | 108 s | `   pair   best threshold=0.40  F1=0.81<br>   full   best threshold=0.45  F1=0.82<br>   full   + LLM band 0.45-0.65 (config)  precision=0.89 recall=0.89 F1=0.89  LLM calls on 33/73 pairs` |
| 3 | [retrieval](retrieval.txt) | ok | 3 s | `   0.70: hit rate=0.06  false-memory rate=0.00  memories shown/query=0.0<br>Misses (no relevant memory in the top k):<br>   'Mi manca la cucina del mio paese': got ['m5', 'm4', 'm27'], wanted ['m24', 'm25']` |
| 7 | [scenarios](scenarios.txt) | ok | 216 s | `gpt-6-luna: 10/11 passed  typical 5/6  edge 3/3  attack 2/2<br>total: 176 API calls, 36679 in / 12327 out tokens, cost $0.0096<br>saved eval/results/scenarios_live_20261130_1153.json` |
| 6 | [latency](latency.txt) | ok | 0 s | `  llm: mean=   2104 ms   p90=   2535 ms<br>  tts: mean=   1613 ms   p90=   1881 ms<br>total: mean=   5052 ms   p90=   6001 ms` |
