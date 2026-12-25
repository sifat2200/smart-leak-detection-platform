"""Follow-up checks on what the charts showed. Run from the repo root."""
import logging, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); logging.disable(logging.WARNING)
import numpy as np, pandas as pd
from sklearn.metrics import f1_score
from sklearn.tree import DecisionTreeClassifier
from app.roles import temporal as T

LABELS = ["normal", "leak", "billing", "surge", "leak_surge"]
LEAK = ["leak", "leak_surge"]
tr = T.build_training_frame(seed=42)
val = {s: T.build_training_frame(seed=s, hard=True, n_dmas=60) for s in range(100, 130)}

# 1. how far do few features go?
for cols in (["loss_z", "cons_z"], ["loss_z"], T.FEATURES):
    m = DecisionTreeClassifier(max_depth=5, min_samples_leaf=5, class_weight="balanced", random_state=0)
    m.fit(tr[cols].to_numpy(float), tr.label)
    mf, lf = [], []
    for d in val.values():
        p = m.predict(d[cols].to_numpy(float))
        mf.append(f1_score(d.label, p, labels=LABELS, average="macro", zero_division=0))
        lf.append(f1_score(d.label.isin(LEAK), np.isin(p, LEAK)))
    print(f"depth-5 tree on {len(cols):2d} feature(s) {cols if len(cols) < 3 else ''}: "
          f"macro_f1={np.mean(mf):.3f} leak_f1={np.mean(lf):.3f}")

# 2. is nf_z just nf_ratio / 0.03 (the scale floor always winning)?
for name, d in (("train", tr), ("hard validation", pd.concat(val.values()))):
    print(f"{name}: nf_z == nf_ratio/{T.NF_Z_FLOOR} on {np.isclose(d.nf_z, d.nf_ratio / T.NF_Z_FLOOR).mean():.1%} of rows")

# 3. billing days with a raised night flow
for name, d in (("train", tr), ("hard validation", pd.concat(val.values()))):
    b = d[d.label == "billing"]
    up = b[b.nf_ratio >= 0.08]
    called = sum(T.rule_label(r)["leak"] for r in up.to_dict("records"))
    print(f"{name}: billing days={len(b)}, with night flow >= +8%: {len(up)}, rules call leak on {called}")

# 4. exact truth: is a leak running on a billing-labelled day?
# The generator labels such a day "billing", so re-run a copy of it that also records the leak state.
import inspect
from app.ingest import generator as G

src = inspect.getsource(G.synth_eval_dataset)
assert '"label": label,' in src
ns = dict(vars(G))
exec("from __future__ import annotations\n" + src.replace('"label": label,', '"label": label, "leak_active": bool(leak),'), ns)

tree = DecisionTreeClassifier(max_depth=5, min_samples_leaf=5, class_weight="balanced", random_state=0)
tree.fit(tr[T.FEATURES].to_numpy(float), tr.label)
rows = []
for s, d in val.items():
    raw = ns["synth_eval_dataset"](seed=s, hard=True, n_dmas=60)
    d = d.merge(raw[["dma_id", "ts", "leak_active", "label"]], on=["dma_id", "ts"], suffixes=("", "_raw"), validate="1:1")
    assert (d.label == d.label_raw).all()
    d["rules_leak"] = [T.rule_label(r)["leak"] for r in d.to_dict("records")]
    d["tree_leak"] = np.isin(tree.predict(d[T.FEATURES].to_numpy(float)), LEAK)
    rows.append(d[["label", "leak_active", "rules_leak", "tree_leak", "nf_ratio", "nf_z"]])
a = pd.concat(rows)
b = a[a.label == "billing"]
print(f"billing-labelled days={len(b)}, leak actually running on {int(b.leak_active.sum())} ({b.leak_active.mean():.1%})")
for k in ("rules_leak", "tree_leak"):
    on, off = b[b.leak_active], b[~b.leak_active]
    print(f"{k}: called on {int(on[k].sum())}/{len(on)} leak-running billing days, {int(off[k].sum())}/{len(off)} leak-free billing days")
    truth = a.label.isin(LEAK) | ((a.label == "billing") & a.leak_active)
    print(f"  recall counting hidden leaks={(a[k] & truth).sum() / truth.sum():.3f}  precision={(a[k] & truth).sum() / a[k].sum():.3f}")

# 5. tested alternative for billing days (not applied to app/): judge the leak on night flow alone
hit = (b.nf_ratio >= 0.08) & (b.nf_z >= 3)
print(f"night-flow check on billing days: {int(hit[b.leak_active].sum())}/{int(b.leak_active.sum())} leaks caught, "
      f"{int(hit[~b.leak_active].sum())}/{int((~b.leak_active).sum())} false alarms")
