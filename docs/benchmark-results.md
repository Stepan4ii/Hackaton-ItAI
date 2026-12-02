# Benchmark Results

The official `benchmark.py` evaluator confirmed complete plans and zero remaining deficit on all **1,000 scenarios** in the published `benchmarks_v2` dataset. Total distance was **65,160.20 km**, down **35.64%** from the `greedy` baseline of **101,239.60 km**. Of the 1,000 plans, 984 covered less distance and 16 tied the baseline.

| Group | Scenarios | Greedy distance, km | Our distance, km | Reduction | Greedy mean makespan, min | Our mean makespan, min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy | 331 | 6,087.01 | 4,725.15 | 22.37% | 24.99 | 21.89 |
| Medium | 330 | 23,694.93 | 15,906.24 | 32.87% | 61.83 | 57.37 |
| Hard | 330 | 71,431.06 | 44,503.61 | 37.70% | 112.10 | 113.96 |
| Control | 9 | 26.60 | 25.20 | 5.26% | 5.33 | 5.78 |
| **Total** | **1,000** | **101,239.60** | **65,160.20** | **35.64%** | **65.71** | **63.84** |

The table sums trip distances within each group. Makespan is the finish time of the last van, averaged across scenarios. In the Hard group, mean makespan rose by 1.87 minutes while distance fell by 37.70%. All trips met their scenario deadlines.

The same evaluator checked both methods with explicit paths. For `greedy`, the script first replayed the supplied stop plan, extracted its traveled `edge_ids`, and then reevaluated the explicit plan. The script compares each scenario's hash with the manifest and checks both metrics against its own report. The solver logged 33 reroutes. The results quantify the improvement over `greedy` on this dataset. A global optimality gap was not measured.

## Reproduce the results

```powershell
$env:PYTHONPATH = 'src'
python -m scooter_rebalance.benchmarks benchmarks_v2 --moves 4
```

The per-scenario results go in `results/comparison.csv`. The group summary goes in `results/summary.json`.
