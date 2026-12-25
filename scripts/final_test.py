"""One-time final test: logistic regression against the rules. Plan: docs/FINAL_TEST_PROTOCOL.md.

Run:      python -m scripts.final_test            (seeds 200-229, writes docs/FINAL_TEST_RESULTS.md once)
Dry run:  python -m scripts.final_test 100 102    (validation seeds, prints only)
"""
from __future__ import annotations

import hashlib
import platform
import sys
from datetime import datetime, timezone

from scripts.validate_models import _seed_scores  # sets an in-memory DB and silences logging on import

import numpy as np
import pandas as pd
import sklearn
from scipy.stats import wilcoxon
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import ROOT
from app.roles import temporal

FINAL_SEEDS = (200, 230)
ALPHA = 0.05
RESULTS = ROOT / "docs" / "FINAL_TEST_RESULTS.md"
FROZEN = ["app/roles/temporal.py", "app/ingest/generator.py"]
METRICS = ["leak_f1", "leak_recall", "leak_precision", "macro_f1", "accuracy"]


def sha(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def main(start: int, stop: int) -> None:
    final = (start, stop) == FINAL_SEEDS
    if final and RESULTS.exists():
        sys.exit(f"{RESULTS} already exists: the final test is run once.")
    if not final and stop > FINAL_SEEDS[0]:
        sys.exit("A dry run must not touch seeds 200 and above.")

    train = temporal.build_training_frame(seed=42, n_dmas=temporal.TREE_TRAIN_DMAS)
    logreg = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000))
    logreg.fit(train[temporal.FEATURES].to_numpy(dtype=float), train["label"].to_numpy())

    rows = []
    for seed in range(start, stop):
        d = temporal.build_training_frame(seed=seed, hard=True, n_dmas=60)
        preds = {
            "Rules": np.array([temporal.label_from_rules(temporal.rule_label(r)) for r in d.to_dict("records")]),
            "Logistic regression": logreg.predict(d[temporal.FEATURES].to_numpy(dtype=float)),
        }
        rows += [{"seed": seed, "method": name, **_seed_scores(d, p)} for name, p in preds.items()]
    res = pd.DataFrame(rows)

    wide = res.pivot(index="seed", columns="method", values="leak_f1")
    diff = wide["Logistic regression"] - wide["Rules"]
    n = len(diff)
    p = float(wilcoxon(diff).pvalue) if (diff != 0).any() else 1.0
    if p < ALPHA and diff.mean() > 0:
        verdict = "Logistic regression is better than the rules on leak F1."
    elif p < ALPHA and diff.mean() < 0:
        verdict = "The rules are better than logistic regression on leak F1."
    else:
        verdict = "No significant difference on leak F1."

    lines = ["# Final test results", "",
             f"Run {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}, seeds {start}-{stop - 1}. "
             f"Python {platform.python_version()}, numpy {np.__version__}, pandas {pd.__version__}, "
             f"scikit-learn {sklearn.__version__}.", "",
             "Code: " + ", ".join(f"`{f}` {sha(f)}" for f in FROZEN) + ".", "",
             "## Primary result", "", f"**{verdict}**", "",
             f"Leak F1, logistic regression minus rules: {diff.mean():+.4f} (mean over {n} seeds), higher in "
             f"{int((diff > 0).sum())} and lower in {int((diff < 0).sum())}, two-sided Wilcoxon p = {p:.2g}.", "",
             "## All metrics (mean +/- std over seeds)", "",
             "| Method | Leak F1 | Leak recall | Leak precision | Macro-F1 | Accuracy | Leaks caught on billing days "
             "| Leak calls on leak-free billing days |",
             "|---" * 8 + "|"]
    for name in ("Rules", "Logistic regression"):
        g = res[res["method"] == name]
        lines.append(f"| {name} | " + " | ".join(f"{g[m].mean():.3f} +/- {g[m].std():.3f}" for m in METRICS)
                     + f" | {g['hidden_caught'].sum()} / {g['hidden'].sum()} | {g['clean_called'].sum()} / "
                       f"{g['clean'].sum()} |")
    lines += ["", "Secondary metrics are descriptive: no significance is claimed for them.", ""]

    text = "\n".join(lines)
    print(text)
    if final:
        RESULTS.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:]]
    main(*(args or FINAL_SEEDS))
