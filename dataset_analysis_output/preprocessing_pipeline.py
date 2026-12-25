"""EDA and model-ready export for the temporal (leak) classifier.

Run from the repo root:  python dataset_analysis_output/preprocessing_pipeline.py
Reads Data_Pack/, data/generated/ and the in-code generator. Writes only inside this folder.
Seeds: 42 = training set, 100 = one "hard" set for the shift check. Seeds 200+ are never generated here.
"""
import json
import logging
import sys
from pathlib import Path

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
sys.path.insert(0, str(ROOT))
logging.disable(logging.WARNING)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap

from app.ingest.generator import synth_eval_dataset
from app.roles import temporal as T

PLOTS = OUT / "plots"
PLOTS.mkdir(exist_ok=True)

GROUPS = ["normal", "leak", "billing", "surge"]  # leak_surge is shown as leak
COLORS = {"normal": "#9c9c9c", "leak": "#257de0", "billing": "#f47230", "surge": "#00b894"}
NAMES = {"nf_ratio": "night-flow uplift (ratio)", "nf_z": "night-flow z", "loss_z": "apparent-loss z",
         "cons_z": "consumption z", "inflow_z": "inflow z", "d_cons_pct": "consumption, day change",
         "d_inflow_pct": "inflow, day change", "d_nf_pct": "night flow, day change", "cusum": "night-flow CUSUM"}
CONTINUOUS = list(NAMES)
KEY = ["nf_ratio", "nf_z", "loss_z", "cons_z"]
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "axes.axisbelow": True, "font.size": 9,
                     "axes.titlesize": 10, "text.color": "#191919", "axes.labelcolor": "#191919"})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(PLOTS / name, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- data
sample = pd.read_csv(ROOT / "Data_Pack/samples/dma_metrics.csv").assign(source="sample")
history = pd.read_csv(ROOT / "data/generated/dma_metrics_history.csv").assign(source="generated")
metrics = pd.concat([history, sample], ignore_index=True)
metrics["loss_kl"] = metrics.inflow_kl - metrics.metered_consumption_kl
metrics["night_share"] = metrics.night_flow_kl_h / (metrics.inflow_kl / 24)

raw = synth_eval_dataset(seed=42)
raw["day"] = raw.groupby("dma_id").cumcount()
train = T.build_training_frame(seed=42)
train["day_index"] = train.groupby("dma_id").cumcount() + 7
train["group"] = train.label.replace("leak_surge", "leak")
hard = T.build_training_frame(seed=100, hard=True, n_dmas=60)

train[["dma_id", "ts", *T.ALL_FEATURES, "label"]].to_csv(OUT / "model_features_seed42.csv", index=False)

# ---------------------------------------------------------------- checks
event = raw[raw.label != "normal"]
billing = raw[raw.label == "billing"]
leak = train[train.group == "leak"]
corr = train[CONTINUOUS].corr()
stats = {
    "metrics_rows": len(metrics),
    "metrics_by_source": metrics.source.value_counts().to_dict(),
    "metrics_missing": int(metrics[["dma_id", "ts", "metered_consumption_kl", "night_flow_kl_h", "inflow_kl"]].isna().sum().sum()),
    "metrics_dup_dma_ts": int(metrics.duplicated(["dma_id", "ts"]).sum()),
    "metrics_night_above_inflow24": int((metrics.night_share >= 1).sum()),
    "metrics_negative_loss": int((metrics.loss_kl < 0).sum()),
    "rows_per_dma": metrics.groupby("dma_id").size().to_dict(),
    "synth_raw_rows": len(raw),
    "synth_scored_rows": len(train),
    "synth_dropped_no_baseline": len(raw) - len(train),
    "synth_missing_features": int(train[T.ALL_FEATURES].isna().sum().sum()),
    "synth_dup_rows": int(train.duplicated(["dma_id", "ts"]).sum()),
    "class_counts": train.label.value_counts().to_dict(),
    "first_event_day": int(event.day.min()),
    "scored_rows_before_day30": int((train.day_index < 30).sum()),
    "nonnormal_before_day30": int(((train.day_index < 30) & (train.label != "normal")).sum()),
    "billing_unflagged": int((billing["flags"] != "billing_batch").sum()),
    "billing_total": len(billing),
    "leak_days": len(leak),
    "leak_days_below_8pct": int((leak.nf_ratio < 0.08).sum()),
    "night_flow_at_cap": int((raw.night_flow_kl_h >= raw.inflow_kl / 24 * 0.97 - 0.006).sum()),
    "high_corr_pairs": [[a, b, round(float(corr.loc[a, b]), 3)] for i, a in enumerate(CONTINUOUS)
                        for b in CONTINUOUS[i + 1:] if abs(corr.loc[a, b]) >= 0.9],
    "ranges": train[CONTINUOUS].agg(["min", "median", "max"]).round(3).to_dict(),
    "shift_std_normal_days": {c: [round(float(train[train.label == "normal"][c].std()), 3),
                                  round(float(hard[hard.label == "normal"][c].std()), 3)] for c in KEY},
}
(OUT / "profile.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
train[CONTINUOUS].describe().T.round(3).to_csv(OUT / "numeric_summary.csv")

# IQR outliers: detect only, nothing is removed
rows = []
for name, frame, cols in (("synthetic_train", train, CONTINUOUS),
                          ("dma_metrics", metrics, ["metered_consumption_kl", "night_flow_kl_h", "inflow_kl", "loss_kl"])):
    for c in cols:
        q1, q3 = frame[c].quantile([0.25, 0.75])
        iqr = q3 - q1
        flag = (frame[c] < q1 - 1.5 * iqr) | (frame[c] > q3 + 1.5 * iqr)
        extreme = (frame[c] < q1 - 3 * iqr) | (frame[c] > q3 + 3 * iqr)
        rows.append({"dataset": name, "feature": c, "q1": q1, "q3": q3, "lower": q1 - 1.5 * iqr,
                     "upper": q3 + 1.5 * iqr, "n_outliers": int(flag.sum()), "pct": 100 * flag.mean(),
                     "n_extreme_3iqr": int(extreme.sum()),
                     "pct_of_outliers_that_are_events":
                         100 * (frame[flag].label != "normal").mean() if "label" in frame and flag.any() else np.nan})
pd.DataFrame(rows).round(3).to_csv(OUT / "outlier_report.csv", index=False)

# ---------------------------------------------------------------- plots
note = "Synthetic training set, seed 42. 'leak' includes leak + surge days."


def legend(fig):
    h = [plt.Line2D([], [], marker="o", ls="", color=COLORS[g], label=f"{g} (n={(train.group == g).sum()})")
         for g in GROUPS]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.04))


