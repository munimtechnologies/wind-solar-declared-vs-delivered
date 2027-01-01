# hsl-2 results (machine-written)

Days fed 203 of 203 sampled (2024-01-24 to 2026-10-30); IRR units 734, rated 295.
Plan public before analysis: True (plan SHA-256 5ce7620ae65e21c78dbacb16d5b2a883109719657c5378fcb294b598be896e12).

| id | value | n | stated P | result |
|---|---|---|---|---|
| R1 | 0.0525 | 29342 | 0.55 | held |
| R2 | 0.26440677966101694 | 295 | 0.45 | held |
| R3 | 0.38938032470751405 | 211 | 0.55 | failed |
| R4 | 0.6550957980461295 | 224 | 0.50 | held |
| R5 | 0.9105425712264025 | 295 | 0.45 | failed |
| R6 | -0.005 | 12191 | 0.55 | failed |

Brier 0.2604 over 6 scorable (coin 0.25).

Reported: {"skipped_no_control": {"off": 704, "on": 206, "pl": 78065}, "snapshots_per_day": 159.4, "WIND": {"rated_units": 146, "median_of_unit_medians": 0.0475, "units_shortfall_ge_0.10": 43, "units_shortfall_le_-0.05": 5, "curtailed_hsl_minus_output_mwh": 3141316.3, "curtailed_adjusted_mwh": 2825232.9, "release_events": 17151, "release_median_shortfall": 0.0525, "onset_events": 11110, "onset_median_shortfall": 0.0175, "placebo_events": 7527281, "placebo_median_shortfall": 0.0075, "release_lag_profile": [{"k": 2, "n": 17151, "median_shortfall": 0.0525, "n_deep": 13947, "median_shortfall_deep": 0.0575, "mean_minutes": 21.69}, {"k": 3, "n": 14839, "median_shortfall": 0.0425, "n_deep": 11997, "median_shortfall_deep": 0.0475, "mean_minutes": 32.81}, {"k": 4, "n": 13492, "median_shortfall": 0.0475, "n_deep": 10885, "median_shortfall_deep": 0.0475, "mean_minutes": 43.92}, {"k": 5, "n": 12543, "median_shortfall": 0.0525, "n_deep": 10097, "median_shortfall_deep": 0.0525, "mean_minutes": 55.1}, {"k": 6, "n": 11831, "median_shortfall": 0.0625, "n_deep": 9525, "median_shortfall_deep": 0.0675, "mean_minutes": 66.24}, {"k": 7, "n": 11227, "median_shortfall": 0.0725, "n_deep": 9004, "median_shortfall_deep": 0.0725, "mean_minutes": 77.3}, {"k": 8, "n": 10701, "median_shortfall": 0.0825, "n_deep": 8584, "median_shortfall_deep": 0.0825, "mean_minutes": 88.16}]}, "PVGR": {"rated_units": 149, "median_of_unit_medians": 0.0575, "units_shortfall_ge_0.10": 35, "units_shortfall_le_-0.05": 3, "curtailed_hsl_minus_output_mwh": 2033787.9, "curtailed_adjusted_mwh": 1886919.7, "release_events": 12191, "release_median_shortfall": 0.0575, "onset_events": 7716, "onset_median_shortfall": 0.0425, "placebo_events": 2963259, "placebo_median_shortfall": 0.0025, "release_lag_profile": [{"k": 2, "n": 12191, "median_shortfall": 0.0575, "n_deep": 9862, "median_shortfall_deep": 0.0575, "mean_minutes": 19.33}, {"k": 3, "n": 9793, "median_shortfall": 0.0375, "n_deep": 7830, "median_shortfall_deep": 0.0325, "mean_minutes": 28.43}, {"k": 4, "n": 8384, "median_shortfall": 0.0375, "n_deep": 6662, "median_shortfall_deep": 0.0325, "mean_minutes": 37.41}, {"k": 5, "n": 7387, "median_shortfall": 0.0375, "n_deep": 5828, "median_shortfall_deep": 0.0275, "mean_minutes": 46.24}, {"k": 6, "n": 6638, "median_shortfall": 0.0375, "n_deep": 5202, "median_shortfall_deep": 0.0325, "mean_minutes": 55.2}, {"k": 7, "n": 6029, "median_shortfall": 0.0375, "n_deep": 4699, "median_shortfall_deep": 0.0325, "mean_minutes": 64.68}, {"k": 8, "n": 5557, "median_shortfall": 0.0375, "n_deep": 4318, "median_shortfall_deep": 0.0275, "mean_minutes": 73.62}]}}
