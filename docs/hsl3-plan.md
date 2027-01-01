# hsl-3: how much of Texas's counted wind and solar curtailment is not really lost once a unit has even a little storage?

Pre-registration id: hsl-3.

Written 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com).
Code: `hsl/hsl3_core.py`, `hsl/hsl3_job.py` (Apache-2.0); this text CC BY 4.0. No human expert has
reviewed it.

**What was known when this was written.** hsl-2 had been graded (docs/grading-hsl2.md): on the
same 203 sampled days, units reach a median 5.25% less than their curtailed HSL once a
curtailment lifts, and scaling each of the 295 rated units' curtailed HSL by (1 - its own median
release shortfall) leaves 0.911 of their counted curtailed energy. No battery simulation, no
per-unit capacity figure and no cadence diagnostic had been computed on these data.

## Question

Public Texas curtailment totals (about 8 TWh a year) count, for every curtailed snapshot, the
unit's declared HSL minus its output. Those totals are read as energy lost, and they are a large
part of the case for adding storage at wind and solar sites. hsl-3 splits the counted energy of
hsl-2's rated units into three parts:

- **phantom**: counted minus delivered headroom, where delivered headroom uses HSL x (1 - m_u)
  (hsl-2's adjustment; declared but, by hsl-2's measure, not deliverable);
- **absorbed**: delivered headroom that a small battery at the unit would have taken in while the
  unit was curtailed;
- **lost**: the rest.

"Not really lost" = phantom + absorbed, as a share of counted. The headline battery ("a little
storage") has power 5% of the unit's size and 2 hours at full power.

Searches on 2027-01-01 found storage studies of ERCOT curtailment that model the system
([arXiv 2502.15958](https://arxiv.org/abs/2502.15958)), revenue studies of co-located batteries
([Modo Energy](https://modoenergy.com/research/ercot-co-located-battery-energy-storage-systems-renewables-wind-solar-revenues-charge-discharge-curtailment-opportunity-cost-custom-indices)),
node-level curtailment statistics without storage
([Maji et al., e-Energy 2025](https://lass.cs.umass.edu/papers/pdf/eenergy25-curtailment.pdf)), and
single-site battery sizing for curtailment elsewhere. We found no unit-by-unit storage capture
curve for the ERCOT fleet from its telemetry, and none that removes declared-but-undeliverable
headroom first.

## Data

The wind/solar rows of ERCOT's 60-Day SCED Disclosure Reports for the fixed hsl-1 sample (every
5th operating day, 2024-01-24 to 2026-10-30, 203 days), as cached by the hsl-1 job. Snapshot
states exactly as in hsl-2 (`hsl2_core.unit_series`): curtailed if base point <= HSL - 2 MW,
uncurtailed otherwise, off if not on-line and valid. Each snapshot lasts w = 24 h / the day's
number of distinct SCED time stamps.

## Rules (fixed now)

- Units: hsl-2's rated units, with m_u rebuilt by running hsl-2's pass 1 unchanged. The job checks
  the rebuild against the published hsl-2 numbers (295 units; 5,175,104.1 MWh counted; 4,712,152.6
  MWh adjusted; within 2 MWh) and reports the result.
- Capacity proxy cap_u: 99th percentile of the unit's HSL over its on-line valid snapshots in
  the sample, 1-MW bins, lower edge.
- Battery grid: power P = f x cap_u for f in {0.02, 0.05, 0.10, 0.25, 0.50}, duration h in
  {1, 2, 4} hours (energy P x h). Little = (0.05, 2); big = (0.50, 2).
- Simulation for each unit and sampled day, in time order, battery empty at the day's start:
  curtailed snapshot with headroom H = (HSL x s - output) x w > 0 (s = 1 for counted, 1 - m_u for
  delivered): charge c = min(H, P x w, room / 0.85), state of charge += 0.85 c, absorbed += c;
  uncurtailed snapshot: discharge min(P x w, state of charge); off: nothing. Round-trip
  efficiency 0.85, charged on the way in.
- A unit-day counts when its headroom is > 0. It is fully absorbed when the little battery
  absorbs >= 99% of it.

## Predictions (graded once; stated probability that each holds)

All on delivered headroom unless said; each needs >= 50 units and >= 1,000 unit-days.

| id | prediction | P |
|---|---|---|
| S1 | Not-really-lost share of counted curtailment with the little battery, (counted - delivered + absorbed) / counted, is >= 0.20 | 0.45 |
| S2 | The little battery absorbs >= 0.25 of what the big one (10x the power and energy) absorbs | 0.50 |
| S3 | Wind's absorbed share of its delivered headroom (little battery) is greater than solar's (each >= 20 units) | 0.55 |
| S4 | Absorbed energy with the little battery on delivered headroom is <= 0.95 of that on counted headroom | 0.50 |
| S5 | At least 25% of curtailed unit-days are fully absorbed by the little battery | 0.50 |
| S6 | At least 20% of units have a not-really-lost share >= 0.30 with the little battery | 0.40 |

Brier score over scorable predictions against 0.25 for a coin.

Reported, not graded: the whole grid (`hsl3_grid.csv`) for all units, wind and solar, counted
and delivered; the per-unit table (`hsl3_units.csv`: cap, m_u, counted, delivered, absorbed at
every size); and a cadence diagnostic per day (`hsl3_cadence.csv`: time stamps, median and
largest gap), because hsl-2 found 159.4 time stamps a day on average where about 288 were expected.

## How to read the outcome

- S1 holds: at least a fifth of what Texas counts as curtailed wind and solar energy at these
  units was either never deliverable or would have been saved by a battery 5% of the unit's size.
- S1 fails with a low absorbed share: curtailment here is long and deep; a little storage
  barely dents it, and the case for storage at these sites needs big batteries.
- S2 holds: returns on storage for curtailment fall off steeply; the first few percent of
  power does much of the work.
- S4 holds: small batteries sized on counted headroom would be over-valued by at least 5%,
  because part of the shallow headroom they would catch is phantom.
- S5 and S6 say how often and at how many sites a little storage is enough.

## Execution

Job `hsl3-v1` (sealed container, standard library): runs its offline tests, reads the cached
sample, waits up to 4 hours for this file to be public on main of
`munimtechnologies/wind-solar-declared-vs-delivered`, then grades once. If it is not public by
then, the job analyses anyway and writes `plan_public_before_analysis: false` and the SHA-256 of
this text; any write-up must then say so. Any later change to the rules is a new id.

## Limits

A simulation, not a measurement: no battery charged here. The battery sits behind the unit and
is assumed free to discharge whenever the unit is not curtailed; a real site's export limit,
prices and dispatch would lower what it delivers. The battery starts each sampled day empty
(days are one in five, so carry-over cannot be followed). cap_u is a proxy from declared HSL. m_u
comes from hsl-2, whose limits carry over (fleet-wide weather control; local weather and restart
lag can contribute). Sampled days only; rated units hold 94% of counted curtailed energy in the
sample. Work made with AI agents; no human expert has checked it.
