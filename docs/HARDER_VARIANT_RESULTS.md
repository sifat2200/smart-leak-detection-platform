# Harder variant: leaks can start on any day

Generated 2026-12-25 00:00 UTC by `python -m scripts.harder_variant`.

Test: validation seeds 100-129, hard noise, 60 DMAs x 60 days, mean +/- std over seeds. These are **not** final-test seeds. Only the leak start day differs between the two datasets; billing batches and surges still begin on day 30 or later.

Share of scored days with a running leak: original 14.5%, harder 24.1%. F1 and precision depend on this share, so compare methods within a dataset, and compare recall across datasets.

| Data | Method | Leak F1 | Leak recall | Leak precision | Macro-F1 |
|---|---|---|---|---|---|
| Original | Rules | 0.965 +/- 0.014 | 0.939 +/- 0.026 | 0.993 +/- 0.005 | 0.734 +/- 0.032 |
| Original | Logistic regression, trained on original data | 0.980 +/- 0.008 | 0.977 +/- 0.014 | 0.983 +/- 0.007 | 0.737 +/- 0.027 |
| Harder | Rules | 0.894 +/- 0.057 | 0.816 +/- 0.091 | 0.995 +/- 0.004 | 0.714 +/- 0.036 |
| Harder | Logistic regression, trained on original data | 0.910 +/- 0.052 | 0.847 +/- 0.087 | 0.989 +/- 0.005 | 0.696 +/- 0.025 |
| Harder | Logistic regression, trained on harder data | 0.908 +/- 0.052 | 0.850 +/- 0.086 | 0.978 +/- 0.009 | 0.692 +/- 0.026 |

Leak F1 against the rules on the harder variant (paired Wilcoxon, Bonferroni for 2 tests):

| Method | Difference | Seeds above rules | Adjusted p |
|---|---|---|---|
| Logistic regression, trained on original data | +0.016 | 30 / 30 | 3.7e-09 |
| Logistic regression, trained on harder data | +0.014 | 26 / 30 | 5.1e-07 |

## Where the leaks are missed (harder variant)

Grouped by the clean history available before the leak started. 'Never flagged' counts leaks with no day called a leak.

| Clean history | Method | Leaks | Leak days flagged | Never flagged |
|---|---|---|---|---|
| under 7 days (no usable clean baseline) | Rules | 142 | 29.4% | 91 |
| under 7 days (no usable clean baseline) | Logistic regression, trained on original data | 142 | 31.9% | 45 |
| under 7 days (no usable clean baseline) | Logistic regression, trained on harder data | 142 | 33.4% | 28 |
| 7 to 27 days | Rules | 373 | 95.5% | 0 |
| 7 to 27 days | Logistic regression, trained on original data | 373 | 98.5% | 0 |
| 7 to 27 days | Logistic regression, trained on harder data | 373 | 98.7% | 0 |
| 28 days or more | Rules | 529 | 95.0% | 1 |
| 28 days or more | Logistic regression, trained on original data | 529 | 98.4% | 0 |
| 28 days or more | Logistic regression, trained on harder data | 529 | 98.1% | 0 |
