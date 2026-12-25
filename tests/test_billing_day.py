"""A billing batch and a leak can fall on the same day. The batch distorts apparent loss, so it must
never hide a night-flow leak."""
from sqlalchemy import select

from app import models as M
from app.fusion.ranker import build_queue
from app.ingest.generator import synth_eval_dataset
from app.roles import temporal
from tests.conftest import by_dma

# a billing day: apparent loss strongly negative, consumption far above baseline
BILLING = {"flag_billing": 1, "loss_z": -30.0, "cons_z": 20.0, "inflow_z": 4.0,
           "d_cons_pct": 0.3, "d_inflow_pct": 0.04, "d_nf_pct": 0.2, "cusum": 0.0}


def test_billing_day_with_raised_night_flow_is_a_leak():
    r = temporal.rule_label({**BILLING, "nf_ratio": 0.30, "nf_z": 10.0})
    assert r["leak"] and r["billing"]
    assert temporal.label_from_rules(r) == "leak"


def test_billing_day_with_flat_night_flow_stays_billing():
    r = temporal.rule_label({**BILLING, "nf_ratio": 0.01, "nf_z": 0.3})
    assert not r["leak"] and r["billing"]
    assert temporal.label_from_rules(r) == "billing"


def test_generator_records_leak_and_billing_separately():
    d = synth_eval_dataset(seed=7, hard=True, n_dmas=60)
    both = d[d["leak_active"] & d["billing_event"]]
    assert len(both) and set(both["label"]) <= {"leak", "leak_surge"}
    assert not d[d["label"] == "billing"]["leak_active"].any()


def test_queue_keeps_a_leak_that_coincides_with_a_billing_batch(db):
    last = db.scalars(select(M.Metric).where(M.Metric.dma_id == "DMA-GUL-014").order_by(M.Metric.ts.desc())).first()
    inflow = last.inflow_kl
    db.add(M.Metric(dma_id="DMA-GUL-014", ts="2025-12-02T00:00:00Z", metered_consumption_kl=inflow * 1.3,
                    night_flow_kl_h=last.night_flow_kl_h, inflow_kl=inflow, flags="billing_batch",
                    source="test", ingested_at="2025-12-02T01:00:00Z"))
    db.flush()
    g = by_dma(build_queue(db, use_cache=False))["DMA-GUL-014"]

    assert {"night_flow_uplift", "billing_artifact"} <= set(g["pattern"])
    assert g["next_step"] == "acoustic_verify" and "F2" in g["rules_fired"]
    assert g["factors"]["temporal"] >= 0.5 and g["ledger"]["suspicion"] > 0.15
    assert g["confidence"] <= 0.55 and g["review_required"]
    assert g["signals"]["est_loss_band_kl_day"][0] > 0          # not dragged to 0 by the negative apparent loss
    assert "billing batch" in g["headline"]
    assert any("billing" in h for h in g["human_decisions"])
    assert "পাইপে ক্ষতির চিহ্ন নয়" not in g["alert_bn"]["text"]      # "not a sign of pipe loss"


def test_leaks_start_early_only_when_asked():
    """The harder variant: a leak may start before there is any clean baseline."""
    default = synth_eval_dataset(seed=7, hard=True, n_dmas=60)
    harder = synth_eval_dataset(seed=7, hard=True, n_dmas=60, leak_any_day=True)
    assert default["leak_onset"].dropna().min() >= "2025-10-03"       # day 32 of a series starting 09-01
    assert harder["leak_onset"].dropna().min() < "2025-09-08"         # inside the 7-day warm-up
