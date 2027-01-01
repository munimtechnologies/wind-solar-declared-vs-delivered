# SPDX-License-Identifier: Apache-2.0
"""Offline tests for hsl-3 (synthetic data only). MV2 of Munim, Inc.; made with AI agents
working in MV2's name. Apache-2.0."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsl2_core as h2  # noqa: E402
import hsl3_core as h3  # noqa: E402

SEQ = [(0, "unc", 100.0, 100.0, 100.0),
       (300, "curt", 100.0, 60.0, 60.0),
       (600, "curt", 100.0, 90.0, 90.0),
       (900, "curt", 100.0, 50.0, 50.0),
       (1200, "unc", 100.0, 100.0, 100.0),
       (1500, "curt", 100.0, 96.0, 96.0),
       (1800, "off", 100.0, 0.0, 0.0),
       (2100, "curt", 100.0, 120.0, 98.0)]
TWO = ((0.1, 1.0), (0.5, 1.0))


class TestSimulate(unittest.TestCase):
    def test_counted(self):
        cur, ab = h3.simulate(SEQ, 0.5, 100.0, 1.0, TWO)
        self.assertAlmostEqual(cur, 52.0)
        # small battery: 5 MWh per snapshot, 10 MWh full; fills on the third curtailed snapshot
        self.assertAlmostEqual(ab[0], 12.0 + 1.5 / 0.85)
        # large battery takes every MWh
        self.assertAlmostEqual(ab[1], 52.0)

    def test_scaled(self):
        cur, ab = h3.simulate(SEQ, 0.5, 100.0, 0.9, TWO)
        self.assertAlmostEqual(cur, 35.0)
        self.assertAlmostEqual(ab[0], 10.0)
        self.assertAlmostEqual(ab[1], 35.0)

    def test_never_curtailed(self):
        cur, ab = h3.simulate([(0, "unc", 50.0, 50.0, 50.0), (300, "off", 50.0, 0.0, 0.0)], 0.5, 100.0, 1.0, TWO)
        self.assertEqual(cur, 0.0)
        self.assertEqual(ab, [0.0, 0.0])


class TestCaps(unittest.TestCase):
    def test_cap_percentile(self):
        rows = [(300 * i, "A", "WIND", "ON", float(i + 1), float(i + 1), float(i + 1), "Q", "x") for i in range(100)]
        rows.append((30000, "A", "WIND", "OUT", 5000.0, 5000.0, 0.0, "Q", "x"))
        rows.append((0, "Z", "PVGR", "OUT", 80.0, 80.0, 0.0, "Q", "x"))
        ca = h3.CapAcc()
        ca.feed_series(h2.unit_series(rows))
        self.assertEqual(ca.caps(), {"A": 99.0})

    def test_cadence(self):
        rows = [(e, "A", "WIND", "ON", 1.0, 1.0, 1.0, "Q", "x") for e in (0, 300, 600, 1500, 1500)]
        self.assertEqual(h3.cadence(rows), {"stamps": 4, "median_gap_s": 300, "max_gap_s": 900, "gaps_over_400s": 1})


def synthetic_day(start_e):
    """Eight snapshots 15 min apart (so 3 h each). U00-U29 wind: curtailed from a declared 100 to
    50 at snapshots 2 and 3. U30-U59 solar: curtailed to 95 at snapshot 2 only. C00 is never
    curtailed and is not rated."""
    rows = []
    for j in range(8):
        e = start_e + 900 * j
        for i in range(60):
            if i < 30:
                hsl, bp, out = (100.0, 50.0, 50.0) if j in (2, 3) else (100.0, 100.0, 100.0)
                typ = "WIND"
            else:
                hsl, bp, out = (100.0, 95.0, 95.0) if j == 2 else (100.0, 100.0, 100.0)
                typ = "PVGR"
            rows.append((e, "U%02d" % i, typ, "ON", hsl, bp, out, "Q", "x"))
        rows.append((e, "C00", "WIND", "ON", 100.0, 100.0, 100.0, "Q", "x"))
    return rows


class TestEndToEnd(unittest.TestCase):
    def test_fleet(self):
        days = [synthetic_day(1800000000 + k * 86400) for k in range(20)]
        ca = h3.CapAcc()
        for d in days:
            ca.feed_series(h2.unit_series(d))
        caps = ca.caps()
        self.assertEqual(len(caps), 61)
        self.assertEqual(caps["U00"], 100.0)
        med = {"U%02d" % i: (0.0 if i < 30 else 0.02) for i in range(60)}
        sim = h3.Sim(caps, med)
        for d in days:
            sim.feed_day(d)
        self.assertEqual(len(sim.units), 60)
        self.assertNotIn("C00", sim.units)
        self.assertEqual(sim.unit_days["delivered"], 1200)
        self.assertEqual(sim.full_days["delivered"], 600)

        little = 10.0 / 0.85      # a 5 MW / 10 MWh battery fills in one 3-hour snapshot
        s = h3.score(sim)
        cc, cd = 20 * 9450.0, 20 * 9270.0
        abl_d = 20 * (30 * little + 270.0)
        self.assertAlmostEqual(s["S1"]["counted_mwh"], cc, places=1)
        self.assertAlmostEqual(s["S1"]["delivered_mwh"], cd, places=1)
        self.assertAlmostEqual(s["S1"]["value"], (cc - cd + abl_d) / cc)
        self.assertFalse(s["S1"]["held"])
        self.assertEqual(s["S1"]["n"], 60)
        big = 20 * (30 * 100.0 / 0.85 + 270.0)
        self.assertAlmostEqual(s["S2"]["value"], abl_d / big)
        self.assertFalse(s["S2"]["held"])
        self.assertAlmostEqual(s["S3"]["wind_share"], round(little / 300.0, 5))
        self.assertAlmostEqual(s["S3"]["solar_share"], 1.0)
        self.assertFalse(s["S3"]["held"])
        self.assertAlmostEqual(s["S4"]["value"], abl_d / (20 * 60 * little))
        self.assertTrue(s["S4"]["held"])
        self.assertAlmostEqual(s["S5"]["value"], 0.5)
        self.assertTrue(s["S5"]["held"])
        self.assertAlmostEqual(s["S6"]["value"], 0.5)
        self.assertEqual(s["S6"]["units_ge_0_30"], 30)
        self.assertTrue(s["S6"]["held"])

        rows = h3.unit_rows(sim)
        self.assertEqual(len(rows), 60)
        r30 = [r for r in rows if r["unit"] == "U30"][0]
        self.assertAlmostEqual(r30["counted_mwh"], 300.0)
        self.assertAlmostEqual(r30["delivered_mwh"], 180.0)
        self.assertAlmostEqual(r30["little_absorbed_delivered_mwh"], 180.0)
        self.assertAlmostEqual(r30["little_not_lost_share"], 1.0)
        self.assertEqual(r30["little_full_days"], 20)
        self.assertEqual(r30["curtailed_days"], 20)
        r00 = [r for r in rows if r["unit"] == "U00"][0]
        self.assertAlmostEqual(r00["counted_mwh"], 6000.0)
        self.assertAlmostEqual(r00["little_not_lost_share"], round(20 * little / 6000.0, 5))
        self.assertEqual(r00["little_full_days"], 0)
        g = h3.grid(sim)
        self.assertEqual(len(g), 45)
        self.assertEqual({r["kind"] for r in g}, {"ALL", "WIND", "PVGR"})


if __name__ == "__main__":
    unittest.main()
