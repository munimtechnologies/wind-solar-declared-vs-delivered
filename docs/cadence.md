# The 159-per-day SCED cadence anomaly, resolved

Written 2027-01-01 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com), from
`data/hsl3-v1/hsl3_cadence.csv` (time stamps and gaps for each of the 203 sampled days, written by
job `hsl3-v1`). Updated 2027-01-02 with the hsl-cad outcome. No human expert has checked this.
Text CC BY 4.0.

## What was odd

hsl-2 counted 159.4 distinct SCED time stamps per sampled day, where amendment A1 of the hsl-2 plan
and amendment 5 of the hsl-1 plan had said "roughly 288 or more" (SCED runs about every 5 minutes).
hsl-2's release reading, two snapshots after the last curtailed one, came a mean 21.7 minutes
(wind) and 19.3 minutes (solar) later, not 10.

## What the data show

The sample is two regimes, not one odd cadence:

| period | sampled days | time stamps a day | spacing (daily median gap) | daily largest gap | days with any gap > 400 s |
|---|---|---|---|---|---|
| 2024-01-24 to 2025-12-04 (era A) | 137 | 96 on 136 days; 92 on 2025-03-09 | 899-900 s | 903-919 s | all 137 (every gap is ~900 s) |
| 2025-12-09 to 2026-10-30 (era B) | 66 | 288 to 301 (mean 291.0) | 300 s | 305-1,003 s | 4 (one gap each) |

- 2025-03-09 is the day daylight time began: a 23-hour day, so 92 = 96 - 4.
- Mean over the sample: (13,148 + 19,204) / 203 = 159.4, exactly what hsl-2 reported.
- The switch falls between the sampled days 2025-12-04 and 2025-12-09, which brackets ERCOT's
  Real-Time Co-optimization plus Batteries (RTC+B) go-live on 2025-12-05.
- Era B has slightly more than 288 stamps on most days (up to 301), i.e. occasional extra SCED
  runs inside a 5-minute interval; [Modo Energy's ERCOT methodology](https://modoenergy.com/benchmarks/methodology/asset/ercot)
  likewise keeps "the latest SCED record in each 5-minute interval" for post-RTC+B disclosure data.
- Before RTC+B the disclosure's generation-resource file held one SCED run per 15 minutes. Two
  independent users of the same report treat it that way: the open-source
  [gridstatus](https://opensource.gridstatus.io/en/v0.27.0/autoapi/gridstatus/ercot/) library
  labels it `REAL_TIME_15_MIN`, and a DOE dataset built from it
  ([OSTI 2997963](https://www.osti.gov/biblio/2997963)) describes 15-minute resolution. ERCOT's
  product page for NP3-965-ER does not state the resolution.

So it was not a parsing fault or lost data: it is the report itself. The original hsl-1 plan's
Limits text ("about one per 15 minutes; the cadence may differ after RTC+B went live on
2025-12-05") was right, and the two later amendments that "corrected" it to ~288 a day were wrong
for the 137 era-A days. The plans stay frozen; this note is the correction.

## What it changes (outcome of hsl-cad, graded 2027-01-02)

| result | depends on spacing? | status |
|---|---|---|
| Energy sums (counted, adjusted, declared, delivered) | No: thinning era-B days to 15 minutes changes counted curtailed energy by 0.8% | **K1 held** (0.99155) |
| hsl-1 H1-H7 | Barely: monthly medians are 0.0025 in all 34 months, both eras | graded as is |
| hsl-3 battery capture | No: thinning changes little-battery capture by 1.5% | **K2 held** (0.98488) |
| Release shortfall at the same elapsed time | No: ~30 min after release, 15-minute sampling reads 0.5 points higher | **K3 held** (0.005) |
| hsl-2 release shortfall (R1, R2, R3, R6, m_u) | Yes, through the reading time: ~10 min reads 5.25%, ~30 min reads 3.75% on the same days | **K4 failed** (0.015); quote per era |
| hsl-2 R5 / hsl-3 phantom share (8.9%) | Yes, through m_u: 6.2% (30-min m_u) to 17.6% (10-min m_u) in era B | **K5 failed** (0.114); quote as a range |
| hsl-2 lag profile (k = 2..8) | Yes | replaced by the profile in minutes, per era (`data/hslcad-v1/cad_lags.csv`) |

Grade sheet: [docs/grading-hslcad.md](grading-hslcad.md).
