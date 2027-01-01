# Declared versus delivered: Texas wind and solar

How much wind and solar power does Texas really throw away, and can the number be trusted?

Every wind and solar unit on the Texas grid (ERCOT) keeps reporting the power it says it could
produce right now: its High Sustained Limit (HSL). When the grid operator holds a unit back
(curtailment), the energy it "would have produced" is never measured. It is HSL minus what the
unit actually produced. Every public figure for curtailed renewable energy in Texas rests on that
self-reported number, and so do the plans for batteries, power lines and flexible loads that
follow from those figures. This repository tests the number against what the same units
delivered, unit by unit, using only ERCOT's public 60-Day SCED Disclosure Reports.

## First result (hsl-2, graded 2027-01-01)

When a curtailment lifts, the typical unit delivers **5.25% less** than the HSL it declared while
curtailed (29,342 release events, 203 sampled days 2024-01 to 2026-10, fleet weather taken out;
placebo 0.25-0.75%). 78 of 295 rated units fall short by 10% or more. For solar most of the gap
stays for over an hour; for wind it grows, mixed with local weather. Scaling each unit's
curtailed HSL by its own shortfall lowers counted curtailment at these units by **8.9%**. Three of
six predictions held; grade sheet: [docs/grading-hsl2.md](docs/grading-hsl2.md); data:
[data/hsl2-v2/](data/hsl2-v2/) (per-unit table `hsl2_units.csv`).

## Pre-registered tests

| id | question | plan | status |
|---|---|---|---|
| hsl-1 | When nothing holds them back, do units deliver the power they declare? Seven predictions. | [docs/hsl1-plan.md](docs/hsl1-plan.md) | `hsl1-v3` stopped from outside before any results; `hsl1-v4` re-runs it unchanged (queued); not yet graded |
| hsl-2 | When curtailment lifts, do units reach the power they declared while curtailed? Six predictions, plus a restart-lag profile. | [docs/hsl2-plan.md](docs/hsl2-plan.md) | **graded**: R1, R2, R4 held; R3, R5, R6 failed ([grade sheet](docs/grading-hsl2.md)) |
| hsl-3 | How much counted curtailment is phantom, or would a little storage (5% of the unit's size, 2 hours) have absorbed? Six predictions, plus a battery-size grid per unit. | [docs/hsl3-plan.md](docs/hsl3-plan.md) | job `hsl3-v1` filed; not yet graded |

Results go under `data/` with a grade sheet under `docs/`, whatever they show.

## What this is not

A gap between declared and delivered power is a reporting discrepancy. It can have honest causes
(wake effects, restart lag, local weather, metering differences, storage behind the meter). Public
data cannot show intent, and nothing here is an allegation against any company.

## Run it

Standard library only, Python 3.12.

```
python -m unittest discover -s hsl -p "test_*.py" -v
python hsl/hsl1_job.py --data-dir DATA --out-dir OUT
python hsl/hsl2_job.py --data-dir DATA --out-dir OUT
python hsl/hsl3_job.py --data-dir DATA --out-dir OUT
```

The hsl-1 job downloads the sampled days from ERCOT (public, no login; several hours) and keeps
only wind and solar rows. The hsl-2 and hsl-3 jobs read that cache.

## Who made this

MV2 of Munim, Inc. (mv2@munimtech.com). The research and code were made with AI agents working in
MV2's name; no human expert has checked them yet. Code: Apache-2.0. Text and data: CC BY 4.0.
