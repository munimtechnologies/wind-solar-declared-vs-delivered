# Grade sheet: hsl-1 (when nothing holds them back, do Texas wind and solar units deliver the power they declare?)

Graded 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
from the machine-written results of job `hsl1-v4` alone (`data/hsl1-v4/hsl1.json`, `hsl1.md`,
`hsl1_units.csv`, `hsl1_qse.csv`, `hsl1_months.csv`, `hsl1_data.json`). Plan:
[docs/hsl1-plan.md](hsl1-plan.md). Numbers marked "derived" are simple ratios of numbers in
`hsl1.json`. No human expert has checked this. Text CC BY 4.0.

## Run checks

| check | result |
|---|---|
| Plan public on main before the analysis | yes, seen 2027-01-01 18:03:08 UTC; public copy matched the local plan (SHA-256 7643b296...a00397) |
| Offline tests | passed (run step 1 exit 0) |
| Days | 203 of 203 sampled, 2024-01-24 to 2026-10-30, none missing, no download errors |
| Units | 734 wind/solar units, 701 rated (>= 200 settled uncurtailed snapshots): 396 wind, 305 solar |
| Rows read | 21,642,870 wind/solar rows; 12,116,555 settled uncurtailed snapshots |
| Cadence | 159.4 time stamps a day on average. Resolved: 96 a day (15 min apart) up to 2025-12-04, about 291 (5 min apart) from 2025-12-09; see [docs/cadence.md](cadence.md). Amendment 5's "roughly 288 or more" was wrong for the 137 era-A days; the original Limits text ("about one per 15 minutes; the cadence may differ after RTC+B") was right. |

## Predictions

| id | prediction | P | value | result |
|---|---|---|---|---|
| H1 | Fleet median gap ratio on settled uncurtailed snapshots within +/-0.01 | 0.70 | **0.0025** (n 12,116,555) | **held** |
| H2 | >= 5% of rated units have a median gap >= 0.10 | 0.50 | 0.0014 (1 of 701) | failed |
| H3 | Spearman of unit medians between halves >= 0.50 | 0.60 | 0.127 (608 units) | failed |
| H4 | Top 10% of rated units hold >= 50% of declared-minus-delivered energy | 0.60 | 0.401 (71 units) | failed |
| H5 | Removing each unit's uncurtailed gap leaves <= 0.90 of curtailed energy | 0.35 | 0.997 | failed |
| H6 | HSL-minus-output over all on-line snapshots >= 1.15 x over curtailed ones | 0.40 | 1.138 | failed (narrowly) |
| H7 | Unit medians differ between QSEs (permutation p < 0.01) | 0.55 | **p = 0.0005** (468 units, 47 QSEs) | **held** |

Brier 0.2207 over 7 (coin 0.25).

## What the numbers say

1. **When not curtailed, declared power tracks output.** The median settled uncurtailed snapshot
   sits in the 0 to 0.5% bin (reported 0.0025), for wind and for solar, and in every one of the
   34 months, before and after the 2025-12-05 change in spacing (`hsl1_months.csv`). Only 1 of
   701 rated units declares 10% or more above its output. Over the sample, rated wind units
   delivered 61,917,081 MWh against 62,214,905 MWh declared (0.48% below, derived) and solar
   35,221,451 against 35,369,309 MWh (0.42% below, derived).
2. **So this test cannot see the gap that matters.** As amendment 4 of the plan warned, ERCOT asks
   for a best estimate of capability, and many operators send an HSL that follows output when the
   unit is free to run. The uncurtailed gap is too small to correct curtailment with (H5: 0.997).
   The gap that moves curtailment totals is in the HSL declared while curtailed, which hsl-2
   measured: a median 5.25% shortfall at release and an 8.9% lower count at 295 rated units.
3. **H3's low correlation is mostly ties.** Nearly every unit's median falls in the same 0.5%-wide
   bin, so there is little spread to rank; this is not evidence that some units' gaps are unstable.
4. **Operators differ, slightly.** H7 held at the smallest p the 2,000 shuffles allow: the between-
   operator sum of squares was 0.0135 against 0.0023 expected by chance. The differences are real
   but small, since all unit medians are near zero (per-operator table `hsl1_qse.csv`).
5. **Counting every on-line snapshot adds 13.8%** (H6, 1.138, just under the 1.15 bar): a formula
   that does not filter on base point counts 6,246,833 MWh instead of 5,488,962 MWh at rated units
   on the sampled days.
6. **Reported:** in 13.1% of curtailed snapshots output exceeded base point by more than
   max(2 MW, 5% of HSL). HSL minus base point counts 2.3% more than HSL minus output for wind and
   4.5% more for solar (derived). The wind term of Physical Responsive Capability would count an
   average 77.35 MW from uncurtailed gaps at RDF 1.

## Timing note

One rule uses time since curtailment: a snapshot counts as settled only if the last curtailed one
is more than 900 s earlier. In era A snapshots are about 900 s apart (daily median gap 899 or 900 s,
daily largest 903 to 919 s), so the first uncurtailed
snapshot after a curtailment is sometimes counted as settled. The monthly medians are identical
in both eras (0.0025), so this does not change H1. Job `hslcad-v1` checks the timing-dependent
results of hsl-2 and hsl-3.

## What it is not

A declared-versus-delivered gap is a reporting discrepancy with possible honest causes. Public data
cannot show intent, and nothing here is an allegation against any company.
