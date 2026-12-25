# Data quality and EDA report

Date: 2026-12-25. All data is synthetic. No source file was modified by this analysis.

> **Update, same day:** this report describes the code and data **before** the billing-day fix. Finding 1 is now fixed:
> labels put a running leak first, billing days are judged on night flow, and the tree trains on 160 DMAs.
> Rerunning the two scripts below will not reproduce the numbers in finding 1. Current results: `docs/VALIDATION_RESULTS.md`.

## 1. Datasets

| Dataset | Rows | Role |
|---|---|---|
| `Data_Pack/samples/dma_metrics.csv` | 17 | Provided daily DMA metrics |
| `data/generated/dma_metrics_history.csv` | 224 | Generated 28-day history |
| In-code generator, seed 42 | 2,400 raw, 2,120 scored | Labelled training set for the temporal tree |

The other tables (reports, work orders, crews, sites, pressure events, gazetteer) have 3 to 10 rows each. They feed rules, not a learned model.

## 2. Quality checks

| Check | Result |
|---|---|
| Exact duplicate rows, all CSVs | 0 |
| Duplicate (DMA, timestamp) in metrics | 0 |
| Missing required metric values | 0 |
| Night flow at or above inflow / 24 in metrics | 0 rows |
| Negative apparent loss in metrics | 9 rows (billing batches) |
| Missing model features in the scored set | 0 |

Meaningful blanks, left as they are: `ts_end` (event still running), `parent_dma_id` (all 8 blank), `ground_truth_tag` (untagged rows), report coordinates. `work_orders.csv` writes `null` as text in 2 rows of `assignee_role`; ingest stores it as NULL. `invalid_ingest.csv` is invalid on purpose.

## 3. Cleaning decisions

No rows were removed, imputed or changed. The first 7 days of each synthetic DMA have no baseline, so 280 of 2,400 rows are not scored.

## 4. Class balance (training set)

| normal | leak | billing | surge | leak + surge |
|---|---|---|---|---|
| 1,736 (81.9%) | 297 | 45 | 35 | 7 |

## 5. Findings

1. **Labels hide leaks on billing days.** The generator labels a day `billing` even when a leak is running. On 30 hard validation seeds (100-129) this is 475 of 1,750 billing days (27%).
   - The rules call a leak on 67 of the 475, the tree on 21. Neither calls a leak on any of the 1,275 leak-free billing days.
   - So the "false leak calls on billing days" in `docs/VALIDATION_RESULTS.md` count the same kind of day: detections of a running leak, scored as errors. This was checked on seeds 100-129, not on seed 7.
   - `app/roles/temporal.py` suppresses the leak rule whenever the billing signature is present. Fusion rule F2 (`app/fusion/policy.py`) then caps suspicion at 0.15, sends the DMA to meter audit and states that night flow is flat without checking it.
   - Tested alternative on billing days: call a leak when `nf_ratio >= 0.08` and `nf_z >= 3`. It catches 433 of 475 (91%) with 4 false alarms in 1,275 (0.3%). Not yet applied to the code. The generator keeps night flow unaffected by billing by construction.
2. **The baseline is never contaminated in the synthetic data.** No event starts before day 30, so 920 of 2,120 scored rows (43%) are normal by construction, and the 28-day baseline is clean when the first event arrives.
3. **Leak detection is close to a one-feature problem.** A depth-5 tree on apparent-loss z alone reaches leak F1 0.967, against 0.969 with all 10 features (validation seeds, original labels). With loss z and consumption z, macro-F1 is 0.760, against 0.755 with all 10.
4. **`nf_z` mostly duplicates `nf_ratio`.** The 3% floor on the night-flow scale makes `nf_z = nf_ratio / 0.03` on 97.8% of training rows and 59.7% of hard validation rows. Where the floor applies, `nf_z >= 3` means an uplift of at least 9%, so the 8% gate has no effect on that branch.
5. **Small leaks.** 11 of 304 leak days are below the 8% gate.
6. **Train and hard sets differ.** On normal days the standard deviation of loss z is 0.42 in training and 0.67 in hard seed 100.

## 6. Outliers (IQR, detection only)

| Feature | Flagged | Share of flagged rows that are events |
|---|---|---|
| night-flow uplift / night-flow z | 311 (14.7%) | 99.7% |
| apparent-loss z | 371 (17.5%) | 93.8% |
| inflow z | 272 (12.8%) | 96.0% |
| consumption z | 109 (5.1%) | 71.6% |
| CUSUM | 410 (19.3%) | 76.8% |

The outliers are mostly the events the model must detect. Do not delete or cap them. Full bounds: `outlier_report.csv`.

## 7. Preprocessing

| Item | Decision |
|---|---|
| Target | `label` (5 classes), unchanged |
| Excluded from predictors | `dma_id`, `ts`, `leak_onset`, `ground_truth_tag`, `source` |
| Scaling | None for trees. For logistic regression, `StandardScaler` inside a pipeline fitted on training data |
| Encoding | None needed: `loss_neg` and `flag_billing` are already 0/1 |
| High cardinality | No categorical predictors |
| Missing values | None after the 7-day warm-up is dropped |
| Imbalance | Class weights; more generated DMAs rather than SMOTE |
| Split | By generator seed, so DMAs never cross sets. Seed 7 was used in development; 100-129 are validation; 200+ are unused |

## 8. Plots (`plots/`)

| File | Shows |
|---|---|
| `scatter.png` | Without and with class hue; loss z separates leaks, consumption z separates surges and billing |
| `hist.png`, `kde.png` | Distributions without and with hue |
| `boxplots.png` | All continuous features |
| `violin.png`, `strip.png`, `swarm.png` | Three key features by class (swarm: at most 20 rows per class) |
| `correlation.png` | Feature correlation |
| `dma_night_flow.png` | Night flow per DMA, generated history and provided rows |

Class plots show the 7 leak + surge days as leak.

## 9. Reproduce

From the repo root, with `requirements.txt` plus `matplotlib` and `seaborn` installed:

```
python dataset_analysis_output/preprocessing_pipeline.py
python dataset_analysis_output/findings_check.py
```

`findings_check.py` covers findings 1, 3 and 4. Run here with Python 3.14.7, numpy 2.5.2, pandas 3.0.5, scikit-learn 1.9.0, which are newer than the versions pinned in `requirements-api.txt`.
