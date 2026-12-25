"""Harder variant: leaks may start on any day, so a baseline can already contain the leak.

Compares the rules with logistic regression on validation seeds 100-129, on the original data and on the
harder variant. Writes docs/HARDER_VARIANT_RESULTS.md.   Run:  python -m scripts.harder_variant
"""
from __future__ import annotations

from datetime import datetime, timezone

from scripts.validate_models import LABELS, LEAK, VALIDATION_SEEDS  # sets an in-memory DB, silences logging

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import ROOT
from app.ingest.generator import synth_eval_dataset
from app.roles import temporal
from app.timeutil import parse_ts

OUT = ROOT / "docs" / "HARDER_VARIANT_RESULTS.md"
T0 = parse_ts("2025-09-01T00:00:00Z")          # first day of every synthetic series
GROUPS = [("under 7 days (no usable clean baseline)", 0, 7), ("7 to 27 days", 7, 28), ("28 days or more", 28, 10_000)]
VARIANTS = {"Original (no leak before day 32)": False, "Harder (leak can start any day)": True}


def frame(seed: int, hard: bool, n_dmas: int, leak_any_day: bool) -> pd.DataFrame:
    raw = synth_eval_dataset(seed=seed, hard=hard, n_dmas=n_dmas, leak_any_day=leak_any_day)
    raw["source"] = "synthetic"
    feat = pd.concat([temporal.compute_features(g) for _, g in raw.groupby("dma_id")], ignore_index=True)
    feat = feat.dropna(subset=["nf_z"]).copy()
    onset = feat["leak_onset"].map(lambda s: (parse_ts(s) - T0).days if isinstance(s, str) else np.nan)
    feat["onset_day"] = onset
    return feat


def fit_logreg(leak_any_day: bool):
    train = frame(42, False, temporal.TREE_TRAIN_DMAS, leak_any_day)
    model = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000))
    return model.fit(train[temporal.FEATURES].to_numpy(dtype=float), train["label"].to_numpy())


def main() -> None:
    original, adapted = fit_logreg(False), fit_logreg(True)

    def features(d):
        return d[temporal.FEATURES].to_numpy(dtype=float)

    methods = {
        "Rules": lambda d: np.array([temporal.label_from_rules(temporal.rule_label(r)) for r in d.to_dict("records")]),
        "Logistic regression, trained on original data": lambda d: original.predict(features(d)),
        "Logistic regression, trained on harder data": lambda d: adapted.predict(features(d)),
    }
    scores, leaks, shares = [], [], {}
    for variant, any_day in VARIANTS.items():
        n_leak = n_rows = 0
        for seed in VALIDATION_SEEDS:
            d = frame(seed, True, 60, any_day)
            y = d["label"].to_numpy()
            truth = np.isin(y, LEAK)
            n_leak, n_rows = n_leak + int(truth.sum()), n_rows + len(d)
            for name, predict in methods.items():
                if not any_day and name.endswith("harder data"):
                    continue
                pred = predict(d)
                called = np.isin(pred, LEAK)
                scores.append({"variant": variant, "seed": seed, "method": name,
                               "leak_f1": f1_score(truth, called, zero_division=0),
                               "leak_recall": recall_score(truth, called, zero_division=0),
                               "leak_precision": precision_score(truth, called, zero_division=0),
                               "macro_f1": f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)})
                if any_day:
                    hit = d.assign(called=called)[truth]
                    for _, g in hit.groupby("dma_id"):
                        leaks.append({"method": name, "onset_day": g["onset_day"].iloc[0], "days": len(g),
                                      "days_called": int(g["called"].sum())})
        shares[variant] = n_leak / n_rows
    res, per_leak = pd.DataFrame(scores), pd.DataFrame(leaks)

    n = len(VALIDATION_SEEDS)
    lines = ["# Harder variant: leaks can start on any day", "",
             f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} by `python -m scripts.harder_variant`.", "",
             f"Test: validation seeds {VALIDATION_SEEDS.start}-{VALIDATION_SEEDS.stop - 1}, hard noise, 60 DMAs x 60 "
             "days, mean +/- std over seeds. These are **not** final-test seeds. Only the leak start day differs "
             "between the two datasets; billing batches and surges still begin on day 30 or later.", "",
             "Share of scored days with a running leak: " +
             ", ".join(f"{k.split(' (')[0].lower()} {v:.1%}" for k, v in shares.items()) +
             ". F1 and precision depend on this share, so compare methods within a dataset, and compare recall "
             "across datasets.", "",
             "| Data | Method | Leak F1 | Leak recall | Leak precision | Macro-F1 |", "|---" * 6 + "|"]
    for (variant, method), g in res.groupby(["variant", "method"], sort=False):
        lines.append(f"| {variant.split(' (')[0]} | {method} | " + " | ".join(
            f"{g[m].mean():.3f} +/- {g[m].std():.3f}" for m in ("leak_f1", "leak_recall", "leak_precision", "macro_f1"))
            + " |")

    harder = res[res["variant"] == list(VARIANTS)[1]].pivot(index="seed", columns="method", values="leak_f1")
    others = [m for m in methods if m != "Rules"]
    lines += ["", f"Leak F1 against the rules on the harder variant (paired Wilcoxon, Bonferroni for {len(others)} "
              "tests):", "", "| Method | Difference | Seeds above rules | Adjusted p |", "|---|---|---|---|"]
    for name in others:
        diff = harder[name] - harder["Rules"]
        p = min(1.0, float(wilcoxon(diff).pvalue) * len(others))
        lines.append(f"| {name} | {diff.mean():+.3f} | {int((diff > 0).sum())} / {n} | {p:.2g} |")

    lines += ["", "## Where the leaks are missed (harder variant)", "",
              "Grouped by the clean history available before the leak started. 'Never flagged' counts leaks with no "
              "day called a leak.", "",
              "| Clean history | Method | Leaks | Leak days flagged | Never flagged |", "|---|---|---|---|---|"]
    for label, lo, hi in GROUPS:
        for name in methods:
            g = per_leak[(per_leak["method"] == name) & (per_leak["onset_day"] >= lo) & (per_leak["onset_day"] < hi)]
            lines.append(f"| {label} | {name} | {len(g)} | {g['days_called'].sum() / max(g['days'].sum(), 1):.1%} | "
                         f"{int((g['days_called'] == 0).sum())} |")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
