# Final test results

Run 2026-12-24 23:49 UTC, seeds 200-229. Python 3.11.9, numpy 2.4.6, pandas 2.2.3, scikit-learn 1.6.1.

Code: `app/roles/temporal.py` 8909348fc28e6eeb, `app/ingest/generator.py` 00903114c6e2a71c.

## Primary result

**Logistic regression is better than the rules on leak F1.**

Leak F1, logistic regression minus rules: +0.0134 (mean over 30 seeds), higher in 29 and lower in 1, two-sided Wilcoxon p = 5.6e-09.

## All metrics (mean +/- std over seeds)

| Method | Leak F1 | Leak recall | Leak precision | Macro-F1 | Accuracy | Leaks caught on billing days | Leak calls on leak-free billing days |
|---|---|---|---|---|---|---|---|
| Rules | 0.971 +/- 0.009 | 0.950 +/- 0.019 | 0.994 +/- 0.007 | 0.736 +/- 0.036 | 0.971 +/- 0.004 | 430 / 466 | 5 / 1363 |
| Logistic regression | 0.985 +/- 0.005 | 0.985 +/- 0.008 | 0.984 +/- 0.009 | 0.732 +/- 0.027 | 0.942 +/- 0.005 | 434 / 466 | 0 / 1363 |

Secondary metrics are descriptive: no significance is claimed for them.