# histograms and KDE: top row without hue, bottom row with hue
for kind in ("hist", "kde"):
    fig, ax = plt.subplots(2, 4, figsize=(13, 5.6))
    for j, c in enumerate(KEY):
        bins = np.histogram_bin_edges(train[c], bins=50)
        if kind == "hist":
            ax[0, j].hist(train[c], bins=bins, color="#257de0")
            for g in GROUPS:
                ax[1, j].hist(train[train.group == g][c], bins=bins, histtype="step", lw=1.6, color=COLORS[g])
            ax[0, j].set_yscale("log"); ax[1, j].set_yscale("log")
        else:
            sns.kdeplot(x=train[c], ax=ax[0, j], color="#257de0", lw=2, cut=0)
            for g in GROUPS:
                sns.kdeplot(x=train[train.group == g][c], ax=ax[1, j], color=COLORS[g], lw=1.8, cut=0)
        ax[0, j].set_title(NAMES[c] + ": all rows")
        ax[1, j].set_title(NAMES[c] + ": by class")
        for a in ax[:, j]:
            a.set_xlabel("")
        if j:
            ax[0, j].set_ylabel(""); ax[1, j].set_ylabel("")
    fig.suptitle(note + (" Counts on a log scale." if kind == "hist" else " Each class curve has area 1."))
    legend(fig)
    save(fig, f"{kind}.png")

