# hsl-2: when curtailment lifts, do Texas wind and solar units reach the power they declared?

Pre-registration id: hsl-2.

Written 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
before any of the data below was analysed (job hsl1-v1 cached it on 2026-12-29/30 and analysed
nothing). Code: `hsl/hsl2_core.py`, `hsl/hsl2_job.py` (Apache-2.0); this text CC BY 4.0. No human
expert has reviewed it. Amendment A1 at the end was written the same day, also before any
analysis.

## Question

Texas curtails a large and growing amount of wind and solar energy: commonly quoted totals are
about 8 TWh a year, and yearly shares are published by
[LBNL's Utility-Scale Solar report](https://emp.lbl.gov/sites/default/files/2026-10/Utility%20Scale%20Solar%202026%20Edition%20Slides.pdf)
and by [ERCOT's market monitor](https://www.potomaceconomics.com/wp-content/uploads/2026/06/2025-State-of-the-Market-Report-for-ERCOT.pdf).
Figures like these guide where batteries, transmission lines and flexible loads get built.

None of that energy was ever measured. While a unit is curtailed, what it could have produced is
an estimate made by its own operator and telemetered as the High Sustained Limit (HSL); every
public curtailment figure for Texas is HSL minus output or HSL minus base point
([GridStatus](https://blog.gridstatus.io/curtailment/),
[Maji et al., ACM e-Energy 2025](https://doi.org/10.1145/3679240.3734627),
[LBNL](https://emp.lbl.gov/sites/default/files/2026-10/Utility%20Scale%20Solar%202026%20Edition%20Slides.pdf)).
There is a physical reason to expect the estimate to run high for wind: curtailed upstream
turbines shed weaker wakes, so turbine-by-turbine "possible power" overstates what the farm
would deliver at full output ([PossPOW, DTU](https://www.posspow.vindenergi.dtu.dk/posspow);
the project's [final report](https://energiforskning.dk/files/slutrapporter/psoposspow-finalprojectreport_v2.pdf)
works to a 5% error limit on that signal under Danish rules). Our searches found no comparable
accuracy test published for ERCOT.

The estimate meets a measurement at two moments: just after a curtailment ends, and just
before one begins. hsl-2 compares them there, unit by unit. Searches on 2027-01-01 (web, ERCOT
market-rule pages, arXiv-style and GitHub queries) found no such check for ERCOT or any other
U.S. grid; the closest work validates possible-power estimates on single Danish wind farms.

**What it can and cannot show.** A shortfall after release is a gap between declared and
delivered power. Honest causes exist: wakes, turbines or inverters that need time to restart,
and local weather that the fleet-wide control below does not capture (a constraint often stops
binding because the local wind is dropping). Public data cannot show intent; nothing here is an
allegation against any company.

## Data

The wind/solar rows of ERCOT's public 60-Day SCED Disclosure Reports (NP3-965-ER) for the fixed
hsl-1 sample: every 5th operating day from 2024-01-24 to 2026-10-30 (203 days), as cached by the
hsl-1 job. Each row is one SCED run; SCED runs about every 5 minutes (see A1). Events never span
two days.

## Rules (fixed now)

- Snapshot states as in hsl-1: on-line and valid (status starts with ON, no TEST; HSL, base point
  and output numeric; HSL >= 1 MW); curtailed if base point <= HSL - 2 MW, otherwise uncurtailed.
  One snapshot per unit and time stamp (the first row wins).
- Consecutive: two snapshots of the same unit at most 20 minutes apart. Steady: uncurtailed, and
  the previous consecutive snapshot uncurtailed too.
- Control ratio c(t1, t2) for a kind (wind or solar): output at t2 divided by output at t1,
  each summed over the units of that kind that are steady with HSL >= 5 MW at both times, the
  event's own unit left out. Needs at least 10 such units and 0.5 <= c <= 2; otherwise the event
  is dropped and counted as skipped.
- **Release event**: three consecutive snapshots C, D, E of a unit: C curtailed with HSL_C >= 10
  MW, D and E uncurtailed. Shortfall d = 1 - OUT_E / (HSL_C x c(t_C, t_E)).
- **Onset event**: three consecutive snapshots A, B1, B2: A steady, B1 and B2 curtailed,
  HSL_B2 >= 10 MW. Shortfall d = 1 - (OUT_A x c(t_A, t_B2)) / HSL_B2.
- **Placebo**: three consecutive uncurtailed snapshots, the first steady with HSL >= 10 MW; same
  formula as release. Reported only.
- Shortfalls are binned in 0.005 steps on [-1, 1] (clipped); medians are bin centres.
- Rated unit: at least 30 release events; a half is rated with at least 15. Halves split at
  2025-06-01 00:00 UTC by the time of the curtailed snapshot. m_u = the unit's median release
  shortfall. A unit's onset median needs at least 30 onset events.
- Curtailed energy: sum over curtailed snapshots of max(HSL - output, 0) x (24 h / number of time
  stamps that day). Adjusted: max(HSL x (1 - m_u) - output, 0), rated units only.

## Predictions (graded once; stated probability that each holds)

| id | prediction | P |
|---|---|---|
| R1 | Fleet-wide median release shortfall, wind and solar together, is >= 0.02 (n >= 5,000 events) | 0.55 |
| R2 | At least 10% of rated units have m_u >= 0.10 (>= 50 rated units) | 0.45 |
| R3 | Spearman of the unit's median release shortfall between halves >= 0.40 (n >= 30 units) | 0.55 |
| R4 | Spearman between a unit's release median and its onset median >= 0.30 (n >= 30 units) | 0.50 |
| R5 | Adjusted curtailed energy is <= 0.90 of HSL-minus-output curtailed energy (rated units, >= 50) | 0.45 |
| R6 | Wind's fleet median release shortfall is greater than solar's (each >= 1,000 events) | 0.55 |

Brier score over scorable predictions against 0.25 for a coin.

Reported, not graded: per-unit table (`hsl2_units.csv`); for wind and solar separately the number
of release, onset and placebo events and their median shortfalls, the number of units at or above
0.10 and at or below -0.05, curtailed and adjusted energy; skipped events; the share of all
curtailed energy that rated units hold; and (A1) the release-lag profile and snapshots per day.

## How to read the outcome

- R1 and R5 fail, placebo near zero: the declared potential is delivered once the limit lifts;
  Texas curtailment totals stand as published. That would be the first public validation of them.
- R1 holds: the typical curtailed HSL is not reached two snapshots after release. With the placebo
  near zero this is a real effect of release, not of the method; the A1 lag profile then says
  how much is restart lag (the shortfall fades over the next snapshots) and how much is an
  estimate that ran high (it stays).
- R2 and R3 hold: the shortfall is a stable property of particular units, which local weather
  alone should not produce. R4 holding says the same from the other end of the curtailment.
- R5 holds: at least a tenth of the curtailed energy counted for these units would not have been
  produced, so published Texas curtailment totals are too high by about that share. Because
  curtailment is often shallow, a few percent of HSL is enough to move the total this much.
- R6 holds: the gap is larger for wind, as wake physics predicts.

## Execution

Job `hsl2-v2` (sealed container, standard library): runs its offline tests, reads the cached
sample, waits up to 5 hours for this file to be public on main of
`munimtechnologies/wind-solar-declared-vs-delivered`, then grades once. If the file is not public
by then, the job analyses anyway and writes `plan_public_before_analysis: false` and the SHA-256
of this text into its results; any write-up must then say the rules were fixed and hashed before
the analysis but were not public before it. Any later change to the rules is a new id.

## Limits

Telemetry, not revenue meters. About 5 minutes between snapshots, so output at E is read about
10 minutes after the last curtailed snapshot; a unit that needs longer to return counts as short
in the graded test (the A1 profile follows it for up to 8 snapshots). SCED limits how fast a base
point rises, so a unit that is still ramping back usually still counts as curtailed; D is the
first snapshot at which its base point is back within 2 MW of HSL. The control is fleet-wide, not
local. A unit that is curtailed again within two snapshots gives no event, so long, clean
releases are over-represented. One fifth of days. Units with co-located storage may differ for
physical reasons. Work made with AI agents; no human expert has checked it.

## Amendment A1 (2027-01-01, later the same day, before any analysis)

No rule, threshold, prediction or probability above was changed. Two things were corrected or
added before any job ran this plan:

1. **Cadence.** The first text said snapshots are about 15 minutes apart and that E is read
   about 30 minutes after release. The 60-Day SCED Disclosure keeps one row per SCED run, about
   every 5 minutes, so E is read about 10 minutes after the last curtailed snapshot. The graded
   rules are in snapshots and seconds and do not change. Results report the mean number of time
   stamps per day (`snapshots_per_day`).
2. **Release-lag profile (reported, not graded).** Because E comes only about 10 minutes after
   release, a shortfall there could be restart lag rather than an estimate that ran high. For
   every last curtailed snapshot C (HSL_C >= 10 MW) followed by uncurtailed consecutive
   snapshots, the job also computes d_k = 1 - OUT_{C+k} / (HSL_C x c(t_C, t_{C+k})) for
   k = 2..8, stopping at the first snapshot that is curtailed, off or more than 20 minutes after
   the one before; a k without a usable control ratio is left out. k = 2 is the graded release
   event. For wind and solar it reports, per k, the number of events, the median d_k, the mean
   minutes after C, and the same median for deep releases (HSL_C - base point_C >= 10% of
   HSL_C). Reading: a median that falls towards the placebo as k grows is restart lag; one that
   stays flat is a declared potential the unit did not deliver. Later k over-represent long
   uncurtailed spells, so the profile is descriptive.
