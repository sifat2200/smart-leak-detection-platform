# Validation results (generated)

Generated 2026-12-24 23:39 UTC by `python -m scripts.validate_models`. Method: see docs/VALIDATION.md. `ground_truth_tag` is used here only, never in ranking.

## 1. Temporal classifier on held-out synthetic data

Train: seed 42, 160 DMAs x 60 days (normal noise). Test: seed 7 **hard** variant, 60 DMAs x 60 days, 3180 scored DMA-days (first 7 days without baseline excluded). Labels come from the generator.

A day with both a leak and a billing batch counts as a leak day; 'billing days' below are leak-free.

| Method | Macro-F1 | Leak recall | Leak precision | False leak calls on billing days | on surge-only days | Leaks caught on billing days |
|---|---|---|---|---|---|---|
| Rules (primary) | 0.711 | 0.976 | 0.985 | 0 / 50 | 0 / 36 | 13 / 13 |
| Decision tree (second opinion) | 0.730 | 0.994 | 0.906 | 0 / 50 | 0 / 36 | 13 / 13 |
| Naive baseline (night flow > +15%) | 0.382 | 0.900 | 1.000 | 0 | 0 | 12 / 13 |

Rule/tree agreement: 93.1% of days (disagreement lowers confidence in production).

Confusion matrix (rules; rows = truth, cols = predicted):

| truth \ pred | normal | leak | billing | surge | leak_surge |
|---|---|---|---|---|---|
| normal | 2709 | 5 | 0 | 40 | 0 |
| leak | 8 | 322 | 0 | 0 | 1 |
| billing | 0 | 0 | 50 | 0 | 0 |
| surge | 16 | 0 | 0 | 20 | 0 |
| leak_surge | 0 | 8 | 0 | 0 | 1 |

Leak onset detection (rules): 30/30 leaks detected; median delay 0.0 days, 90th pct 1.0 days (ramps take 1-5 days; small uplifts < 8% are intentionally not flagged).

```
              precision    recall  f1-score   support

      normal       0.99      0.98      0.99      2754
        leak       0.96      0.97      0.97       331
     billing       1.00      1.00      1.00        50
       surge       0.33      0.56      0.42        36
  leak_surge       0.50      0.11      0.18         9

    accuracy                           0.98      3180
   macro avg       0.76      0.72      0.71      3180
weighted avg       0.98      0.98      0.98      3180

```

## 1b. Baselines over 30 seeds

Train: seed 42, 160 DMAs. Test: seeds 100-129, hard variant, 60 DMAs each; mean +/- std over seeds. The learned models use the same same-day features as the production tree with fixed settings (no tuning); the rules also use the CUSUM state.

These are **validation** seeds: the billing-day rule and the tree's training size were chosen on them. They are not a final test.

| Method | Accuracy | Macro-F1 | Leak recall | Leak precision | Leak F1 | Leaks caught on billing days | Leak calls on leak-free billing days |
|---|---|---|---|---|---|---|---|
| Always normal | 0.828 +/- 0.021 | 0.181 +/- 0.002 | 0.000 +/- 0.000 | 0.000 +/- 0.000 | 0.000 +/- 0.000 | 0 / 475 | 0 / 1275 |
| Night flow > +15% | 0.945 +/- 0.010 | 0.373 +/- 0.010 | 0.835 +/- 0.071 | 1.000 +/- 0.000 | 0.908 +/- 0.044 | 394 / 475 | 0 / 1275 |
| Logistic regression | 0.940 +/- 0.005 | 0.737 +/- 0.027 | 0.977 +/- 0.014 | 0.983 +/- 0.007 | 0.980 +/- 0.008 | 431 / 475 | 3 / 1275 |
| Random forest | 0.965 +/- 0.004 | 0.829 +/- 0.028 | 0.990 +/- 0.008 | 0.884 +/- 0.030 | 0.934 +/- 0.018 | 451 / 475 | 12 / 1275 |
| Decision tree (second opinion) | 0.929 +/- 0.005 | 0.721 +/- 0.025 | 0.989 +/- 0.009 | 0.938 +/- 0.015 | 0.963 +/- 0.010 | 441 / 475 | 9 / 1275 |
| Rules (primary) | 0.970 +/- 0.005 | 0.734 +/- 0.032 | 0.939 +/- 0.026 | 0.993 +/- 0.005 | 0.965 +/- 0.014 | 434 / 475 | 4 / 1275 |

Paired comparison with the rules, seed by seed (Wilcoxon signed-rank test, Bonferroni-corrected for 10 tests):

| Method | Macro-F1 minus rules | Seeds above rules | Adjusted p | Leak F1 minus rules | Seeds above rules | Adjusted p |
|---|---|---|---|---|---|---|
| Always normal | -0.553 | 0 / 30 | 1.9e-08 | -0.965 | 0 / 30 | 1.9e-08 |
| Night flow > +15% | -0.361 | 0 / 30 | 1.9e-08 | -0.057 | 0 / 30 | 1.9e-08 |
| Logistic regression | +0.003 | 19 / 30 | 1 | +0.015 | 29 / 30 | 3.7e-08 |
| Random forest | +0.095 | 30 / 30 | 1.9e-08 | -0.031 | 1 / 30 | 3.7e-08 |
| Decision tree (second opinion) | -0.013 | 12 / 30 | 1 | -0.002 | 12 / 30 | 1 |

