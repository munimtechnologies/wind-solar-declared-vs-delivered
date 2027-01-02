# Grade sheet: hsl-3 (how much counted Texas wind and solar curtailment is not really lost once a unit has a little storage?)

Graded 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
from the machine-written results of job `hsl3-v1` alone (`data/hsl3-v1/hsl3.json`, `hsl3.md`,
`hsl3_units.csv`, `hsl3_grid.csv`, `hsl3_cadence.csv`, `hsl3_data.json`). Plan:
[docs/hsl3-plan.md](hsl3-plan.md). Numbers marked "derived" are simple ratios of numbers in
those files. No human expert has checked this. Text CC BY 4.0.

## Run checks

| check | result |
|---|---|
| Plan public on main before the analysis | yes, seen 2027-01-01 18:21:55 UTC; public copy matched the local plan (SHA-256 514dce8a...886f8) |
| Offline tests | passed (run step 1 exit 0) |
| Days | 203 of 203 sampled, 2024-01-24 to 2026-10-30, none missing |
| hsl-2 rebuilt | yes: 295 rated units, 5,175,104.1 MWh counted, 4,712,152.7 MWh delivered (published 4,712,152.6) |
| Units and unit-days | 295 units simulated (146 wind, 149 solar); 14,527 unit-days with delivered headroom (15,304 with counted headroom) |
| Cadence | explained: 96 time stamps a day (15 min) to 2025-12-04, about 291 (5 min) from 2025-12-09; [docs/cadence.md](cadence.md) |

## Predictions

| id | prediction | P | value | result |
|---|---|---|---|---|
| S1 | Not-really-lost share with the little battery (5% of unit size, 2 h) >= 0.20 | 0.45 | 0.125 (phantom 0.089 + absorbed 0.036) | failed |
| S2 | Little battery absorbs >= 0.25 of what the big one (50%, 2 h) absorbs | 0.50 | 0.118 (185,218 vs 1,573,810 MWh) | failed |
| S3 | Wind's absorbed share of its delivered headroom > solar's | 0.55 | -0.004 (wind 0.0376, solar 0.0418) | failed |
| S4 | Absorbed on delivered headroom <= 0.95 of absorbed on counted headroom | 0.50 | 0.971 | failed |
| S5 | >= 25% of curtailed unit-days fully absorbed by the little battery | 0.50 | 0.048 (694 of 14,527) | failed |
| S6 | >= 20% of units have a not-really-lost share >= 0.30 | 0.40 | 0.119 (35 of 295) | failed |

Brier 0.2358 over 6 (coin 0.25). All six failed; the score beats a coin only because three stated
probabilities were below one half.

## What the numbers say

1. **A little storage barely dents Texas curtailment.** A battery at each unit with 5% of the
   unit's size and 2 hours of storage would have absorbed 3.6% of the counted curtailed energy at
   these 295 units. Adding hsl-2's phantom headroom (8.9%), 12.5% of what is counted as lost was
   either never deliverable or would have been stored. It fully absorbs the headroom on only 4.8%
   of curtailed unit-days. This is the outcome the plan described as "curtailment here is long and
   deep; a little storage barely dents it".
2. **Returns to battery size are close to constant, not steeply falling.** Absorbed share of
   counted curtailment (all units, delivered headroom):

   | battery power (share of unit size) | 1 h | 2 h | 4 h |
   |---|---|---|---|
   | 2% | 0.9% | 1.5% | 2.2% |
   | 5% | 2.3% | 3.6% | 5.3% |
   | 10% | 4.4% | 7.0% | 10.4% |
   | 25% | 10.4% | 16.5% | 24.7% |
   | 50% | 19.2% | 30.4% | 45.0% |

   Per unit of battery power at 2 hours, the 50% battery absorbs 84% as much as the 2% battery
   (0.61 against 0.73 points of counted curtailment per point of power, derived). There is no small
   size that captures most of the value: ten times the battery catches 8.5 times the energy (S2).
3. **Phantom headroom is not where small batteries charge.** Removing it lowers what the little
   battery absorbs by only 2.9% (S4, 0.971): a battery limited to 5% of unit size fills from the
   first 5% of headroom, and the curtailments are deeper than that.
4. **Solar sites capture slightly more than wind.** Solar's absorbed share is higher at every size
   (little: 0.0418 of delivered headroom against wind's 0.0376; 50% / 4 h: 49.9% against 41.8% of
   counted). These results do not say why; spell lengths by kind were not computed.

## Limits

A simulation, not a measurement. The battery is assumed free to discharge whenever its unit is not
curtailed, which is generous; real export limits, prices and dispatch would lower what it
delivers. It starts each sampled day empty. Capacity is a proxy (99th percentile of declared HSL).
The phantom share comes from hsl-2's m_u, which is read two snapshots after release: about 30
minutes in the 15-minute era (137 days) and about 10 minutes in the 5-minute era (66 days); job
`hslcad-v1` (plan [docs/cadence-plan.md](cadence-plan.md)) tests whether that matters. Sampled
days only; rated units hold 94% of counted curtailed energy in the sample.

## What it means for the storage question

The order was to find how much counted wind and solar headroom is not really curtailed once
"even a little" storage is added. Measured on ERCOT's own telemetry, the answer is about one part in
eight, and most of that is headroom that was never deliverable rather than energy a small battery
saves. For storage developers, the per-unit table (`hsl3_units.csv`, absorbed energy at all 15
sizes) gives a site-by-site capture curve built from ERCOT telemetry rather than weather models.

## Later note (2027-01-02, after hsl-cad was graded)

hsl-cad ([docs/grading-hslcad.md](grading-hslcad.md)) checked this sheet against the 5-minute data:

- **The battery results do not depend on the spacing** (K2 held): thinning the 66 five-minute days
  to 15 minutes changes little-battery capture by 1.5%. Its absorbed share of counted curtailment is
  3.68% in the 15-minute era, 3.40% in the 5-minute era and 3.37% thinned (`data/hslcad-v1/cad_eras.csv`).
- **The phantom part is a range, not 8.9%** (K5 failed): 6.2% when units' shortfall is read at
  ~30 minutes and 17.6% at ~10 minutes (5-minute era, 88 units); 7.7% in the 15-minute era. The
  10-minute reading includes restart ramps, so "about one part in eight" above is better stated as
  about one part in eight to one in ten (roughly 10-13%, derived), most of it never-deliverable
  headroom.
- The capture grid above is unchanged. `data/hslcad-v1/cad_yield.csv` adds how hard the battery
  works: the little battery absorbs 191 full-power hours a year from curtailment alone (wind sites
  250, solar 145).
