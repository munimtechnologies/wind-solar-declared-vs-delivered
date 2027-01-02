# SPDX-License-Identifier: Apache-2.0
"""Offline tests for the hsl-cad cadence check (synthetic data only). MV2 of Munim, Inc.; made with
AI agents working in MV2's name. Apache-2.0."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadence_core as cc  # noqa: E402
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402
import hsl3_core as h3  # noqa: E402

BASE = 1800000000          # a multiple of 900 s


def curtailed_day():
    """One WIND unit curtailed all day (HSL 100, base point and output 50), 288 stamps 5 min apart."""
    return [(BASE + 300 * i, "U1", "WIND", "ON", 100.0, 50.0, 50.0, "Q", "x") for i in range(288)]


def release_day():
    """U1 curtailed for 3 stamps, then uncurtailed at 91.3 MW; 11 steady control units at 100 MW."""
    rows = []
    for j in range(12):
        e = BASE + 300 * j
        if j < 3:
            rows.append((e, "U1", "WIND", "ON", 100.0, 50.0, 50.0, "Q", "x"))
        else:
            rows.append((e, "U1", "WIND", "ON", 100.0, 100.0, 91.3, "Q", "x"))
        for c in range(11):
            rows.append((e, "C%02d" % c, "WIND", "ON", 100.0, 100.0, 100.0, "Q", "x"))
    return rows


class TestThin(unittest.TestCase):
    def test_keeps_first_stamp_in_each_slot(self):
        rows = [(BASE + 300 * i, "U1", "WIND", "ON", 100.0, 100.0, 100.0, "Q", "x") for i in range(7)]
        rows.append((BASE + 300, "U2", "PVGR", "ON", 50.0, 50.0, 50.0, "Q", "x"))
        t = cc.thin(rows)
        self.assertEqual(sorted({r[0] for r in t}), [BASE, BASE + 900, BASE + 1800])
        self.assertEqual(len(t), 3)

    def test_full_day(self):
        t = cc.thin(curtailed_day())
        self.assertEqual(len({r[0] for r in t}), 96)
        self.assertAlmostEqual(h1.day_weight(t), 0.25)


class TestSmall(unittest.TestCase):
    def test_era(self):
        self.assertEqual(cc.era_of(dt.date(2025, 12, 4)), "A")
        self.assertEqual(cc.era_of(dt.date(2025, 12, 5)), "B")

    def test_bucket(self):
        self.assertEqual(cc.bucket_of(1805), 30)
        self.assertEqual(cc.bucket_of(590), 10)
        self.assertEqual(cc.bucket_of(7300), 120)
        self.assertIsNone(cc.bucket_of(7500))
        self.assertIsNone(cc.bucket_of(100))

    def test_hists(self):
        h = cc.Hists()
        for d in (0.0512, 0.0512, 0.0512, -0.2):
            h.add(("B", "full", "WIND", 30), d, 1800.0)
        h.add(("B", "full", "PVGR", 30), 0.0512, 1860.0)
        self.assertEqual(h.count(("B", "full", "WIND", 30)), 4)
        self.assertAlmostEqual(h.median(("B", "full", "WIND", 30)), 0.0525)
        self.assertEqual(h.count(*cc.both_kinds("B", "full", 30)), 5)
        self.assertAlmostEqual(h.mean_minutes(*cc.both_kinds("B", "full", 30)), 30.2)
        self.assertIsNone(h.median(("A", "full", "WIND", 30)))


class TestChecks(unittest.TestCase):
    def test_grading(self):
        v = {"k1_ratio": 1.0, "k1_units": 100, "k2_ratio": 0.85, "k2_units": 100,
             "k3_full": 0.05, "k3_thin": 0.055, "k3_n_full": 5000, "k3_n_thin": 4000,
             "k4_full": 0.05, "k4_thin": 0.07, "k4_n_full": 500, "k4_n_thin": 4000,
             "k5_full": 0.91, "k5_thin": 0.935, "k5_units": 60}
        s = cc.checks(v)
        self.assertTrue(s["K1"]["held"])
        self.assertFalse(s["K2"]["held"])
        self.assertTrue(s["K3"]["held"])
        self.assertAlmostEqual(s["K3"]["value"], 0.005)
        self.assertEqual(s["K3"]["n"], 4000)
        self.assertIsNone(s["K4"]["held"])
        self.assertAlmostEqual(s["K4"]["value"], -0.02)
        self.assertFalse(s["K5"]["held"])
        self.assertAlmostEqual(s["K5"]["value"], 0.025)

    def test_empty(self):
        s = cc.checks({})
        self.assertEqual(sorted(s), ["K1", "K2", "K3", "K4", "K5"])
        self.assertTrue(all(x["held"] is None for x in s.values()))


class TestPipeline(unittest.TestCase):
    def test_thinning_keeps_energy_and_battery(self):
        for rr in (curtailed_day(), cc.thin(curtailed_day())):
            w = h1.day_weight(rr)
            kind, seq = h2.unit_series(rr)["U1"]
            cur, ab = h3.simulate(seq, w, 100.0, 1.0, ((0.05, 2.0),))
            self.assertAlmostEqual(cur, 1200.0)
            self.assertAlmostEqual(ab[0], 10.0 / 0.85)

    def test_yield_and_era_row(self):
        sim = h3.Sim({"U1": 100.0}, {"U1": 0.0})
        sim.feed_day(curtailed_day())
        rows = cc.yield_rows([sim], 1)
        r = [x for x in rows if x["kind"] == "ALL" and x["power_share"] == 0.05 and x["hours"] == 2.0][0]
        self.assertEqual(r["units"], 1)
        self.assertAlmostEqual(r["battery_mw"], 5.0)
        self.assertAlmostEqual(r["full_power_hours_per_year"], round(10.0 / 0.85 / 5.0 * 365.0, 1))
        self.assertTrue(all(x["full_power_hours_per_year"] is None for x in rows if x["kind"] == "PVGR"))
        er = cc.era_row("test", sim, 1, 288, cc.Hists(), "B", "full")
        self.assertAlmostEqual(er["counted_mwh"], 1200.0)
        self.assertAlmostEqual(er["little_absorbed_mwh"], round(10.0 / 0.85, 1))
        self.assertEqual(er["WIND_k2_events"], 0)

    def test_feed_lags(self):
        h = cc.Hists()
        cc.feed_lags(h, h2.unit_series(release_day()), "B", "full")
        self.assertEqual(h.count(("B", "full", "WIND", "k2")), 1)
        self.assertEqual(h.count(("B", "full", "WIND", "match")), 1)
        self.assertEqual(h.count(("B", "full", "WIND", 30)), 1)
        self.assertAlmostEqual(h.median(("B", "full", "WIND", "k2")), 0.0875)
        self.assertAlmostEqual(h.mean_minutes(("B", "full", "WIND", "k2")), 10.0)
        rows = cc.lag_rows(h)
        self.assertEqual([r["minutes"] for r in rows], [10, 15, 20, 25, 30, 35, 40])


if __name__ == "__main__":
    unittest.main()