## 2. Real Data_Pack rows with ground_truth_tag

Includes scenario A and D overlays and the holdout injection (BRD-005 leak, UTT-011 negative control).

| DMA | ts | ground_truth_tag | rule label | tree label | correct |
|---|---|---|---|---|---|
| DMA-BRD-005 | 2025-12-02T00:00:00Z | physical_leak_onset | leak | leak | yes |
| DMA-DHN-003 | 2025-11-30T00:00:00Z | billing_batch_artifact | billing | billing | yes |
| DMA-GUL-014 | 2025-12-01T00:00:00Z | physical_leak_onset | leak | leak | yes |
| DMA-JTR-002 | 2025-12-02T00:00:00Z | billing_batch_artifact | billing | billing | yes |
| DMA-MDP-007 | 2025-11-29T00:00:00Z | heat_demand_surge | surge | surge | yes |
| DMA-MDP-007 | 2025-11-30T00:00:00Z | physical_leak_onset | leak | leak_surge | yes |
| DMA-MDP-007 | 2025-12-01T00:00:00Z | physical_leak_onset | leak | leak_surge | yes |
| DMA-MDP-007 | 2025-12-02T00:00:00Z | physical_leak_onset | leak | leak_surge | yes |
| DMA-MDP-007 | 2025-12-03T00:00:00Z | heat_demand_surge | leak_surge | leak | yes |
| DMA-UTT-011 | 2025-12-02T00:00:00Z | ok | normal | normal | yes |

**10/10 tagged real rows classified correctly by the rules.** (`heat_demand_surge` on MDP-007 2025-12-03 is correct as `leak_surge`: the leak is still running.)

## 3. Scenario and ranking checks

| Check | Observed | Pass |
|---|---|---|
| B: DHN-003 dedup raw -> copy clusters -> incidents | 10 -> 6 -> 3 | PASS |
| B: verification-first | field_verify | PASS |
| B: no over-certainty | confidence 0.4 (low) | PASS |
| B: review_required | True | PASS |
| C: DMA-GUL-014 confidence drops | 0.69 -> 0.349 | PASS |
| C: DMA-GUL-014 original metrics timestamp kept | 2025-12-01T00:00:00Z | PASS |
| C: DMA-MDP-007 confidence drops | 0.69 -> 0.3 | PASS |
| C: DMA-MDP-007 original metrics timestamp kept | 2025-12-01T00:00:00Z | PASS |
| C: DHN-003 (live feed) unaffected | 0.69 -> 0.69 | PASS |
| Baseline: top-2 = the two physical-loss DMAs | DMA-GUL-014, DMA-MDP-007 | PASS |
| Baseline: JTR-002 (hospital, no meter signal) not in top-2 | rank 4 | PASS |

## 4. Robustness

### 4a. Noise sensitivity (rules, seed 7 hard set)

| Noise scale | Leak recall | Leak precision | False leak calls on billing + surge days |
|---|---|---|---|
| x0.5 | 0.979 | 1.000 | 0 |
| x1 | 0.976 | 0.985 | 0 |
| x2 | 0.906 | 0.768 | 5 |

Halving the noise changes little. Doubling it costs both recall (small leaks sink into the noise band) and precision (more noisy days cross the gate); false calls on billing and surge days stay few because those patterns are recognised first. Field data noisier than 2x the hard set would need the thresholds re-tuned.

### 4b. Fusion weight sweep (each suspicion weight x0.5 and x1.5)

| Weight changed | Top-2 = GUL-014, MDP-007 | B verification-first, conf <= 0.45 | C rank kept, conf drop > 0.2 |
|---|---|---|---|
| temporal x0.5 | PASS | PASS | PASS |
| temporal x1.5 | PASS | PASS | PASS |
| hydraulic x0.5 | PASS | PASS | PASS |
| hydraulic x1.5 | PASS | PASS | PASS |
| reports x0.5 | PASS | PASS | PASS |
| reports x1.5 | PASS | PASS | PASS |

### 4c. Role ablation (one role DOWN at a time)

| Role down | GUL-014 rank / conf | MDP-007 rank / conf | DHN-003 after B: step / conf | Fallback |
|---|---|---|---|---|
| none | 1 / 0.69 | 2 / 0.69 | field_verify / 0.4 | False |
| temporal | 1 / 0.529 | 2 / 0.524 | monitor / 0.516 | False |
| hydraulic | 1 / 0.6 | 2 / 0.597 | field_verify / 0.4 | False |
| reports | 2 / 0.6 | 1 / 0.6 | meter_audit_review / 0.6 | False |
| impact | 1 / 0.6 | 2 / 0.6 | field_verify / 0.4 | False |

No single role failure pushes the two physical-loss DMAs out of the top 2, and every item is then capped at confidence 0.60 with review required. Known gap: with the temporal role down, rule F1 cannot see that SCADA is flat, so the scenario B report cluster falls back to monitor (still review required).

### 4d. Confidence monotonicity (GUL-014, same data, only the pressure feed status changes)

live 0.69 > stale 0.45 > offline 0.3: PASS (hard caps 0.45 stale / 0.30 offline)
