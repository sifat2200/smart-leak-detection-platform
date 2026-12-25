# Does the data fit the project?

Topic: detect physical leaks in district metered areas (DMAs) and rank them for investigation.
Goal: a personal project for job applications and research. Scores are a judgement-based guide, not a measurement.

> Scored before the billing-day fix, which was applied the same day (item 1 below is done). Claim A was not re-scored.

## Verdict by claim

| Claim | Score | Verdict |
|---|---|---|
| A. Working prototype and simulation study | 68 / 100 | Partial fit |
| B. Detects leaks in a real utility | 30 / 100 | Weak fit |
| C. Ranks DMAs better than a simpler method | not scored | Insufficient evidence: there is no ground truth for the ranking |

| Dimension | A | B | Reason |
|---|---|---|---|
| Domain relevance (25) | 16 | 6 | Sensible water-balance variables, but invented DMAs |
| Feature coverage (20) | 16 | 12 | Night flow, inflow, consumption, pressure events; no per-sensor pressure series |
| Target availability (20) | 14 | 3 | Generator labels hide leaks on billing days; 10 tagged rows in the provided data |
| Data quality (15) | 10 | 6 | No missing values or duplicates; clean baseline by construction |
| Method suitability (10) | 8 | 2 | Good for rules against simple models |
| Scope (10) | 4 | 1 | 60 days per DMA, one weekly pattern, no seasons |

## What would raise the score

1. Keep leak state and billing state as two separate labels, then re-score.
2. Let leaks and surges start at any day, so baselines can be contaminated.
3. Add seasons, sensor gaps and meter drift to the generator.
4. Test the night-flow and pressure parts on an independent simulator. BattLeDIM (L-Town) and LeakDB are public leak benchmarks; neither was checked here, so confirm their variables and licences. Both are simulated, not field data.
5. For the ranking: simulate cases where the right investigation order is known, and compare the fusion policy with sorting by night-flow uplift and by estimated loss.

## Research questions this setup can support

1. Do transparent rules or small learned models hold up better as noise and baseline contamination grow?
2. How much does a billing-batch artifact rule mask real leaks, and can night flow separate the two?
3. Does multi-source fusion rank DMAs better than a single-signal ranker, and how does it degrade when a source fails?

## For a portfolio

- Lead with what you measured, including the billing-day blind spot and how you found it.
- The docs refer to "Person A" and "Person B". State which parts you built and credit your teammate.
- The Data_Pack and rulebook appear to come from the hackathon organisers, and no licence was found in `Data_Pack/README.md`. Confirm you may publish them, or replace them with your own generated data.
- The README still presents the project as a hackathon final.
