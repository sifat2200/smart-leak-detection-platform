# Final test protocol

Written 2026-12-24 23:46 UTC, before any data from seeds 200-229 was generated.

**Question.** Does logistic regression detect leaks better than the hand-written rules?

| Item | Fixed choice |
|---|---|
| Test data | `synth_eval_dataset`, seeds 200-229, hard variant, 60 DMAs x 60 days each |
| Candidates | Rules as in `app/roles/temporal.py`; logistic regression (`StandardScaler`, `class_weight="balanced"`, `max_iter=5000`) on the 10 same-day features |
| Training data | Seed 42, 160 DMAs (logistic regression only) |
| Primary metric | Leak F1 (leak or leak + surge against everything else), one value per seed |
| Test | Two-sided Wilcoxon signed-rank on the 30 paired differences, alpha 0.05 |
| Secondary, descriptive only | Leak recall and precision, macro-F1, accuracy, billing-day leaks caught, calls on leak-free billing days |
| Run | `python -m scripts.final_test`, once |

**Code fingerprints** (SHA-256, first 16 characters, line endings normalised):

- `app/roles/temporal.py` 8909348fc28e6eeb
- `app/ingest/generator.py` 00903114c6e2a71c
- `scripts/final_test.py` 6ac680a0a685b06c

**Changed after the run.** `app/ingest/generator.py` later gained the opt-in `leak_any_day` switch, so its fingerprint
no longer matches. Its default output was checked to be identical before and after (seeds 42, 7, 100, 129, 200).

**Known before the run.** On validation seeds 100-129 logistic regression led on leak F1 (0.980 against 0.965). The script was dry-run on seeds 100-101.

**What the result does not show.** Training and test data come from the same generator, so this says nothing about real utilities. The app's primary model is not changed by this test.
