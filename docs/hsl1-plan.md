# hsl-1: do Texas wind and solar units declare more power than they deliver?

Pre-registration id: hsl-1.

Written 2026-12-29 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
before any of the data below was analysed. Code: `outage/hsl1_core.py`, `outage/hsl1_job.py`
(Apache-2.0); this text CC BY 4.0. No human expert has reviewed it.

(Everything down to "Amendments" is the text of 2026-12-29, unchanged. The amendments were
written on 2027-01-01, still before any analysis, and say where the code now lives and how the
job runs.)

## Question

Every wind (WGR) and solar (PVGR) resource in ERCOT telemeters a High Sustained Limit (HSL):
the output its operator (QSE) says the plant could produce at that moment. The number is
self-reported, and a lot rests on it:

- **Public curtailment estimates** for Texas are built from it: HSL minus base point
  ([World Climate Service 2024](https://www.worldclimateservice.com/2024/10/18/ercot-curtailment/),
  [GridStatus](https://blog.gridstatus.io/curtailment/),
  [Spillway](https://github.com/BraydenSmith1/spillway)) or HSL minus actual output
  ([Maji, Irwin, Shenoy & Sitaraman, ACM e-Energy 2025](https://github.com/codecexp/nodal-curtailment-analysis)).
  Commonly quoted totals (about 8.3 TWh in 2024) come from this kind of calculation.
- **ERCOT's wind/solar profiles** use HSL as the plant's uncurtailed potential
  ([UL for ERCOT, 2022](https://www.ercot.com/files/docs/2022/12/19/ERCOT_1980-2021_WindSolarGenProfiles_FINAL_public.pdf)).
- **Physical Responsive Capability**, the reserve measure that triggers ERCOT advisories and
  emergency alerts, has a wind term of the form min(max(RDF_w x HSL - output, 0), 0.2 x RDF_w x HSL)
  ([NPRR 706](https://www.ercot.com/files/docs/2015/05/20/706NPRR_01_Restore_the_ability_to_use_Physical_Responsive_Reserve_Capability_as_an_Indicator_of_Available_Frequency_Responsive_Capacity__052015.doc)).
  An HSL above what the plant actually produces counts as reserve.

The UK analogue was measured: in 2024 Bloomberg found 40 of 121 British wind farms declared at
least 10% more output than they produced, and Ofgem opened an investigation
([Bloomberg, Feb 2024](https://www.bloomberg.com/graphics/2024-uk-wind-farms-overstate-output/)).
Prior-art searches on 2026-12-29 (web, GitHub, arXiv-style queries; listed in the grade sheet)
found no unit-by-unit check of ERCOT HSLs against delivered output. hsl-1 is that check.

**What it can and cannot show.** A persistent gap between declared and delivered output is a
reporting discrepancy. It can come from honest causes (stale telemetry, a plant-side estimate
of turbine availability or irradiance that runs high, metering point differences, a battery or
load behind the meter). Public data cannot show intent. Nothing produced by hsl-1 is an
allegation of fraud against any company, and results will be described as declared-versus-
delivered gaps.

## Data

ERCOT 60-Day SCED Disclosure Reports (NP3-965-ER, public, no login), generation-resource CSV:
SCED Time Stamp, Repeated Hour Flag, QSE, Resource Name, Resource Type, HSL, Base Point,
Telemetered Net Output, Telemetered Resource Status. Sample: every 5th operating day from the
first listed one through the last listed one (about 200 of about 1,000 days, January 2024 to
late October 2026; all weekdays and seasons). Only wind/solar rows are cached.

## Rules (fixed now)

- IRR row: Resource Type starts with WIND or PVGR. On-line and valid: status starts with ON and
  does not contain TEST; HSL, Base Point, output numeric; HSL >= 1 MW.
- Curtailed snapshot: Base Point <= HSL - 2 MW (ERCOT's own WGR curtailment test).
- Settled uncurtailed snapshot: on-line and valid, not curtailed, HSL >= 5 MW, the unit's previous
  snapshot on-line and valid at most 20 min earlier, and its last curtailed snapshot more than
  15 min earlier.
- Gap ratio r = (HSL - output) / HSL, binned in 0.005 steps on [-1, 1]; medians are bin centres.
- Snapshot weight 24 h / number of distinct time stamps in the day's IRR rows (energies cover the
  sampled days only).
- Rated unit: at least 200 settled uncurtailed snapshots; a half is rated with at least 100.
  Halves split at 2025-06-01 00:00 UTC (as in truth-4). Unit median m_u over both halves.
- QSE of a unit: its most frequent QSE code.

## Predictions (graded once; stated probability that each holds)

| id | prediction | P |
|---|---|---|
| H1 | Fleet-wide median r over all settled uncurtailed snapshots is within +/-0.01 (n >= 10,000) | 0.70 |
| H2 | At least 5% of rated units have m_u >= 0.10 (>= 50 rated units) | 0.50 |
| H3 | Spearman of m_u between halves >= 0.50 (units rated in both halves, n >= 30) | 0.60 |
| H4 | The top 10% of rated units by declared-minus-delivered energy (uncurtailed) hold >= 50% of it | 0.60 |
| H5 | Curtailed energy after removing each rated unit's own median gap, max(HSL(1 - m_u) - output, 0), is <= 0.90 of HSL-minus-output curtailed energy | 0.35 |
| H6 | HSL-minus-output summed over every valid on-line snapshot of rated units is >= 1.15 x the same sum over curtailed snapshots only | 0.40 |
| H7 | Unit medians differ between QSEs (QSEs with >= 3 rated units, >= 3 QSEs): between-QSE sum of squares, 2,000 shuffles within WIND/PVGR, seed 20261229, p < 0.01 | 0.55 |

Brier score over scorable predictions against 0.25 for a coin.

Reported, not graded: per-unit table (`hsl1_units.csv`), per-QSE table (`hsl1_qse.csv`), monthly
fleet median (`hsl1_months.csv`), wind and solar separately, share of curtailed snapshots where
output exceeded base point by more than max(2 MW, 5% of HSL), and the average MW the wind PRC
term would count from uncurtailed gaps at RDF_w = 1.

## How to read the outcome

- H1 holds and H2 fails: HSLs are honest in the typical snapshot; curtailment estimates stand.
- H2 and H3 hold: a set of units persistently declares more than it delivers; with H4, the gap is
  concentrated and worth naming unit by unit (as discrepancies, with the honest causes above).
- H5 holds: at least a tenth of what HSL-based methods call curtailment is a reporting gap, so
  published Texas curtailment totals are too high by roughly that share.
- H6 holds: a formula that does not filter on base point counts at least 15% extra.
- H7 holds: the gap is an operator practice (a QSE habit), not plant physics.

## Execution

Job `hsl1-v1` (sealed container, standard library, network on): runs the offline tests, caches
the sampled days, waits until this file is public on main, then grades once. Any later change is
a new id. If the plan never goes public, the job stops without analysing.

## Limits

Telemetry, not revenue meters. Snapshots are the SCED runs the disclosure keeps (about one per
15 minutes; the cadence may differ after RTC+B went live on 2025-12-05, and weights follow the
time stamps), so energies are approximate. Units with co-located storage or
self-consumption may show gaps for physical reasons. One fifth of days only. Work made with AI
agents; no human expert has checked it.

## Amendments (2027-01-01, before any analysis)

What happened: job `hsl1-v1` ran on 2026-12-29/30. Its nine offline tests passed and it cached all
203 sampled days (2024-01-24 to 2026-10-30, no errors). This plan was not published, so the job
waited and was stopped at its time limit. It analysed nothing: its only output is the download
note `hsl1_data.json`. No rule, threshold, prediction or probability above has been changed.

1. **Where it lives.** The plan and code move to a repository of their own,
   `munimtechnologies/wind-solar-declared-vs-delivered` (plan `docs/hsl1-plan.md`, code `hsl/`).
   `hsl1_core.py`, `sced_parse.py` and `test_hsl1_core.py` carry over from hsl1-v1 with the same
   rules and the same nine tests; only the job script changed, as described in 2 and 3.
2. **The sample is frozen.** ERCOT's listing moves forward every day, so "the first listed day"
   would now give different days. Job `hsl1-v2` uses the 203 days hsl1-v1 drew under the rule
   above (every 5th day from 2024-01-24) and downloads a day only if the cache lacks it.
3. **If the plan is still not public.** hsl1-v2 waits up to 6 hours from its start for this file
   to be public. If it is not, the job analyses anyway, and writes into its results
   `plan_public_before_analysis: false` and the SHA-256 of the plan text it ran under. Any
   write-up must then say that the rules were fixed and hashed before the analysis but were not
   public before it. (This replaces "If the plan never goes public, the job stops without
   analysing.")
4. **A note on reading H1.** ERCOT's protocols (Section 6.5.5.2; see
   [NPRR352](https://www.ercot.com/mktrules/issues/NPRR352)) ask the operator for its best
   estimate of the unit's capability, and before 2011 tied an uncurtailed wind unit's HSL to its
   actual output. Many operators still send an HSL that follows output when not curtailed. A
   small uncurtailed gap therefore says little about the HSL a unit declares while it is
   curtailed, which is the number curtailment totals rest on. That question is hsl-2
   (`docs/hsl2-plan.md`). H5's reading above is limited accordingly.

## Amendment 5 (2027-01-01, later the same day, still before any analysis)

5. **Cadence, and the job's name.** The Limits section above says snapshots are about one per
   15 minutes. That was wrong: the 60-Day SCED Disclosure keeps one row per SCED run, and SCED
   runs about every 5 minutes, so a day has roughly 288 or more time stamps. No rule depends on
   this (the 20-minute and 15-minute windows are in seconds, and energy weights follow the actual
   number of time stamps in each day). The results now also report the mean number of time
   stamps per day (`snapshots_per_day`). The job that runs this plan is `hsl1-v3`, with the same
   rules and tests as `hsl1-v2` (filed by a run that ended before finishing; only the newest
   version of a job runs).
