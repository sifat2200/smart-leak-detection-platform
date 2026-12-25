# Water leak prioritization for a utility control room

**[Live website](https://sifat2200.github.io/smart-leak-detection-platform/)** | **[Demo video](https://sifat2200.github.io/smart-leak-detection-platform/media/demo.mp4)** | **[Final test results](docs/FINAL_TEST_RESULTS.md)**

A decision-support platform that ranks district metered areas (DMAs) for leak investigation, together with a
study of how far its leak detection can be trusted.

It combines daily flow metrics, pressure events, work orders and citizen reports (Bangla, English, Banglish)
into an explainable queue. People make every dispatch decision.

Built for **NeuraHack 2026** by **Team PromptX**: Md. Shefatullah Bin Sadik and Deb Aditya Barua.

**All data is synthetic.** Every result below comes from the project's own simulator and says nothing about
performance in a real utility.

[![Walkthrough of the project website](docs/media/demo.gif)](https://sifat2200.github.io/smart-leak-detection-platform/)

## What the evaluation found

### 1. The labels hid leaks on billing days

A billing batch distorts metered consumption for a day. The simulator labelled such a day `billing` even when a
leak was running, so missing that leak counted as correct. The rules suppressed leak detection on those days.

On 30 validation seeds, a leak was running on 475 of 1,750 billing days:

| | Before | After |
|---|---|---|
| Leaks caught on billing days (rules) | 67 of 475 | 434 of 475 |
| False alarms on leak-free billing days | 0 of 1,275 | 4 of 1,275 |

The fix judges a billing day on night flow, which billing does not affect in this simulator.

![Leaks caught on billing days before and after the fix](docs/plots/billing_fix.png)

### 2. A simple model beat the hand-written rules

Logistic regression against the rules on leak F1, with the metric and test
[written down](docs/FINAL_TEST_PROTOCOL.md) before the test data was generated, and run once:

| 30 unseen seeds | Leak F1 | Leak recall | Leak precision | Macro-F1 |
|---|---|---|---|---|
| Rules (used in the app) | 0.971 | 0.950 | 0.994 | 0.736 |
| Logistic regression | **0.985** | 0.985 | 0.984 | 0.732 |

Logistic regression scored higher in 29 of 30 seeds (paired Wilcoxon, p = 5.6e-09). It misses fewer leak days and
makes more wrong leak calls. The app still uses the rules, because an operator can read their reasons.
[Full results](docs/FINAL_TEST_RESULTS.md). The repository's history starts after this run, so it does not by
itself prove that the plan came first.

![Final test: rules against logistic regression](docs/plots/final_test.png)

On the validation seeds, random forest has the best macro-F1 but a lower leak F1 than the rules:

![Six methods on the validation seeds](docs/plots/model_comparison.png)

### 3. Leaks already running at the start are mostly invisible to the rules

Detection compares each DMA with its own recent past. When leaks may [start on any day](docs/HARDER_VARIANT_RESULTS.md),
recall on validation seeds falls from 0.939 to 0.816 for the rules and from 0.977 to 0.847 for logistic regression.
Almost all of the loss is in leaks with under 7 days of clean history: the rules never flag 91 of those 142.

A [check that needs no history](docs/COLD_START_RESULTS.md) (night flow relative to inflow) was tried and
**not adopted**. At its strictest tried threshold it cut the missed leaks from 91 to 54, but raised leak calls on
leak-free days from 0.13% to 1.87%.

![Leak days flagged by length of clean history](docs/plots/harder_variant.png)

![Missed cold-start leaks against false alarms](docs/plots/cold_start_tradeoff.png)

The plots are drawn from the result files by `python -m scripts.make_plots`. [Data exploration plots](dataset_analysis_output/plots/) are also in the repository; they were made before the billing-day fix.

## Screenshots

These are from the project website, which shows real output of the platform on synthetic data.

![Website home page](docs/media/home.png)

**The street at night**: windows go dark, but one buried pipe keeps leaking. This drawing is an illustration, not measured data.

![Street water network at 3 a.m. with a suspected leak](docs/media/street.png)

**Tonight's queue**: each area with its night flow, confidence and reasons.

![Ranked queue with the detail of one area](docs/media/queue.png)

**Findings**: the billing day fix, the final model test and the open limit.

![Billing days were hiding running leaks](docs/media/billing-fix.png)
![Logistic regression against the hand written rules](docs/media/model-test.png)
![Leaks that are still missed](docs/media/limits.png)

<p align="center"><img src="docs/media/mobile.png" alt="Website on a phone" width="300"></p>

## Architecture

```mermaid
flowchart TD
    DATA["Synthetic data<br/>flow, pressure, work orders,<br/>citizen reports"] --> ING["Ingest and validation<br/>bad rows rejected"]
    ING --> DB[("SQLite")]
    DB --> T["Temporal<br/>leak, billing or surge"]
    DB --> H["Hydraulic<br/>pressure, work orders"]
    DB --> R["Citizen reports<br/>Bangla, English, Banglish"]
    DB --> I["Impact<br/>loss, critical sites"]
    T --> F["Fusion policy F1 to F7<br/>confidence, review flags"]
    H --> F
    R --> F
    I --> F
    F --> API["FastAPI<br/>ranked queue"]
    API --> UI["Streamlit operator app"]
    UI --> P["A person decides<br/>and assigns a crew"]
    P --> C["Cases and audit trail"]
    C --> DB
    API --> M["Prometheus and Grafana"]
```

How the models are evaluated:

```mermaid
flowchart LR
    SIM["Simulator"] --> TR["Seed 42<br/>training"]
    SIM --> VAL["Seeds 100 to 129<br/>validation"]
    SIM --> FIN["Seeds 200 to 229<br/>final test, used once"]
    TR --> MOD["Logistic regression,<br/>random forest,<br/>decision tree"]
    MOD --> VAL
    VAL --> PLAN["Test plan written down"]
    PLAN --> FIN
```

The [full architecture](docs/ARCHITECTURE.md) covers data flow, degraded modes and deployment.

## How it works

| Part | What it does |
|---|---|
| Temporal | Robust 28-day baseline per DMA, CUSUM drift alarm, pattern rules, a decision tree as second opinion |
| Hydraulic | Pressure events, work-order age, sensor feed freshness |
| Citizen reports | Language detection, landmark to DMA mapping, copy removal, incident grouping |
| Impact | Estimated loss, nearby critical sites, population, deadline urgency |
| Fusion | Conflict rules, confidence caps, human-review flags, degraded and fallback modes |

FastAPI and SQLite behind a Streamlit operator UI, with Prometheus and Grafana monitoring. See
[fusion rules](docs/INTELLIGENCE_AND_FUSION.md) and
[review boundaries](docs/RESPONSIBLE_DESIGN.md).

## Run it

With Docker (Docker Desktop, Compose v2.24 or newer):

```bash
docker compose up --build
docker compose --profile monitoring up --build   # adds Prometheus and Grafana
```

| Service | URL |
|---|---|
| Operator UI | http://localhost:8501 |
| API docs | http://localhost:8000/docs |
| Health / readiness / metrics | http://localhost:8000/health, `/ready`, `/metrics` |
| Prometheus / Grafana | http://localhost:9090, http://localhost:3000 (user `admin`, password from `.env`, default `change-me`) |

Without Docker (tested with Python 3.11):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --port 8000      # terminal 1: loads Data_Pack on first start
streamlit run ui/main.py              # terminal 2, from the repo root
```

The first local start trains the decision tree, which takes some seconds. If an older
`models/temporal_tree.joblib` exists, delete it so the tree is retrained.

The operator app, replaying a case with two degraded pressure feeds (captured before the billing day fix):

![Operator app priority queue](docs/screenshots/01_ui_queue_scenario_C.png)

Scenarios and checks from the command line:

```bash
python -m app.cli replay B        # A to E; several at once: replay B C
python -m app.cli queue --top 5   # ranked queue
python -m app.cli invalid-test    # 6 bad rows, all rejected and logged
python -m app.cli reset           # reload the baseline
```

## Reproduce the results

Run from the repo root. Each script takes a few minutes.

```bash
pytest -q                              # 116 tests
python -m scripts.validate_models      # docs/VALIDATION_RESULTS.md, with baselines over 30 seeds
python -m scripts.harder_variant       # docs/HARDER_VARIANT_RESULTS.md
python -m scripts.cold_start_check     # docs/COLD_START_RESULTS.md
python -m scripts.final_test 100 102   # dry run of the final test (the real one refuses to run twice)
```

| Seeds | Use |
|---|---|
| 42 | Training |
| 7 | Single test set in `validate_models`; consulted during development, so optimistic |
| 100-129 | Validation: model comparison and rule choices |
| 200-229 | Final test, used once |
| 300 and above | Unused, for any future final test |

## Limitations

- Training and test data come from the same simulator. Real meter noise, seasons, sensor gaps and drift are not
  modelled.
- The simulator is easy: apparent loss alone detects most leaks.
- The fusion ranking is checked by scenario pass/fail tests only. It has not been compared with a simpler ranker.
- Most of each DMA's 28-day baseline is generated history, and the app caps confidence because of it.
- The load test, screenshots and browser end-to-end flows were recorded before the billing-day fix and have not
  been repeated. The Docker build has not been re-verified since that change.

## Repository layout

```
app/          ingest, four roles, fusion, scenarios, cases, API
ui/           Streamlit operator app
scripts/      validation and experiments
tests/        test suite
docs/         design notes, validation results, API contract, plots, website and its media
Data_Pack/    synthetic starter data and scenarios
data/         generated history
docker/, monitoring/, loadtest/, mock/
dataset_analysis_output/   exploratory analysis, taken before the billing-day fix
```

More: [data note](docs/DATA_NOTE.md), [validation approach](docs/VALIDATION.md), [load test](loadtest/RESULTS.md),
[API contract](docs/api_contract.md).

## Origin

Team PromptX (Md. Shefatullah Bin Sadik and Deb Aditya Barua) built the platform for the NeuraHack 2026 final, and `Data_Pack/` is the synthetic starter
data for that event. Some documents in `docs/` still follow the event's rulebook. The evaluation work above was
added afterwards.

Maintained by Md. Shefatullah Bin Sadik.

## License

[Apache License 2.0](LICENSE). Copyright 2026 Md. Shefatullah Bin Sadik and Deb Aditya Barua.

The license does not cover `Data_Pack/`, the synthetic starter data for NeuraHack 2026, which remains subject to the
organisers' terms. See [NOTICE](NOTICE).
