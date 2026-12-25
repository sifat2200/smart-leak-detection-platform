"""Can a check that needs no history catch leaks that are already running when monitoring starts?

Check: night share = night flow / average hourly inflow, flagged above a threshold. Thresholds are
percentiles of healthy days in the training data. Measured on the harder variant, validation seeds 100-129.
Writes docs/COLD_START_RESULTS.md. Nothing here is wired into the app.   Run:  python -m scripts.cold_start_check
"""
from __future__ import annotations

from datetime import datetime, timezone

from scripts.harder_variant import fit_logreg, frame  # also sets an in-memory DB and silences logging
from scripts.validate_models import LEAK, VALIDATION_SEEDS

import numpy as np
import pandas as pd

from app.config import ROOT, SAMPLES
from app.roles import temporal

OUT = ROOT / "docs" / "COLD_START_RESULTS.md"
PERCENTILES = (90, 95, 99)
COLD_DAYS = 7          # a leak starting before this day has no usable clean baseline


def night_share(d: pd.DataFrame) -> np.ndarray:
    return (d["night_flow_kl_h"] / (d["inflow_kl"] / 24.0)).to_numpy()


def measure(all_days: pd.DataFrame, called: np.ndarray) -> dict:
    d = all_days.assign(called=called)
    cold = d[d["leak_active"] & (d["onset_day"] < COLD_DAYS)].groupby(["seed", "dma_id"])["called"]
    leak_free_dmas = d.groupby(["seed", "dma_id"]).filter(lambda g: not g["leak_active"].any())
    per_dma = leak_free_dmas.groupby(["seed", "dma_id"])["called"].mean()
    return {
        "cold_total": cold.ngroups, "cold_missed": int((~cold.any()).sum()),
        "cold_days": d.loc[d["leak_active"] & (d["onset_day"] < COLD_DAYS), "called"].mean(),
        "recall": d.loc[d["leak_active"], "called"].mean(),
        "precision": d.loc[d["called"], "leak_active"].mean(),
        "false_days": d.loc[~d["leak_active"], "called"].mean(),
        "healthy_total": len(per_dma), "healthy_ever": int((per_dma > 0).sum()),
        "healthy_most_days": int((per_dma > 0.5).sum()),
    }


def main() -> None:
    train = frame(42, False, temporal.TREE_TRAIN_DMAS, False)
    healthy = night_share(train[train["label"] == "normal"])
    thresholds = {p: float(np.percentile(healthy, p)) for p in PERCENTILES}
    logreg, adapted = fit_logreg(False), fit_logreg(True)

    frames = []
    for seed in VALIDATION_SEEDS:
        d = frame(seed, True, 60, True)
        d["seed"] = seed
        d["rules"] = [temporal.rule_label(r)["leak"] for r in d.to_dict("records")]
        d["logreg"] = np.isin(logreg.predict(d[temporal.FEATURES].to_numpy(dtype=float)), LEAK)
        d["adapted"] = np.isin(adapted.predict(d[temporal.FEATURES].to_numpy(dtype=float)), LEAK)
        frames.append(d)
    days = pd.concat(frames, ignore_index=True)
    share = night_share(days)

    rows = [("Rules", days["rules"].to_numpy()), ("Logistic regression", days["logreg"].to_numpy()),
            ("Logistic regression, retrained on harder data", days["adapted"].to_numpy())]
    for p, thr in thresholds.items():
        flag = share > thr
        rows.append((f"Night share > {thr:.3f} alone (p{p})", flag))
        rows.append((f"Rules or night share > {thr:.3f}", days["rules"].to_numpy() | flag))
        rows.append((f"Logistic regression or night share > {thr:.3f}", days["logreg"].to_numpy() | flag))

    lines = ["# Cold-start check: night flow as a share of inflow", "",
             f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} by `python -m scripts.cold_start_check`.", "",
             f"Test: harder variant, validation seeds {VALIDATION_SEEDS.start}-{VALIDATION_SEEDS.stop - 1}, "
             f"{len(days)} scored DMA-days (pooled). 'Cold-start leaks' began before day {COLD_DAYS}. Thresholds are "
             "percentiles of healthy training days (seed 42). Not wired into the app.", "",
             "| Method | Cold-start leaks never flagged | Cold-start leak days flagged | All leak days flagged "
             "| Leak precision | Leak-free days flagged | Leak-free DMAs ever flagged | Flagged on most days |",
             "|---" * 8 + "|"]
    for name, called in rows:
        m = measure(days, called)
        lines.append(f"| {name} | {m['cold_missed']} / {m['cold_total']} | {m['cold_days']:.1%} | {m['recall']:.1%} "
                     f"| {m['precision']:.1%} | {m['false_days']:.2%} | {m['healthy_ever']} / {m['healthy_total']} | "
                     f"{m['healthy_most_days']} |")

    # where the provided DMAs sit (earliest real row of each, before any scenario)
    sample = pd.read_csv(SAMPLES / "dma_metrics.csv").sort_values("ts")
    sample["share"] = night_share(sample)
    lines += ["", "## Night share of the 8 Data_Pack DMAs", "", "| DMA | First real day | Latest real day |",
              "|---|---|---|"]
    for dma, g in sample.groupby("dma_id"):
        lines.append(f"| {dma} | {g['share'].iloc[0]:.3f} | {g['share'].iloc[-1]:.3f} |")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
