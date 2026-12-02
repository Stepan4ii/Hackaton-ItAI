# Preliminary Experiments

These are 12-scenario diagnostic experiments. They are not the 1,000-scenario production benchmark and were not replayed through the official evaluator. All plans completed in the internal simulator.

## Setup

- Scenarios: twelve `_s11` diagnostic cases, one easy/medium/hard case for each traffic period.
- Seeds: `0`, `1`, `2` for stochastic optimizers.
- Hill climbing: up to four accepted moves.
- SA: initial temperature `0.01`, minimum `1e-4`, cooling `0.95`, 20 iterations per temperature, 1,000 iterations and 20,000 route-evaluation cap.
- Tabu: tenure `7`, same iteration/evaluation caps.
- All approaches use the same selected initializer per row.

## Initializer comparison

Distance totals across the 12 cases, in km:

| Initializer | Construction only | + Hill climbing | + Simulated annealing (mean) | + SA (best seed) |
| --- | ---: | ---: | ---: | ---: |
| Greedy | 924.85 | 825.68 | 752.80 | 740.13 |
| Regret-2 | 855.10 | 840.31 | 824.06 | 816.50 |

Regret-2 produces a shorter initial plan, but Greedy+SA is substantially better after search and is the only configuration selected for production. All 12 cases in each cell completed.

## Tabu search

For comparison, the same 12 cases with Tabu Search:

| Initializer | Tabu mean distance, km | Mean makespan, min |
| --- | ---: | ---: |
| Greedy | 824.14 | 65.49 |
| Regret-2 | 832.05 | 64.63 |

Tabu was competitive with the initializer results but did not beat Greedy+SA. These are preliminary 12-scenario results only; no 1,000-scenario Tabu benchmark was run.

## Reproduce

Extract the benchmark archive and run the diagnostic harness:

```bash
tar -xf benchmarks_v2.zip
python3 -m scooter_rebalance.meta_benchmark benchmarks_v2/cases
```

The harness writes `results/metaheuristics_12.csv`, `.json` and `.md`. The 1,000-scenario comparison is in [benchmark-results.md](benchmark-results.md).
