# Cold-start check: night flow as a share of inflow

Generated 2026-12-25 00:49 UTC by `python -m scripts.cold_start_check`.

Test: harder variant, validation seeds 100-129, 95400 scored DMA-days (pooled). 'Cold-start leaks' began before day 7. Thresholds are percentiles of healthy training days (seed 42). Not wired into the app.

| Method | Cold-start leaks never flagged | Cold-start leak days flagged | All leak days flagged | Leak precision | Leak-free days flagged | Leak-free DMAs ever flagged | Flagged on most days |
|---|---|---|---|---|---|---|---|
| Rules | 91 / 142 | 29.4% | 81.4% | 99.5% | 0.13% | 26 / 756 | 0 |
| Logistic regression | 45 / 142 | 31.9% | 84.5% | 99.0% | 0.28% | 110 / 756 | 0 |
| Logistic regression, retrained on harder data | 28 / 142 | 33.4% | 84.8% | 98.0% | 0.56% | 161 / 756 | 0 |
| Night share > 0.711 alone (p90) | 71 / 142 | 40.3% | 34.4% | 51.4% | 10.34% | 187 / 756 | 83 |
| Rules or night share > 0.711 | 49 / 142 | 55.7% | 87.3% | 72.7% | 10.43% | 206 / 756 | 83 |
| Logistic regression or night share > 0.711 | 28 / 142 | 57.4% | 89.9% | 73.0% | 10.56% | 267 / 756 | 83 |
| Night share > 0.733 alone (p95) | 78 / 142 | 34.3% | 28.9% | 62.1% | 5.61% | 149 / 756 | 37 |
| Rules or night share > 0.733 | 52 / 142 | 51.4% | 86.2% | 82.7% | 5.71% | 168 / 756 | 37 |
| Logistic regression or night share > 0.733 | 29 / 142 | 53.2% | 89.0% | 82.9% | 5.84% | 232 / 756 | 37 |
| Night share > 0.760 alone (p99) | 82 / 142 | 25.5% | 21.5% | 79.5% | 1.76% | 106 / 756 | 0 |
| Rules or night share > 0.760 | 54 / 142 | 45.3% | 84.8% | 93.5% | 1.87% | 127 / 756 | 0 |
| Logistic regression or night share > 0.760 | 30 / 142 | 47.3% | 87.7% | 93.3% | 2.01% | 196 / 756 | 0 |

## Night share of the 8 Data_Pack DMAs

| DMA | First real day | Latest real day |
|---|---|---|
| DMA-BRD-005 | 0.510 | 0.510 |
| DMA-DHN-003 | 0.763 | 0.759 |
| DMA-GUL-014 | 0.594 | 0.663 |
| DMA-JTR-002 | 0.736 | 0.736 |
| DMA-MDP-007 | 0.692 | 0.785 |
| DMA-MDP-019 | 0.648 | 0.648 |
| DMA-MOT-012 | 0.682 | 0.682 |
| DMA-UTT-011 | 0.664 | 0.664 |
