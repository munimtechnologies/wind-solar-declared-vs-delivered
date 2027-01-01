# SPDX-License-Identifier: Apache-2.0
"""Offline tests for hsl-2 (synthetic data only). MV2 of Munim, Inc.; made with AI agents
working in MV2's name. Apache-2.0."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402

E0 = h1.SPLIT_E - 50000


def small_day(n_ctrl):
    """Eight snapshots 15 min apart. Controls: always uncurtailed, HSL 100, output 80 for the first
    four snapshots and 88 afterwards (the fleet rises 10%). Unit X: steady at 50, curtailed to 40
    while declaring 100, released, then delivers 66."""
    x = [(100.0, 100.0, 50.0), (100.0, 100.0, 50.0), (100.0, 40.0, 40.0), (100.0, 40.0, 40.0),
         (60.0, 60.0, 45.0), (66.0, 66.0, 66.0), (66.0, 66.0, 66.0), (66.0, 66.0, 66.0)]
    rows = []
    for j in range(8):
        e = E0 + 900 * j
        for i in range(n_ctrl):
            rows.append((e, "C%02d" % i, "WIND", "ON", 100.0, 100.0, 80.0 if j <= 3 else 88.0, "Q", "x"))
        hsl, bp, out = x[j]
        rows.append((e, "X", "WIND", "ON", hsl, bp, out, "Q", "x"))
    return rows


class TestStates(unittest.TestCase):
    def test_state_of(self):
        self.assertEqual(h2.state_of("ON", 100.0, 100.0, 90.0), "unc")
        self.assertEqual(h2.state_of("ON", 100.0, 98.0, 90.0), "curt")
        self.assertEqual(h2.state_of("ON", 100.0, 98.5, 90.0), "unc")
        self.assertEqual(h2.state_of("OUT", 100.0, 100.0, 90.0), "off")
        self.assertEqual(h2.state_of("ON", None, 100.0, 90.0), "off")

    def test_series_dedup_and_steady(self):
        rows = small_day(1)
        rows.append((E0, "X", "WIND", "ON", 999.0, 999.0, 999.0, "Q", "x"))   # repeated time stamp
        s = h2.unit_series(rows)
        kind, seq = s["X"]
        self.assertEqual(kind, "WIND")
        self.assertEqual(len(seq), 8)
        self.assertEqual(seq[0][2], 100.0)
        self.assertEqual(seq[2][4], 40.0)
        self.assertEqual([t[1] for t in seq], ["unc", "unc", "curt", "curt", "unc", "unc", "unc", "unc"])
        self.assertEqual(h2.steady_flags(seq), [False, True, False, False, False, True, True, True])


class TestEvents(unittest.TestCase):
    def test_release_onset_placebo(self):
        events, skipped = h2.day_events(h2.unit_series(small_day(12)))
        self.assertEqual(skipped, {"off": 0, "on": 0, "pl": 0})
        x = {}
        for res, kind, which, e, d in events:
            if res == "X":
                x.setdefault(which, []).append((e, d))
        self.assertEqual(sorted(x), ["off", "on", "pl"])
        self.assertEqual(len(x["off"]), 1)
        self.assertEqual(len(x["on"]), 1)
        self.assertEqual(len(x["pl"]), 1)
        # release: declared 100 at snapshot 3, fleet x1.1, delivered 66 at snapshot 5
        self.assertEqual(x["off"][0][0], E0 + 2700)
        self.assertAlmostEqual(x["off"][0][1], 1.0 - 66.0 / 110.0)
        # onset: delivered 50 at snapshot 1, fleet flat, declared 100 at snapshot 3
        self.assertEqual(x["on"][0][0], E0 + 2700)
        self.assertAlmostEqual(x["on"][0][1], 0.5)
        # placebo: snapshots 5-7, X itself left out of the control
        self.assertEqual(x["pl"][0][0], E0 + 4500)
        self.assertAlmostEqual(x["pl"][0][1], 0.0)
        pl = sorted(round(d, 6) for res, kind, which, e, d in events if which == "pl" and res != "X")
        self.assertEqual(len(pl), 60)
        self.assertEqual(pl.count(0.12), 24)
        self.assertEqual(pl.count(0.2), 36)
        self.assertEqual(len(events), 63)

    def test_too_few_controls(self):
        events, skipped = h2.day_events(h2.unit_series(small_day(5)))
        self.assertEqual(events, [])
        self.assertEqual(skipped, {"off": 1, "on": 1, "pl": 26})

    def test_release_lags(self):
        lags = h2.release_lags(h2.unit_series(small_day(12)))
        self.assertEqual([(kd, k, s, dp) for kd, k, s, d, dp in lags],
                         [("WIND", 2, 1800, True), ("WIND", 3, 2700, True), ("WIND", 4, 3600, True)])
        for kd, k, s, d, dp in lags:
            self.assertAlmostEqual(d, 1.0 - 66.0 / 110.0)
        self.assertEqual(h2.release_lags(h2.unit_series(small_day(5))), [])


def synthetic_day(start_e):
    """96 snapshots. 20 wind and 20 solar controls deliver their HSL throughout. 60 event units
    (U00-U49 wind, U50-U59 solar) are curtailed to 50 of a declared 100 for two snapshots in every
    eight; uncurtailed they deliver 100 (1 - g), g = 0.2013 for U00-U09 and 0 for the rest."""
    rows = []
    for j in range(96):
        e = start_e + 900 * j
        for i in range(20):
            rows.append((e, "C%02d" % i, "WIND", "ON", 100.0, 100.0, 100.0, "Q", "x"))
            rows.append((e, "S%02d" % i, "PVGR", "ON", 100.0, 100.0, 100.0, "Q", "x"))
        for i in range(60):
            g = 0.2013 if i < 10 else 0.0
            if j % 8 in (0, 1):
                hsl, bp, out = 100.0, 50.0, 50.0
            else:
                hsl = bp = out = 100.0 * (1.0 - g)
            rows.append((e, "U%02d" % i, "WIND" if i < 50 else "PVGR", "ON", hsl, bp, out, "Q", "x"))
    return rows


class TestEndToEnd(unittest.TestCase):
    def test_fleet(self):
        days = []
        for base in (h1.SPLIT_E - 20 * 86400, h1.SPLIT_E + 20 * 86400):
            for k in range(5):
                days.append(synthetic_day(base + k * 86400))
        acc = h2.Acc()
        for d in days:
            acc.feed_day(d)
        self.assertEqual(acc.days, 10)
        self.assertEqual(acc.skipped, {"off": 0, "on": 0, "pl": 0})
        rows, med = h2.unit_stats(acc)
        self.assertEqual(len(rows), 100)
        self.assertEqual(len(med), 60)
        r0 = [r for r in rows if r["unit"] == "U00"][0]
        r59 = [r for r in rows if r["unit"] == "U59"][0]
        c0 = [r for r in rows if r["unit"] == "C00"][0]
        self.assertEqual((r0["n_release_H1"], r0["n_release_H2"]), (60, 60))
        self.assertEqual((r0["n_onset_H1"], r0["n_onset_H2"]), (55, 55))
        self.assertEqual(r0["n_curtailed"], 240)
        self.assertAlmostEqual(r0["hsl_minus_output_mwh_curtailed"], 3000.0)
        self.assertEqual(r0["median_release_shortfall"], 0.2025)
        self.assertEqual(r0["median_onset_shortfall"], 0.2025)
        self.assertEqual(r59["kind"], "PVGR")
        self.assertEqual(r59["median_release_shortfall"], 0.0025)
        self.assertFalse(c0["rated"])
        self.assertIsNone(c0["median_release_shortfall"])
        for d in days:
            acc.adjust_day(d, med)
        h2.add_adjusted(rows, acc)
        self.assertAlmostEqual(r0["curtailed_mwh_adjusted"], 1785.0)
        self.assertAlmostEqual(r59["curtailed_mwh_adjusted"], 2985.0)
        self.assertIsNone(c0["curtailed_mwh_adjusted"])
        s = h2.score(acc, rows)
        self.assertEqual(s["R1"]["n"], 7200)
        self.assertEqual(s["R1"]["value"], 0.0025)
        self.assertFalse(s["R1"]["held"])
        self.assertAlmostEqual(s["R2"]["value"], 10 / 60.0)
        self.assertTrue(s["R2"]["held"])
        self.assertAlmostEqual(s["R3"]["value"], 1.0)
        self.assertTrue(s["R3"]["held"])
        self.assertEqual(s["R4"]["n"], 60)
        self.assertAlmostEqual(s["R4"]["value"], 1.0)
        self.assertTrue(s["R4"]["held"])
        self.assertAlmostEqual(s["R5"]["value"], 167100.0 / 180000.0, places=5)
        self.assertFalse(s["R5"]["held"])
        self.assertAlmostEqual(s["R5"]["rated_share_of_all_curtailed_mwh"], 1.0)
        self.assertEqual((s["R6"]["wind_events"], s["R6"]["solar_events"]), (6000, 1200))
        self.assertEqual(s["R6"]["value"], 0.0)
        self.assertFalse(s["R6"]["held"])
        b, nb = h1.brier(s)
        self.assertEqual(nb, 6)
        rep = h2.reported(acc, rows)
        self.assertEqual(rep["snapshots_per_day"], 96.0)
        self.assertEqual(rep["WIND"]["rated_units"], 50)
        self.assertEqual(rep["PVGR"]["rated_units"], 10)
        self.assertEqual(rep["WIND"]["units_shortfall_ge_0.10"], 10)
        self.assertEqual(rep["WIND"]["placebo_median_shortfall"], 0.0025)
        self.assertEqual(rep["PVGR"]["release_events"], 1200)
        lp = rep["WIND"]["release_lag_profile"]
        self.assertEqual([p["k"] for p in lp], [2, 3, 4, 5, 6, 7, 8])
        self.assertEqual([p["n"] for p in lp], [6000, 6000, 6000, 6000, 6000, 0, 0])
        self.assertEqual(lp[0]["n_deep"], 6000)
        self.assertEqual(lp[0]["median_shortfall"], 0.0025)
        self.assertEqual(lp[0]["median_shortfall_deep"], 0.0025)
        self.assertEqual(lp[0]["mean_minutes"], 30.0)
        self.assertEqual(lp[4]["mean_minutes"], 90.0)
        self.assertIsNone(lp[5]["median_shortfall"])
        self.assertIsNone(lp[5]["mean_minutes"])
        self.assertEqual(rep["PVGR"]["release_lag_profile"][0]["n"], 1200)


if __name__ == "__main__":
    unittest.main()
