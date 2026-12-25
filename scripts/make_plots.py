"""Draw the result plots in docs/plots from the recorded result files.

    pip install -r requirements-dev.txt
    python -m scripts.make_plots

Numbers are read from the Markdown tables that the evaluation scripts wrote, so this
script runs no experiment and does not touch the final-test seeds.
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "plots"

GRAY, BLUE, ORANGE = "#8c8a85", "#2a78d6", "#eb6834"
INK, MUTED, GRID = "#1c1c1b", "#5f5e59", "#e6e5e1"

plt.rcParams.update({
    "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.dpi": 160,
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": GRID,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def table(name: str, first_cell: str, after: str = "") -> list[dict[str, str]]:
    """The first Markdown table in docs/<name> whose header starts with `first_cell`."""
    text = (DOCS / name).read_text(encoding="utf-8")
    lines = text[text.index(after):].splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"| {first_cell} |"):
            header = [c.strip() for c in line.strip("|").split("|")]
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append(dict(zip(header, (c.strip() for c in row.strip("|").split("|")))))
            return rows
    raise ValueError(f"no table starting with {first_cell!r} in {name}")


def mean_std(cell: str) -> tuple[float, float]:
    mean, std = cell.split("+/-")
    return float(mean), float(std)


def first_number(cell: str) -> float:
    return float(re.search(r"[\d.]+", cell).group())


def save(fig, name: str, title: str, note: str) -> None:
    fig.suptitle(title, x=0.01, y=0.995, ha="left", va="top", fontsize=13, fontweight="bold")
    fig.text(0.01, 0.005, note, ha="left", va="bottom", fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.93), w_pad=3)
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", (OUT / name).relative_to(ROOT))


def final_test() -> None:
    rows = {r["Method"]: r for r in table("FINAL_TEST_RESULTS.md", "Method")}
    names, colors = ["Rules", "Logistic regression"], [GRAY, BLUE]
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2))
    f1 = [mean_std(rows[n]["Leak F1"]) for n in names]
    for x, ((m, s), c) in enumerate(zip(f1, colors)):
        axes[0].errorbar(x, m, yerr=s, fmt="o", ms=9, color=c, capsize=4, lw=2)
        axes[0].annotate(f"{m:.3f}", (x, m), xytext=(10, -3), textcoords="offset points")
    axes[0].set(title="Leak F1 (higher is better)", ylim=(0.95, 1.0), xlim=(-0.5, 1.6))
    axes[0].set_xticks(range(2), names)
    panels = (("Leak days missed", "Leak recall"), ("Leak calls that were wrong", "Leak precision"))
    for ax, (title, key) in zip(axes[1:], panels):
        values = [100 * (1 - mean_std(rows[n][key])[0]) for n in names]
        ax.bar(names, values, color=colors, width=0.55)
        for x, v in enumerate(values):
            ax.annotate(f"{v:.1f}%", (x, v), xytext=(0, 3), textcoords="offset points", ha="center")
        ax.set(title=title, ylim=(0, 6))
    for ax in axes:
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
    save(fig, "final_test.png", "Final test: 30 unseen datasets (seeds 200 to 229)",
         "Points show mean with one standard deviation. The F1 axis starts at 0.95. Synthetic data.")


def model_comparison() -> None:
    rows = table("VALIDATION_RESULTS.md", "Method", after="## 1b.")
    names = [r["Method"] for r in rows]
    colors = [GRAY if n.startswith("Rules") else BLUE for n in names]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, key, title in zip(axes, ("Leak F1", "Macro-F1"), ("Leak F1 (leak or not)", "Macro-F1 (all five day types)")):
        values = [mean_std(r[key]) for r in rows]
        ax.barh(names, [m for m, _ in values], xerr=[s for _, s in values], color=colors, height=0.6,
                error_kw={"ecolor": INK, "lw": 1, "capsize": 3})
        for y, (m, s) in enumerate(values):
            ax.annotate(f"{m:.3f}", (m + s, y), xytext=(5, -3), textcoords="offset points")
        ax.set(title=title, xlim=(0, 1.15), xticks=[0, 0.25, 0.5, 0.75, 1])
        ax.xaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
    axes[0].invert_yaxis()
    save(fig, "model_comparison.png", "Six methods on validation seeds 100 to 129",
         "Grey is the rule set used in the app. Learned models use fixed settings, no tuning. Synthetic data.")


def billing_fix() -> None:
    # "Before" was measured with the code as it was before the fix, so it cannot be re-run.
    methods = ["Rules", "Decision tree"]
    panels = (("Leaks caught on billing days (of 475)", [67, 21], [434, 441], 620),
              ("False alarms on leak-free billing days (of 1,275)", [0, 0], [4, 9], 620))
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, (title, before, after, top) in zip(axes, panels):
        for offset, values, color, label in ((-0.19, before, GRAY, "Before the fix"), (0.19, after, BLUE, "After the fix")):
            xs = [x + offset for x in range(2)]
            ax.bar(xs, values, width=0.36, color=color, label=label)
            for x, v in zip(xs, values):
                ax.annotate(str(v), (x, v), xytext=(0, 3), textcoords="offset points", ha="center")
        ax.set(title=title, ylim=(0, top))
        ax.set_xticks(range(2), methods)
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
    axes[0].legend(loc="upper center", ncols=2)
    save(fig, "billing_fix.png", "Billing days were hiding running leaks",
         "Validation seeds 100 to 129, which were also used to choose the fix. Both panels share one scale. Synthetic data.")


def harder_variant() -> None:
    rows = table("HARDER_VARIANT_RESULTS.md", "Clean history")
    groups = list(dict.fromkeys(r["Clean history"] for r in rows))
    labels = {groups[0]: "Under 7 days", groups[1]: "7 to 27 days", groups[2]: "28 days or more"}
    methods = [("Rules", "Rules", GRAY),
               ("Logistic regression, trained on original data", "Logistic regression", BLUE),
               ("Logistic regression, trained on harder data", "Logistic regression, retrained", ORANGE)]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    for i, (key, label, color) in enumerate(methods):
        found = [next(r for r in rows if r["Clean history"] == g and r["Method"] == key) for g in groups]
        values = [first_number(r["Leak days flagged"]) for r in found]
        xs = [x + (i - 1) * 0.27 for x in range(len(groups))]
        ax.bar(xs, values, width=0.25, color=color, label=label)
        for x, v in zip(xs, values):
            ax.annotate(f"{v:.0f}%", (x, v), xytext=(0, 3), textcoords="offset points", ha="center")
    ax.set_xticks(range(len(groups)), [f"{labels[g]} of clean history" for g in groups])
    ax.set(ylim=(0, 125), yticks=[0, 25, 50, 75, 100], ylabel="Leak days flagged (%)")
    ax.yaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", ncols=3)
    save(fig, "harder_variant.png", "Leaks that start before there is a clean baseline are mostly missed",
         "Harder variant: leaks may start on any day. Validation seeds 100 to 129. Synthetic data.")


def cold_start() -> None:
    rows = {r["Method"]: r for r in table("COLD_START_RESULTS.md", "Method")}
    points = [("Rules", "Rules", GRAY, (9, 2)),
              ("Logistic regression", "Logistic regression", BLUE, (9, 2)),
              ("Logistic regression, retrained on harder data", "Logistic regression, retrained", BLUE, (9, -10)),
              ("Rules or night share > 0.760", "Rules + night flow check (p99)", ORANGE, (-4, 10)),
              ("Rules or night share > 0.711", "Rules + night flow check (p90)", ORANGE, (-60, -16)),
              ("Logistic regression or night share > 0.760", "Logistic regression + check (p99)", ORANGE, (9, -4))]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for key, label, color, offset in points:
        x = first_number(rows[key]["Leak-free days flagged"])
        y = first_number(rows[key]["Cold-start leaks never flagged"])
        ax.scatter(x, y, s=80, color=color, zorder=3)
        ax.annotate(label, (x, y), xytext=offset, textcoords="offset points", fontsize=9)
    ax.set_xscale("log")
    ax.set_xticks([0.1, 0.3, 1, 3, 10], ["0.1%", "0.3%", "1%", "3%", "10%"])
    ax.set(xlim=(0.1, 20), ylim=(0, 105), xlabel="Leak-free days flagged (log scale)",
           ylabel="Cold-start leaks never flagged (of 142)")
    ax.grid(True, color=GRID)
    ax.set_axisbelow(True)
    save(fig, "cold_start_tradeoff.png", "Catching more cold-start leaks costs more false alarms",
         "Lower and further left is better. Harder variant, validation seeds 100 to 129. Synthetic data.")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for plot in (final_test, model_comparison, billing_fix, harder_variant, cold_start):
        plot()
