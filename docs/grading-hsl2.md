# Grade sheet: hsl-2 (when curtailment lifts, do Texas wind and solar units reach the power they declared?)

Graded 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
from the machine-written results of job `hsl2-v2` alone (`data/hsl2-v2/hsl2.json`,
`hsl2.md`, `hsl2_units.csv`, `hsl2_data.json`). Plan: [docs/hsl2-plan.md](hsl2-plan.md). No number
below is computed by hand except where marked "derived" (simple ratios of numbers in
`hsl2.json`). No human expert has checked this. Text CC BY 4.0.

## Run checks

| check | result |
|---|---|
| Plan public on main before the analysis | yes, seen 2027-01-01 16:22:10 UTC; public copy matched the local plan (SHA-256 5ce7620a...96e12) |
| Offline tests | passed (run step 1 exit 0) |
| Days | 203 of 203 sampled, 2024-01-24 to 2026-10-30, none missing |
| Units | 734 wind/solar units seen, 295 rated (>= 30 release events): 146 wind, 149 solar |
| Release events | 29,342 (17,151 wind, 12,191 solar); needed >= 5,000 |
| Placebo (nothing happened) | median 0.0075 wind (7.5 M triples), 0.0025 solar (3.0 M): the method gives about zero when nothing changes |
| Events dropped for lack of a control | 704 release, 206 onset (small next to the events kept) |
| **Cadence** | **159.4 SCED time stamps per day on average, not the ~288 that amendment A1 expected.** The lag profile agrees: E (k = 2) came a mean 21.7 min (wind) and 19.3 min (solar) after the last curtailed snapshot, so about 10 min per step, not 5. Graded rules are counted in snapshots and seconds and are unaffected; the reading "E is about 10 minutes after release" in the plan should be "about 20 minutes". Cause not yet known; job hsl3-v1 reports time stamps and gaps for every day. (Resolved later the same day; see the note at the end.) |

## Predictions

| id | prediction | P | value | result |
|---|---|---|---|---|
| R1 | Fleet median release shortfall >= 0.02 | 0.55 | **0.0525** (n 29,342) | **held** |
| R2 | >= 10% of rated units have m_u >= 0.10 | 0.45 | **0.264** (78 of 295) | **held** |
| R3 | Spearman of unit medians between halves >= 0.40 | 0.55 | 0.389 (211 units) | failed (narrowly) |
| R4 | Spearman of a unit's release and onset medians >= 0.30 | 0.50 | **0.655** (224 units) | **held** |
| R5 | Adjusted curtailed energy <= 0.90 of counted | 0.45 | 0.911 | failed (narrowly) |
| R6 | Wind's median release shortfall > solar's | 0.55 | -0.005 (wind 0.0525, solar 0.0575) | failed |

Brier 0.2604 over 6 (coin 0.25): the stated probabilities were no better than a coin.

## What the numbers say

1. **Declared power is not reached when curtailment lifts.** About 20 minutes after the last
   curtailed snapshot, the typical unit delivers 5.25% less than the HSL it declared while
   curtailed, after the fleet-wide weather change is taken out. The placebo gives 0.25-0.75%, so
   this is an effect of release, not of the method.
2. **It is a property of particular units.** 78 of 295 rated units (43 wind, 35 solar) fall
   short by a median 10% or more; 8 run 5% or more the other way. Units that fall short on
   release also declare more than their earlier output implies when a curtailment begins
   (R4, rho 0.655). Stability across the two halves of the sample is moderate (R3, rho 0.389,
   just under the 0.40 bar).
3. **Solar: most of the gap stays.** Solar's release shortfall falls from 5.75% at k = 2 (19
   min) to 3.75% at k = 3 (28 min) and then stays at 3.75% to k = 8 (74 min); for deep releases
   it stays at 2.75-3.25%. Solar's onset shortfall is 4.25%. Both ends of a curtailment point to
   solar HSLs that run about 3-4% above what the units deliver; about 2 points of the first
   reading is restart lag.
4. **Wind: the gap grows after release.** Wind's release shortfall is 5.25% at k = 2, 4.25% at
   k = 3, then rises to 8.25% by k = 8 (88 min); its onset shortfall is 1.75%. A curtailment
   often ends because local wind is dropping, which a fleet-wide control cannot remove, so the
   wind numbers mix an HSL that ran high with local weather. This design cannot separate the two
   for wind.
