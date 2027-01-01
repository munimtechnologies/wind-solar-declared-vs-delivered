# SPDX-License-Identifier: Apache-2.0
"""Offline tests for hsl-1 (synthetic data only). MV2 of Munim, Inc.; made with AI agents
working in MV2's name. Apache-2.0."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsl1_core as h  # noqa: E402

UTC = dt.timezone.utc

HEADER = ('"SCED Time Stamp","Repeated Hour Flag","QSE","DME","Resource Name","Resource Type",'
          '"HSL","Base Point","Telemetered Net Output ","Telemetered Resource Status"\n')
ROWS = [
    '"10/27/2026 00:00:13","N","QA","D1","AAA_CC1_1","CCGT90","500","400","398","ON"\n',
    '"10/27/2026 00:00:13","N","QB","D2","WND_UNIT1","WIND","150.5","150.5","149","ON"\n',
    '"10/27/2026 00:15:13","N","QB","D2","SOL_UNIT1","PVGR","0","0","0","OUT"\n',
]


class TestBins(unittest.TestCase):
    def test_index_and_median(self):
        self.assertEqual(h.bin_index(0.0), 200)
        self.assertEqual(h.bin_index(5.0), h.NBINS - 1)
        self.assertEqual(h.bin_index(-3.0), 0)
        hist = [0] * h.NBINS
        for r in (0.0, 0.0, 0.2013):
            hist[h.bin_index(r)] += 1
        self.assertEqual(h.hist_median(hist), 0.0025)
        self.assertIsNone(h.hist_median([0] * h.NBINS))

    def test_kinds(self):
        self.assertEqual(h.irr_kind("WIND"), "WIND")
        self.assertEqual(h.irr_kind("pvgr"), "PVGR")
        self.assertIsNone(h.irr_kind("SCGT90"))
        self.assertTrue(h.is_online("ON"))
        self.assertFalse(h.is_online("ONTEST"))
        self.assertFalse(h.is_online("OUT"))


class TestParse(unittest.TestCase):
    def test_rows(self):
        got = list(h.iter_irr_rows([HEADER] + ROWS))
        self.assertEqual(len(got), 2)
        e = int(dt.datetime(2026, 10, 27, 5, 0, 13, tzinfo=UTC).timestamp())
        self.assertEqual(got[0], (e, "WND_UNIT1", "WIND", "ON", 150.5, 150.5, 149.0, "QB", "10/27/2026"))
        self.assertEqual(got[1][2], "PVGR")
        self.assertEqual(got[1][3], "OUT")

    def test_qse_optional(self):
        hdr = HEADER.replace('"QSE",', '"QSEX",')
        got = list(h.iter_irr_rows([hdr] + ROWS))
        self.assertEqual(got[0][7], "")

    def test_base_point_required(self):
        hdr = HEADER.replace('"Base Point"', '"Base Pt"')
        with self.assertRaises(ValueError):
            list(h.iter_irr_rows([hdr] + ROWS))


class TestObserve(unittest.TestCase):
    def test_sequence(self):
        u = h.Unit("A", "WIND")
        e0 = h.SPLIT_E - 9000
        seq = [  # (dt, status, hsl, bp, out)
            (0, "ON", 100.0, 100.0, 100.0),      # no previous snapshot -> settling
            (900, "ON", 100.0, 100.0, 90.0),     # uncurtailed, gap 10
            (1800, "ON", 100.0, 90.0, 99.0),     # curtailed; output 99 > 90 + 5 -> overgen
            (2700, "ON", 100.0, 100.0, 100.0),   # 900 s after curtailment -> settling
            (3600, "ON", 100.0, 100.0, 100.0),   # uncurtailed
            (6600, "ON", 100.0, 100.0, 100.0),   # 3000 s gap -> settling
            (7500, "OUT", 0.0, 0.0, 0.0),        # off
            (8400, "ON", 100.0, 100.0, 100.0),   # previous was off -> settling
        ]
        got = [h.observe(u, e0 + d, st, a, b, c, 0.25, "Q1")[0] for d, st, a, b, c in seq]
        self.assertEqual(got, ["settling", "unc", "curt", "settling", "unc", "settling", "off", "settling"])
        self.assertEqual(u.n_unc, [2, 0])
        self.assertEqual(u.n_curt, 1)
        self.assertEqual(u.n_settling, 4)
        self.assertEqual(u.n_on, 7)
        self.assertEqual(u.overgen, 1)
        self.assertAlmostEqual(u.k_curt, 0.25)
        self.assertAlmostEqual(u.k_bp, 2.5)
        self.assertAlmostEqual(u.k_all, 2.75)
        self.assertAlmostEqual(u.exc[0], 2.5)
        self.assertAlmostEqual(u.prc, 2.5)
        self.assertEqual(u.qse(), "Q1")


class TestStats(unittest.TestCase):
    def test_ranks_spearman(self):
        self.assertEqual(h.ranks([10, 20, 20, 30]), [1.0, 2.5, 2.5, 4.0])
        self.assertAlmostEqual(h.spearman([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(h.spearman([1, 1, 1], [1, 2, 3]))

    def test_perm(self):
        vals = [0.0] * 5 + [1.0] * 5 + [2.0] * 5
        grp = ["A"] * 5 + ["B"] * 5 + ["C"] * 5
        obs, null, p = h.perm_test(vals, grp, ["W"] * 15, 200, 1)
        self.assertAlmostEqual(obs, 10.0)
        self.assertLess(p, 0.01)
        obs, null, p = h.perm_test([1.0] * 6, ["A", "A", "B", "B", "C", "C"], ["W"] * 6, 50, 1)
        self.assertEqual(p, 1.0)


def synthetic_day(start_e, n_units=60, high=10):
    rows = []
    for j in range(96):
        e = start_e + 900 * j
        for i in range(n_units):
            g = 0.2013 if i < high else 0.0
            if j % 8 == 0:
                hsl, bp, out = 100.0, 50.0, 50.0
            else:
                hsl, bp, out = 100.0, 100.0, 100.0 * (1.0 - g)
            rows.append((e, "U%02d" % i, "WIND", "ON", hsl, bp, out, "Q%d" % (i % 4), "x"))
    return rows


class TestEndToEnd(unittest.TestCase):
    def test_fleet(self):
        days = []
        for base in (h.SPLIT_E - 10 * 86400, h.SPLIT_E + 10 * 86400):
            for k in range(3):
                days.append(synthetic_day(base + k * 86400))
        self.assertAlmostEqual(h.day_weight(days[0]), 0.25)
        f = h.Fleet()
        for d in days:
            f.feed_day(d)
        rows, med = h.unit_stats(f)
        self.assertEqual(len(med), 60)
        r0 = [r for r in rows if r["unit"] == "U00"][0]
        r59 = [r for r in rows if r["unit"] == "U59"][0]
        self.assertEqual((r0["n_uncurtailed_H1"], r0["n_uncurtailed_H2"]), (216, 216))
        self.assertEqual(r0["n_curtailed"], 72)
        self.assertEqual(r0["median_gap_ratio"], 0.2025)
        self.assertEqual(r59["median_gap_ratio"], 0.0025)
        for d in days:
            f.adjust_day(d, med)
        h.add_adjusted(rows, f)
        s = h.score(f, rows, n_perm=50)
        self.assertEqual(s["H1"]["value"], 0.0025)
        self.assertTrue(s["H1"]["held"])
        self.assertAlmostEqual(s["H2"]["value"], 10 / 60.0)
        self.assertTrue(s["H2"]["held"])
        self.assertAlmostEqual(s["H3"]["value"], 1.0)
        self.assertTrue(s["H3"]["held"])
        self.assertAlmostEqual(s["H4"]["value"], 0.6)
        self.assertTrue(s["H4"]["held"])
        self.assertAlmostEqual(s["H5"]["value"], 50130.0 / 54000.0, places=5)
        self.assertFalse(s["H5"]["held"])
        self.assertAlmostEqual(s["H6"]["value"], 79363.8 / 54000.0, places=4)
        self.assertTrue(s["H6"]["held"])
        self.assertEqual(s["H7"]["qses"], 4)
        self.assertEqual(s["H7"]["n"], 60)
        self.assertIsNotNone(s["H7"]["held"])
        b, nb = h.brier(s)
        self.assertEqual(nb, 7)
        rep = h.reported(f, rows)
        self.assertEqual(rep["WIND"]["rated_units"], 60)
        self.assertEqual(rep["PVGR"]["rated_units"], 0)
        self.assertEqual(len(h.qse_table(rows)), 4)


if __name__ == "__main__":
    unittest.main()
