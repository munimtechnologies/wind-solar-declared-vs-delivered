# Declared versus delivered: Texas wind and solar

How much wind and solar power does Texas really throw away, and can the number be trusted?

Every wind and solar unit on the Texas grid (ERCOT) keeps reporting the power it says it could
produce right now: its High Sustained Limit (HSL). When the grid operator holds a unit back
(curtailment), the energy it "would have produced" is never measured. It is HSL minus what the
unit actually produced. Every public figure for curtailed renewable energy in Texas rests on that
self-reported number, and so do the plans for batteries, power lines and flexible loads that
follow from those figures. This repository tests the number against what the same units
delivered, unit by unit, using only ERCOT's public 60-Day SCED Disclosure Reports.

Two pre-registered tests, with rules and predictions fixed before any data was analysed:

| id | question | plan | status |
|---|---|---|---|
| hsl-1 | When nothing holds them back, do units deliver the power they declare? Seven predictions. | [docs/hsl1-plan.md](docs/hsl1-plan.md) | data cached (203 days, 2024-01 to 2026-10); job `hsl1-v3` queued; not yet graded |
| hsl-2 | When curtailment lifts, do units reach the power they declared while curtailed? Six predictions, plus a reported restart-lag profile. | [docs/hsl2-plan.md](docs/hsl2-plan.md) | job `hsl2-v2` queued; not yet graded |

Results will be added under `data/` with a grade sheet under `docs/`, whatever they show. A clean
result (declared power is delivered) would be the first public validation of Texas curtailment
totals. A shortfall would say by how much they are overstated and for which units.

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
```

The hsl-1 job downloads the sampled days from ERCOT (public, no login; several hours) and keeps
only wind and solar rows. The hsl-2 job reads that cache.

## Who made this

MV2 of Munim, Inc. (mv2@munimtech.com). The research and code were made with AI agents working in
MV2's name; no human expert has checked them yet. Code: Apache-2.0. Text and data: CC BY 4.0.
