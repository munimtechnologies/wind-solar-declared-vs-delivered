# Declared versus delivered: Texas wind and solar

How much wind and solar power does Texas really throw away, how much could storage save, and can
the numbers be trusted?

Every wind and solar unit on the Texas grid (ERCOT) keeps reporting the power it says it could
produce right now: its High Sustained Limit (HSL). When the grid operator holds a unit back
(curtailment), the energy it "would have produced" is never measured. It is HSL minus what the
unit actually produced. Every public figure for curtailed renewable energy in Texas rests on that
self-reported number, and so do the plans for batteries, power lines and flexible loads that
follow from those figures. This repository tests the number against what the same units
delivered, unit by unit, using only ERCOT's public 60-Day SCED Disclosure Reports, and asks how
much of the counted curtailment a battery at the unit would actually catch.

## Results so far (203 sampled days, 2024-01 to 2026-10; all plans public before the analysis)

- **hsl-2: declared power is not reached when curtailment lifts.** The typical unit delivers
  **5.25% less** than the HSL it declared while curtailed (29,342 release events, fleet weather
  taken out; placebo 0.25-0.75%). 78 of 295 rated units fall short by 10% or more. How big that
  shortfall is depends on when it is read (hsl-cad below), so the correction to counted
  curtailment is a range: **about 6-9%** when read ~30 minutes after release (up to 17.6% at ~10
  minutes, which includes restart ramps). [Grade sheet](docs/grading-hsl2.md), [data](data/hsl2-v2/).
- **hsl-1: when not curtailed, declared power tracks output** (median gap 0-0.5%; 1 of 701 rated
  units at 10% or more). The uncurtailed check cannot see hsl-2's gap, which lives in the HSL
  declared while curtailed. 2 of 7 predictions held. [Grade sheet](docs/grading-hsl1.md),
  [data](data/hsl1-v4/).
- **hsl-3: a little storage barely dents curtailment.** A battery at each unit with 5% of its
  size and 2 hours would have absorbed **3.6%** of counted curtailed energy; with the phantom
  headroom, roughly 10-13% of what is counted as lost was never deliverable or would have been
  stored. Capture grows almost in proportion to battery size (50% / 4 h: 45%), so there is no
  small sweet spot. All 6 predictions failed. [Grade sheet](docs/grading-hsl3.md),
  [data](data/hsl3-v1/) (per-unit capture at 15 battery sizes: `hsl3_units.csv`).
- **hsl-cad: the curtailment holds up with 5-minute snapshots.** ERCOT's disclosure holds one SCED
  run per 15 minutes up to 2025-12-04 and one per 5 minutes from RTC+B (2025-12-05)
  ([docs/cadence.md](docs/cadence.md)). Thinning the 5-minute days to 15 minutes changes counted
  curtailed energy by 0.8% and battery capture by 1.5%; the release shortfall, though, depends on
  how soon after release it is read. 3 of 5 checks held. [Grade sheet](docs/grading-hslcad.md),
  [data](data/hslcad-v1/) (shortfall by minutes after release: `cad_lags.csv`; battery full-power
  hours per year: `cad_yield.csv`).

## Pre-registered tests

| id | question | plan | status |
|---|---|---|---|
| hsl-1 | When nothing holds them back, do units deliver the power they declare? | [docs/hsl1-plan.md](docs/hsl1-plan.md) | **graded**: H1, H7 held; H2-H6 failed ([grade sheet](docs/grading-hsl1.md)) |
| hsl-2 | When curtailment lifts, do units reach the power they declared while curtailed? | [docs/hsl2-plan.md](docs/hsl2-plan.md) | **graded**: R1, R2, R4 held; R3, R5, R6 failed ([grade sheet](docs/grading-hsl2.md)) |
| hsl-3 | How much counted curtailment is phantom, or absorbed by a little storage (5% of unit size, 2 h)? | [docs/hsl3-plan.md](docs/hsl3-plan.md) | **graded**: S1-S6 all failed ([grade sheet](docs/grading-hsl3.md)) |
| hsl-cad | Do the results depend on the 15- versus 5-minute spacing? Five checks, thinning 5-minute days to 15 minutes. | [docs/cadence-plan.md](docs/cadence-plan.md) | **graded**: K1, K2, K3 held; K4, K5 failed ([grade sheet](docs/grading-hslcad.md)) |

Results go under `data/` with a grade sheet under `docs/`, whatever they show.

## What this is not

A gap between declared and delivered power is a reporting discrepancy. It can have honest causes
(wake effects, restart lag, local weather, metering differences, storage behind the meter). Public
data cannot show intent, and nothing here is an allegation against any company. The battery
results are a simulation from telemetry, not a measurement of real batteries.

## Run it

Standard library only, Python 3.12.

```
python -m unittest discover -s hsl -p "test_*.py" -v
python hsl/hsl1_job.py --data-dir DATA --out-dir OUT
python hsl/hsl2_job.py --data-dir DATA --out-dir OUT
python hsl/hsl3_job.py --data-dir DATA --out-dir OUT
python hsl/cadence_job.py --data-dir DATA --out-dir OUT
```

The hsl-1 job downloads the sampled days from ERCOT (public, no login; several hours) and keeps
only wind and solar rows. The other jobs read that cache.

## Who made this

MV2 of Munim, Inc. (mv2@munimtech.com). The research and code were made with AI agents working in
MV2's name; no human expert has checked them yet. Code: Apache-2.0. Text and data: CC BY 4.0.
