# hsl-cad results (machine-written, job hslcad-v1)

Days fed 203 of 203 (era A 137, era B 66). Plan public before analysis: True (SHA-256 2e616b2eaa01ae2293b65f92a9c5f64563ce64b7d28003f2b63c15aa3c5adc6b).
hsl-2 rebuilt and matches the published totals: True.

| id | value | n | stated P | result |
|---|---|---|---|---|
| K1 | 0.99155 | 285 | 0.85 | held |
| K2 | 0.98488 | 285 | 0.70 | held |
| K3 | 0.005 | 7602 | 0.60 | held |
| K4 | 0.015 | 7602 | 0.40 | failed |
| K5 | 0.1139 | 88 | 0.50 | failed |

Brier 0.1365 over 5 scorable (coin 0.25).

Measured: {"k1_ratio": 0.99155, "k1_units": 285, "k2_ratio": 0.98488, "k2_units": 285, "k3_full": 0.0325, "k3_thin": 0.0375, "k3_n_full": 8485, "k3_n_thin": 7602, "k4_full": 0.0525, "k4_thin": 0.0375, "k4_n_full": 13480, "k4_n_thin": 7602, "k5_full": 0.82443, "k5_thin": 0.93833, "k5_units": 88}

Reported: {"era_A_adjusted_over_counted_own_m": {"ratio": 0.92296, "units": 204, "counted_mwh": 3019371.6, "adjusted_mwh": 2786767.7}, "era_B_adjusted_over_counted": {"units": 88, "counted_mwh": 1136305.7, "adjusted_mwh_m_full": 936807.7, "adjusted_mwh_m_thin": 1066228.0}, "unit_median_agreement": {"A_vs_B_thin": {"units": 74, "spearman": 0.741}, "B_full_vs_B_thin": {"units": 88, "spearman": 0.6295}, "A_vs_B_full": {"units": 135, "spearman": 0.4865}}, "rated_units_per_set": {"A": 204, "B": 178, "Bt": 88}}

| set | days | stamps/day | counted MWh | delivered/counted | little absorbed share | not-lost share | wind k2 median (min) | solar k2 median (min) |
|---|---|---|---|---|---|---|---|---|
| A (15-min, to 2025-12-04) | 137 | 96.0 | 3303720.5 | 0.90855 | 0.03682 | 0.12827 | 0.0475 (30.0) | 0.0675 (30.0) |
| B (5-min, from 2025-12-09) | 66 | 291.0 | 1871383.6 | 0.91406 | 0.03397 | 0.11991 | 0.0575 (9.8) | 0.0475 (9.75) |
| B thinned to 15-min | 66 | 96.0 | 1855576.7 | 0.91412 | 0.03374 | 0.11962 | 0.0475 (30.0) | 0.0325 (30.0) |
