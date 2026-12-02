# Benchmark Results

The official `benchmark.py` evaluator confirmed complete plans and zero remaining deficit on all **1,000 scenarios** in the published `benchmarks_v2` dataset. This is the production comparison: **Greedy + hill climbing (HC)** versus the new default **Greedy + simulated annealing (SA)**.

| Group | Scenarios | Greedy distance, km | Greedy+HC distance, km | Greedy+SA distance, km | HC mean makespan, min | SA mean makespan, min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy | 331 | 6,087.01 | 4,725.15 | 4,666.27 | 21.89 | 21.75 |
| Medium | 330 | 23,694.93 | 15,906.24 | 15,402.19 | 57.37 | 55.55 |
| Hard | 330 | 71,431.06 | 44,503.61 | 43,912.53 | 113.96 | 116.17 |
| Control | 9 | 26.60 | 25.20 | 25.20 | 5.78 | 5.78 |
| **Total** | **1,000** | **101,239.60** | **65,160.20** | **64,006.19** | **63.84** | **63.92** |

**Greedy+HC** reduced distance by **35.64%** against the official Greedy baseline; **Greedy+SA** reduced it by **36.78%**. SA was **1.77%** shorter than HC with the same initializer. All 1,000 plans completed and met their deadlines.

| Comparison | Result |
| --- | ---: |
| SA vs official Greedy | 36.78% less distance, 984 wins / 16 ties / 0 losses |
| HC vs official Greedy | 35.64% less distance, 984 wins / 16 ties / 0 losses |
| SA vs HC | 1.77% less distance, 539 wins / 250 ties / 211 losses |
| SA vs own Greedy initializer | 10.97% less distance |

Both HC and SA start from the same best-of-four Greedy initializer: **71,891.35 km** before optimization. The official Greedy baseline is **101,239.60 km**. The 36.78% figure therefore includes the stronger initializer; it is not the isolated contribution of SA. HC used more route evaluations than SA, so the 1.77% comparison is not an equal-effort measurement.

Both 1,000-plan runs were independently replayed through the official evaluator: **1,000/1,000 complete, zero failures, zero distance or makespan mismatches**. The solver logged reroutes internally; the official replay used the exported explicit paths.

The historical **65,160.20 km / 35.64%** result belongs to **Greedy + hill climbing**, not Regret-2 + hill climbing. No 1,000-scenario Regret-2 benchmark exists. The 12-scenario Regret-2 and Tabu experiments are reported separately in [experiments.md](experiments.md).

## Reproduce the results

```bash
python3 -m scooter_rebalance.full_benchmark --archive benchmarks_v2.zip
```

This writes `results/sa_greedy_1000.csv`, `.json` and `.md`. The runner uses the internal simulator. To verify a solution independently, pass its JSON to `benchmarks_v2/benchmark.py evaluate`.

The older `python3 -m scooter_rebalance.benchmarks benchmarks_v2` command remains as a legacy official-evaluator comparison.
