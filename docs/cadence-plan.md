# hsl-cad: do the hsl-1, hsl-2 and hsl-3 results depend on the disclosure's 15- versus 5-minute spacing?

Pre-registration id: hsl-cad.

Written 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com).
Code: `hsl/cadence_core.py`, `hsl/cadence_job.py`, `hsl/fetch_deps.py` (Apache-2.0); this text
CC BY 4.0. No human expert has reviewed it.

**What was known when this was written.** hsl-1, hsl-2 and hsl-3 had been graded (docs/grading-hsl1.md,
docs/grading-hsl2.md, docs/grading-hsl3.md). The hsl-3 job's per-day table
(`data/hsl3-v1/hsl3_cadence.csv`) showed why hsl-2 found 159.4 SCED time stamps a day rather than
about 288: every sampled day up to 2025-12-04 (era A, 137 days) has 96 time stamps 15 minutes
apart (92 on the 23-hour day 2025-03-09), and every sampled day from 2025-12-09 (era B, 66 days)
has 288 to 301 time stamps 5 minutes apart. The switch falls on ERCOT's RTC+B go-live,
2025-12-05. No split of any result by era, and no thinning of era-B days, had been computed.

## Why it matters

Energy sums weight each snapshot by 24 h / the day's number of time stamps, so they are right in
both eras on average. But hsl-2 measures its release shortfall two snapshots after the last
curtailed one: about 30 minutes later in era A and about 10 minutes later in era B. In era A the
true end of a curtailment can also fall anywhere in the 15 minutes before the first uncurtailed
snapshot. Each unit's median shortfall m_u, hsl-2's 8.9% correction and hsl-3's phantom share
all rest on that mixture.

## Method

- Era of a day: A before 2025-12-05, B from it.
- Thinning: an era-B day reduced to the rows of the first time stamp in each 15-minute UTC slot
  (about 96 a day), which mimics era A. Weights follow the thinned count (24 h / stamps).
- Everything else is the published code, unchanged (commit 392417877eceeb201fd8d41f46c8469f4c0d14ce):
  hsl-2's snapshot states, release events, release lags and m_u (at least 30 release events), and
  hsl-3's battery simulation with the hsl-2 m_u of the whole sample.
- Release lags are also binned by minutes after the last curtailed snapshot (nearest 5 minutes,
  up to 120); "about 30 minutes" means 1,650 to 1,950 seconds after it.

## Checks (graded once; stated probability that each holds)

| id | check | P |
|---|---|---|
| K1 | Era B: counted curtailed energy (HSL minus output) at hsl-2's rated units, thinned over full, is within 0.98 to 1.02 (>= 50 units) | 0.85 |
| K2 | Era B: energy the little battery (5% of the unit's size, 2 h) absorbs from delivered headroom, thinned over full, is within 0.90 to 1.10 (>= 50 units) | 0.70 |
| K3 | Era B, at about 30 minutes after the last curtailed snapshot: fleet median release shortfall on thinned days minus that on full days is within +/-0.01 (>= 1,000 events each) | 0.60 |
| K4 | Era B: fleet median of the graded release event (two snapshots after C) on full days minus that on thinned days is within +/-0.01 (>= 1,000 events each) | 0.40 |
| K5 | Era B: adjusted over counted curtailed energy, using units' m_u from thinned events minus using m_u from full events, is within +/-0.02 (units rated in both, >= 50) | 0.50 |

Brier score over scorable checks against 0.25 for a coin.

Reported, not graded: per-era table (`cad_eras.csv`: counted and delivered energy, little-battery
absorbed and not-lost shares, release medians and mean minutes for wind and solar) for era A, era
B and era B thinned; release shortfall by minutes for each (`cad_lags.csv`); each unit's m_u from
era A, era B and era B thinned (`cad_units.csv`) with rank correlations between them; era A's own
adjusted over counted ratio; and, for every battery size, the energy absorbed per MW of battery
power per year on the sampled days (`cad_yield.csv`).

## How to read the outcome

- K1 and K2 hold: the energy and battery results of hsl-1 and hsl-3 do not depend on the spacing.
- K3 holds: at the same elapsed time, 15-minute sampling does not bias the shortfall.
- K4 fails: hsl-2's shortfall depends on how soon after release it is read, so the pooled 5.25%
  is a mix of a ~10-minute and a ~30-minute reading, and timing claims must be made per era.
- K5 fails: hsl-2's 8.9% correction (and hsl-3's phantom share) moves by more than 2 points with
  the reading time; both should then be quoted as a range.

## Execution

Job `hslcad-v1` (sealed container, standard library; the published modules are fetched from the
pinned commit): runs its offline tests, reads the cached sample, waits up to 6 hours for this
file to be public on main of `munimtechnologies/wind-solar-declared-vs-delivered`, then grades
once. If it is not public by then, the job analyses anyway and writes
`plan_public_before_analysis: false` and the SHA-256 of this text; any write-up must then say so.

## Limits

Thinning era-B days imitates era A's sampling but not its period: curtailment, fleet and market
rules changed between 2024 and 2026 (RTC+B itself changed dispatch), so era A against era B is
reported, not graded. Sampled days only. Work made with AI agents; no human expert has checked it.
