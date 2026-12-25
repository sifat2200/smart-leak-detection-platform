# Validation approach

Run `python -m scripts.validate_models`. It writes `docs/VALIDATION_RESULTS.md`, and `pytest -q` runs 115 automated tests.

## 1. Temporal classifier: synthetic held-out test

- **Training data:** `synth_eval_dataset(seed=42)`: 160 DMAs × 60 days with injected, labelled events.
- **Labels:** a day with both a leak and a billing batch is a leak day; `billing` means a batch with no leak.
- **Test data:** a **different seed (7)** in **"hard" mode**: more noise (1.8% / 12% / 3%), wider leak sizes
  (8–80%), 20% of billing batches unflagged, 40% of leaks repaired. This limits the risk of only
  re-detecting what we generated.
- **Split:** first 7 days per DMA are excluded (no baseline). Features use only past days, so there is no look-ahead.
- **Metrics:**
  - macro-F1 over {normal, leak, billing, surge, leak_surge};
  - leak recall and precision;
  - **false leak calls on billing and surge days** (the costly error);
  - detection delay from leak onset.
- **Baseline to beat:** naive "night flow > +15% → leak".

**Baselines over 30 seeds** (section 1b of the results): majority class, night-flow threshold, logistic regression and
random forest against the rules and the tree on seeds 100–129 (hard mode), as mean ± std with paired Wilcoxon tests.
These are validation seeds.

**Final test** (`docs/FINAL_TEST_PROTOCOL.md`, `docs/FINAL_TEST_RESULTS.md`): run once on seeds 200–229. Logistic
regression beat the rules on leak F1, 0.985 against 0.971 (higher in 29 of 30 seeds, p = 5.6e-09). Those seeds are
now used: any later change needs new ones (300 and above).

**Harder variant** (`python -m scripts.harder_variant`, `docs/HARDER_VARIANT_RESULTS.md`): leaks may start on any day.
On validation seeds, leak recall falls from 0.939 to 0.816 for the rules and from 0.977 to 0.847 for logistic
regression. The loss is almost all in leaks with under 7 days of clean history; the rules never flag 91 of those 142.

**Cold-start check, not adopted** (`python -m scripts.cold_start_check`, `docs/COLD_START_RESULTS.md`): flagging a high
night flow relative to inflow, at the strictest threshold tried, cuts never-flagged cold-start leaks from 91 to 54 but
raises leak calls on leak-free days from 0.13% to 1.87%. Healthy DMAs differ too much in night share for one threshold.

## 2. Real tagged rows

All Data_Pack rows with a `ground_truth_tag`, including scenarios A and D and the holdout injection
(BRD-005 leak; UTT-011 negative control), are scored in the live pipeline and compared with the tag.

## 3. Scenario acceptance checks

Assertions on the fused queue:

- **B:** 10 raw → 6 copy clusters → 3 incidents, `field_verify`, confidence < 0.45, review required.
- **C:** confidence drops by more than 0.2 for GUL-014 and MDP-007, original timestamps kept, the live DMA is unchanged.
- **Baseline:** the two physical-loss DMAs are the top 2; JTR-002 (hospital, but no meter signal) is not.

The pytest suite also covers A, D and E, holdout, crew limits, faults, contract schemas and guardrails.

## 4. Robustness (added after the blueprint review)

- **Noise sensitivity:** the hard test set with all noise ×0.5, ×1 and ×2.
- **Weight sweep:** each suspicion weight ×0.5 and ×1.5; the top-2, the B outcome and the C outcome must not flip.
- **Role ablation:** one role DOWN at a time; ranks, confidence and the B outcome are recorded.
- **Confidence monotonicity:** the same data with the feed live, stale and offline must give strictly falling confidence.
- `tests/test_blueprint.py`: B ≤ 3 incidents, F6 review on the holdout, freeze-not-shrink, monotonicity,
  ledger additivity in every scenario, a 50-day leak not absorbed into the baseline, release after repair,
  overlay rejection, `/api/queue?limit`, `/ready`, F7 (never "high" on a generated baseline), and `alert_bn`
  (every cited field exists; the numbers in the Bangla text equal the item's own signals; fallback and DB-snapshot wording).

## Results (summary; full tables in VALIDATION_RESULTS.md)

- Rules: leak precision **0.99**, recall **0.98** (was 0.85 before the baseline freeze), all 30/30 leaks detected
  (median delay 0 days, 90th percentile 1 day). False leak calls: 0 of 50 leak-free billing days, 0 of 36 surge days;
  13 of 13 leaks on billing days caught.
  Macro-F1 0.71 vs 0.38 for the naive baseline. Tree (second opinion): macro-F1 0.73, leak recall 0.99.
- These figures use seed 7, which was also consulted during development, so read them as optimistic.
- Over 30 validation seeds, leak F1 is 0.980 for logistic regression, 0.965 for the rules, 0.963 for the tree and
  0.934 for the random forest. Macro-F1 is highest for the random forest (0.829; rules 0.734).
- Robustness: all 6 weight-sweep runs keep the top-2, B and C outcomes; live > stale > offline confidence (0.69 > 0.45 > 0.30; 0.69 is the F7 cap for a mostly generated baseline).
  At ×2 noise, leak recall 0.91 and precision 0.76: honest degradation, documented.
- **10/10** tagged real rows classified correctly; **11/11** scenario checks pass.
- Weakness: surge vs normal on noisy days (surge F1 about 0.4). This affects narrative only: the surge score is low and never triggers a dispatch.

## Monitoring in production

- `nrw_fusion_decisions_total{next_step, review_required}`: watch the share needing review.
- `nrw_role_runs_total{status="error"}`.
- `nrw_pressure_feed_delay_minutes`.
- `nrw_ingest_rows_total{result="rejected"}`.
