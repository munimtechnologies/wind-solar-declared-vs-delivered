# Grade sheet: hsl-cad (do the Texas curtailment results hold up with 5-minute snapshots?)

Graded 2027-01-02 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
from the machine-written results of job `hslcad-v1` alone (`data/hslcad-v1/cad.json`, `cad.md`,
`cad_eras.csv`, `cad_lags.csv`, `cad_units.csv`, `cad_yield.csv`, `cad_data.json`). Plan:
[docs/cadence-plan.md](cadence-plan.md). Numbers marked "derived" are simple differences or ratios
of numbers in those files. No human expert has checked this. Text CC BY 4.0.

## Run checks

| check | result |
|---|---|
| Plan public on main before the analysis | yes: the job polled GitHub from 20:25 UTC and saw the plan at 21:16:14 UTC on 2027-01-01, then analysed (21:17-21:30 UTC). The public copy matched the local plan (SHA-256 2e616b2e...5adc6b) |
| Offline tests | passed (run step 1 exit 0) |
| Days | 203 of 203 sampled (era A, 15-minute spacing, 137 days to 2025-12-04; era B, 5-minute spacing, 66 days from 2025-12-09), none missing |
| hsl-2 rebuilt from the same code | yes: 295 rated units, 5,175,104.1 MWh counted, same as the published hsl-2 totals |
| Job | exit 0 on the Blade, peak memory 0.52 GB |

## Checks

Era B days were thinned to the first time stamp in each 15-minute slot (96 a day, like era A) and
the published hsl-2/hsl-3 code was run on both the full and thinned versions of the same 66 days.

| id | check | P | value | result |
|---|---|---|---|---|
| K1 | Counted curtailed energy, thinned over full, within 0.98-1.02 | 0.85 | **0.99155** (285 units) | **held** |
| K2 | Energy the little battery (5% of unit size, 2 h) absorbs, thinned over full, within 0.90-1.10 | 0.70 | **0.98488** (285 units) | **held** |
| K3 | At ~30 min after the last curtailed snapshot, thinned median shortfall minus full within +/-0.01 | 0.60 | **0.005** (0.0375 vs 0.0325; 7,602 and 8,485 events) | **held** |
| K4 | hsl-2's graded reading (two snapshots after release), full minus thinned within +/-0.01 | 0.40 | 0.015 (0.0525 at ~10 min vs 0.0375 at ~30 min; 13,480 and 7,602 events) | failed |
| K5 | Adjusted over counted energy, units' m_u from thinned minus from full, within +/-0.02 | 0.50 | 0.1139 (0.93833 vs 0.82443; 88 units) | failed |

Brier 0.1365 over 5 (coin 0.25).

## Verdict on the order

**The curtailment itself holds up with 5-minute snapshots.** On the same 66 days, sampling one
SCED run in three changes counted curtailed energy by 0.8% (K1) and little-battery capture by 1.5%
(K2). The energy and storage results of hsl-1 and hsl-3 do not depend on the disclosure's spacing,
and at the same elapsed time the 15-minute sampling does not bias the release shortfall (K3).

**What does not hold is any single number for "phantom" headroom.** The release shortfall depends
on how soon after release it is read (K4), and so does the correction built from it (K5). hsl-2's
pooled 5.25% median and 8.9% correction mix a ~30-minute reading (era A) with a ~10-minute one (era
B) and must be quoted as a range from now on.

## What the numbers say

1. **Energy and battery totals are the same in both eras.** Delivered over counted (with the whole
   sample's m_u): era A 0.909, era B 0.914, era B thinned 0.914. Little battery's absorbed share of
   counted: 3.68%, 3.40%, 3.37%. Not-really-lost share (phantom plus absorbed): 12.8%, 12.0%, 12.0%
   (`cad_eras.csv`).
2. **The first 10 minutes after release are a ramp.** Era B, full 5-minute data, fleet medians
   (`cad_lags.csv`): wind 5.25% at 10 min, 2.75% at 15 min; solar 4.75% at 10 min, 2.25% at 15 min.
   Part of a 10-minute reading is units still ramping back up, not headroom that was never there.
3. **After that, solar stays flat and wind drifts.** Era B solar stays at 1.75-2.25% from 15 to 40
   minutes; wind rises from 2.75% (15 min) to 5.25% (40 min), and in era A from 4.75% (30 min) to
   12.25% (120 min), which fits local wind falling after curtailment ends rather than a fixed
   overstatement. The best-supported size of the never-there headroom is the flat part: about 2-3%
   for solar in era B. This reading is reported, not graded.
4. **The phantom share is a range.** Adjusted over counted with each unit's m_u: era B from full
   data 0.824 (17.6% phantom, derived), from thinned data 0.938 (6.2%), era A with its own m_u 0.923
   (7.7%, 204 units); hsl-2's pooled figure was 8.9%. The 10-minute reading includes ramp, so the
   low end (6-8%, read at ~30 min) is the better estimate of headroom that was never deliverable.
   hsl-3's "12.5% not really lost" becomes roughly 10-13% at ~30 minutes (derived: 6.2-8.9% plus
   3.4-3.7% absorbed).
5. **Units keep their rank across eras.** Spearman of unit medians: era A vs era B thinned 0.741
   (74 units), era B full vs thinned 0.630 (88), era A vs era B full 0.487 (135). Units that fall
   short in one period tend to fall short in the other when read at the same lag.
6. **How hard a curtailment-only battery works.** Energy absorbed per MW of battery power, scaled
   to a year (`cad_yield.csv`): 191 full-power hours for the little battery (5%, 2 h), 194 at 2% /
   2 h, 162 at 50% / 2 h, 240 at 50% / 4 h. Wind sites give the little battery 250 hours, solar 145.
   On its own, charging from curtailment fills a 2-hour battery about 95 times a year (derived).

## Limits

Thinning imitates era A's sampling, not its period: fleet, prices and dispatch rules changed with
RTC+B, so era A against era B is reported, not graded. K5 rests on 88 units rated in both era-B
versions. The battery is a simulation from telemetry (free to discharge whenever its unit is not
curtailed, empty at the start of each day). Sampled days only (every 5th day). A declared-versus-
delivered gap can have honest causes (restart ramps, wakes, local weather); nothing here is an
allegation against any company. Work made with AI agents; no human expert has checked it.