5. **Counted curtailment would be 8.9% lower.** For rated units (94.3% of all counted curtailed
   energy in the sample), scaling each unit's curtailed HSL by (1 - m_u) turns 5,175,104 MWh into
   4,712,153 MWh: ratio 0.911 (wind 0.899, solar 0.928, derived). R5's bar of 0.90 was missed by
   0.011.
   Derived, rough: the 203 days are about 1 in 5 of 2024-01-24 to 2026-10-30, so counted
   curtailment at rated units runs about 9.3 TWh a year and the adjustment about 0.8 TWh a year.

## What it is not

A shortfall is a declared-versus-delivered gap. It can come from wakes, restart time, local
weather, or an HSL set from a forecast; public data cannot show intent, and nothing here is an
allegation against any company.

## Status of the rest of the program

- hsl-1 (uncurtailed moments): job `hsl1-v3` was stopped from outside (exit 143) about two minutes
  into its analysis on 2027-01-01 and wrote no results; `hsl1-v4` re-runs it unchanged and was
  still queued when this was graded. It is not graded here. (Graded later the same day:
  [docs/grading-hsl1.md](grading-hsl1.md).)
- hsl-3 (pre-registered with this grade sheet, [docs/hsl3-plan.md](hsl3-plan.md)): how much of the
  counted curtailment is phantom, or would be absorbed by even a little storage at the unit.
  (Graded later the same day: [docs/grading-hsl3.md](grading-hsl3.md).)

## Later note (2027-01-01, after hsl-3 ran): the cadence, and what it does to points 1, 3 and 4

The grades above stand; they count snapshots, as the plan said. What changes is how they read in
minutes. The sample holds two regimes ([docs/cadence.md](cadence.md)): 137 days up to 2025-12-04
with one time stamp per 15 minutes, and 66 days from 2025-12-09 (after ERCOT's RTC+B go-live) with
one per 5 minutes. So "two snapshots after the last curtailed one" is about 30 minutes in the first
group and about 10 minutes in the second, and the "about 20 minutes" above is their average, not a
typical lag. In the 15-minute group the real end of a curtailment can also fall up to 15 minutes
before the first uncurtailed snapshot.

- Points 1, 2 and 5 are pooled over both lags. Whether the 5.25% median and the 8.9% correction
  move with the lag is tested by hsl-cad ([docs/cadence-plan.md](cadence-plan.md), checks K4, K5).
- Points 3 and 4 (the lag profile) mix lags at every k: for example, k = 2 in the 15-minute group
  and k = 6 in the 5-minute group are both about 30 minutes. The readings "about 2 points of the
  first reading is restart lag" and "the gap grows after release" are withdrawn until hsl-cad
  reports the profile by minutes for each group separately.

## Later note (2027-01-02, after hsl-cad was graded)

hsl-cad ([docs/grading-hslcad.md](grading-hslcad.md)) settled both questions:

- **Counted curtailed energy does not depend on the spacing** (K1 held: 0.99155), so the energy
  base of point 5 stands.
- **The shortfall depends on when it is read** (K4 failed): on the same 66 five-minute days the
  graded reading is 5.25% at ~10 minutes and 3.75% at ~30 minutes. So the pooled 5.25% in point 1
  is a mix of the two and is not one typical lag.
- **The 8.9% correction is a range** (K5 failed): in era B, m_u read at ~30 minutes gives 6.2%,
  read at ~10 minutes 17.6%; era A with its own m_u gives 7.7%. The 10-minute reading includes
  units still ramping back (fleet medians fall from 5.25% to 2.75% for wind and 4.75% to 2.25% for
  solar between 10 and 15 minutes), so the low end is the better estimate of headroom that was
  never deliverable.
- **The lag profile, now per era in minutes** (`data/hslcad-v1/cad_lags.csv`), restores the
  withdrawn readings in corrected form: solar stays flat at about 2% from 15 to 40 minutes in era
  B (restart lag is about the first 10 minutes), and wind's shortfall grows with time after
  release in both eras (era A: 4.75% at 30 min to 12.25% at 120 min).