fig, ax = plt.subplots(1, 3, figsize=(13, 4))
ax[0].scatter(train.nf_ratio, train.loss_z, s=8, alpha=0.4, color="#257de0", lw=0)
ax[0].set_title("Without hue")
for a, (x, y) in zip(ax[1:], (("nf_ratio", "loss_z"), ("cons_z", "loss_z"))):
    for g in GROUPS:
        d = train[train.group == g]
        a.scatter(d[x], d[y], s=9, alpha=0.35 if g == "normal" else 0.75, color=COLORS[g], lw=0)
    a.set_title("By class")
    a.set_xlabel(NAMES[x]); a.set_ylabel(NAMES[y])
ax[0].set_xlabel(NAMES["nf_ratio"]); ax[0].set_ylabel(NAMES["loss_z"])
ax[1].axvline(0.08, color="#666666", ls="--", lw=1)
ax[1].text(0.09, train.loss_z.min(), "rules' 8% gate", color="#666666", va="bottom")
fig.suptitle(note)
legend(fig)
save(fig, "scatter.png")

fig, ax = plt.subplots(3, 3, figsize=(11, 8))
for a, c in zip(ax.flat, CONTINUOUS):
    a.boxplot(train[c], orientation="horizontal", widths=0.5, flierprops={"marker": ".", "ms": 3, "alpha": 0.4})
    a.set_title(NAMES[c]); a.set_yticks([])
fig.suptitle("All continuous features (flagged points are kept)")
save(fig, "boxplots.png")

rng = np.random.default_rng(42)
small = pd.concat([d.iloc[rng.choice(len(d), min(len(d), 20), replace=False)] for _, d in train.groupby("group")])
for kind, fn, data in (("violin", sns.violinplot, train), ("strip", sns.stripplot, train),
                       ("swarm", sns.swarmplot, small)):
    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    for a, c in zip(ax, ("nf_ratio", "loss_z", "cons_z")):
        extra = {"violin": {"cut": 0, "density_norm": "width", "inner": "quart", "linewidth": 0.8},
                 "strip": {"size": 2, "alpha": 0.4, "jitter": 0.3}, "swarm": {"size": 2}}[kind]
        fn(data=data, x="group", y=c, hue="group", order=GROUPS, palette=COLORS, legend=False, ax=a, **extra)
        a.set_title(NAMES[c]); a.set_xlabel(""); a.set_ylabel("")
        a.set_xticks(range(4), [f"{g}\nn={(data.group == g).sum()}" for g in GROUPS])
    fig.suptitle(note + (" At most 20 rows per class." if kind == "swarm" else ""))
    save(fig, f"{kind}.png")

fig, ax = plt.subplots(figsize=(7.5, 6.2))
cmap = LinearSegmentedColormap.from_list("div", ["#257de0", "#efefef", "#ec4647"])
sns.heatmap(corr, vmin=-1, vmax=1, cmap=cmap, annot=True, fmt=".2f", annot_kws={"size": 7},
            linewidths=2, linecolor="white", ax=ax, xticklabels=[NAMES[c] for c in corr],
            yticklabels=[NAMES[c] for c in corr])
ax.grid(False)
ax.set_title("Feature correlation (Pearson), synthetic training set")
save(fig, "correlation.png")

fig, ax = plt.subplots(2, 4, figsize=(13, 5), sharex=True)
metrics["date"] = pd.to_datetime(metrics.ts)
for a, (dma, d) in zip(ax.flat, metrics.sort_values("date").groupby("dma_id")):
    a.plot(d.date, d.night_flow_kl_h, color="#9c9c9c", lw=1.5)
    real = d[d.source == "sample"]
    a.plot(real.date, real.night_flow_kl_h, "o", color="#257de0", ms=5)
    a.set_title(dma)
    a.xaxis.set_major_locator(matplotlib.dates.DayLocator(bymonthday=[10, 24]))
    a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
for a in ax[:, 0]:
    a.set_ylabel("night flow (kL/h)")
fig.suptitle("Night flow per DMA: grey = generated history, blue dots = Data_Pack rows (y scales differ)")
save(fig, "dma_night_flow.png")

print(json.dumps(stats, indent=1))
print(pd.read_csv(OUT / "outlier_report.csv").to_string(index=False))
