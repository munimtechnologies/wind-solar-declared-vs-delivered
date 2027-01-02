# SPDX-License-Identifier: Apache-2.0
"""hsl-cad core: do the hsl-1/2/3 results depend on how often ERCOT's disclosure sampled SCED?

The hsl-3 job's cadence table (data/hsl3-v1/hsl3_cadence.csv) showed that the 60-Day SCED
Disclosure rows for the fixed sample have 96 time stamps a day, 15 minutes apart, on every sampled
day up to 2025-12-04 (era A, 137 days), and about 291 a day, 5 minutes apart, on every sampled day
from 2025-12-09 (era B, 66 days), i.e. from ERCOT's RTC+B go-live on 2025-12-05. The mean of 159.4
a day is the mix of the two.

This module asks whether that matters:
- thin(): an era-B day reduced to the first time stamp in each 15-minute slot, which mimics era A;
- lag buckets: hsl-2's release shortfall by minutes after the last curtailed snapshot, so both
  eras can be compared at the same elapsed time;
- checks(): the five checks of docs/cadence-plan.md (Pre-registration id: hsl-cad).

Everything else (snapshot states, events, shortfalls, battery simulation) is the published hsl-1,
hsl-2 and hsl-3 code, unchanged. Standard library only. MV2 of Munim, Inc. (mv2@munimtech.com).
Made with AI agents working in MV2's name. Apache-2.0.
"""
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import fetch_deps  # noqa: E402

fetch_deps.ensure()
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402
import hsl3_core as h3  # noqa: E402

ERA_SPLIT_DAY = dt.date(2025, 12, 5)   # ERCOT RTC+B go-live
SLOT_S = 900                          # era A spacing: one SCED run per 15 minutes
BUCKET_S = 300                        # lag buckets: minutes after C rounded to the nearest 5
BUCKET_MAX_MIN = 120
MATCH_LO_S, MATCH_HI_S = 1650, 1950   # "about 30 minutes after C"
MIN_EVENTS = 1000
MIN_UNITS = 50

P_STATED = {"K1": 0.85, "K2": 0.70, "K3": 0.60, "K4": 0.40, "K5": 0.50}


def era_of(day):
    return "A" if day < ERA_SPLIT_DAY else "B"


def thin(rows, slot_s=SLOT_S):
    """Keep only the rows of the first time stamp in each slot_s-second slot of the day."""
    first = {}
    for r in rows:
        s = r[0] // slot_s
        e = first.get(s)
        if e is None or r[0] < e:
            first[s] = r[0]
    keep = set(first.values())
    return [r for r in rows if r[0] in keep]


def bucket_of(secs):
    """Minutes after C, rounded to the nearest 5; None beyond BUCKET_MAX_MIN or at 0."""
    b = int(secs / float(BUCKET_S) + 0.5) * 5
    return b if 0 < b <= BUCKET_MAX_MIN else None


class Hists(object):
    """Binned shortfall histograms (hsl-1 bins) with counts and mean seconds, by key."""

    def __init__(self):
        self.h = {}
        self.secs = {}

    def add(self, key, d, secs=0.0):
        hh = self.h.get(key)
        if hh is None:
            hh = self.h[key] = [0] * h1.NBINS
            self.secs[key] = 0.0
        hh[h1.bin_index(d)] += 1
        self.secs[key] += secs

    def hist(self, *keys):
        out = [0] * h1.NBINS
        for k in keys:
            if k in self.h:
                out = h1.add_hist(out, self.h[k])
        return out

    def count(self, *keys):
        return sum(self.hist(*keys))

    def median(self, *keys):
        return h1.hist_median(self.hist(*keys))

    def mean_minutes(self, *keys):
        n = self.count(*keys)
        s = sum(self.secs.get(k, 0.0) for k in keys)
        return round(s / n / 60.0, 2) if n else None


def feed_lags(hists, series, era, cadence):
    """hsl-2's release_lags for one day's series into hists, keyed
    (era, cadence, kind, tag) with tag a minute bucket, 'k2' (the graded event) or 'match'."""
    for kind, k, secs, d, deep in h2.release_lags(series):
        b = bucket_of(secs)
        if b is not None:
            hists.add((era, cadence, kind, b), d, secs)
        if k == 2:
            hists.add((era, cadence, kind, "k2"), d, secs)
        if MATCH_LO_S <= secs <= MATCH_HI_S:
            hists.add((era, cadence, kind, "match"), d, secs)


def both_kinds(era, cadence, tag):
    return tuple((era, cadence, kind, tag) for kind in h2.KINDS)


def adjusted_ratio(acc_counted, acc_adj, units):
    """Sum of adjusted over sum of counted curtailed MWh (hsl-2 pass 2), over `units`."""
    k = sum(acc_counted.units[u]["k_curt"] for u in units if u in acc_counted.units)
    ka = sum(acc_adj.k_adj.get(u, 0.0) for u in units)
    return (ka / k if k > 0 else None), k, ka


def checks(v):
    """Grade K1-K5 once from a dict of measured values (see docs/cadence-plan.md)."""
    g = h1.grade
    out = {}
    r1, n1 = v.get("k1_ratio"), v.get("k1_units", 0)
    out["K1"] = g(r1, None if r1 is None or n1 < MIN_UNITS else 0.98 <= r1 <= 1.02, P_STATED["K1"], n1)
    r2, n2 = v.get("k2_ratio"), v.get("k2_units", 0)
    out["K2"] = g(r2, None if r2 is None or n2 < MIN_UNITS else 0.90 <= r2 <= 1.10, P_STATED["K2"], n2)
    a, b = v.get("k3_full"), v.get("k3_thin")
    n3 = min(v.get("k3_n_full", 0), v.get("k3_n_thin", 0))
    d3 = round(b - a, 6) if a is not None and b is not None else None
    out["K3"] = g(d3, None if d3 is None or n3 < MIN_EVENTS else abs(d3) <= 0.01, P_STATED["K3"], n3,
                  full_median=a, thin_median=b)
    a, b = v.get("k4_full"), v.get("k4_thin")
    n4 = min(v.get("k4_n_full", 0), v.get("k4_n_thin", 0))
    d4 = round(a - b, 6) if a is not None and b is not None else None
    out["K4"] = g(d4, None if d4 is None or n4 < MIN_EVENTS else abs(d4) <= 0.01, P_STATED["K4"], n4,
                  full_k2_median=a, thin_k2_median=b)
    a, b, n5 = v.get("k5_full"), v.get("k5_thin"), v.get("k5_units", 0)
    d5 = round(b - a, 6) if a is not None and b is not None else None
    out["K5"] = g(d5, None if d5 is None or n5 < MIN_UNITS else abs(d5) <= 0.02, P_STATED["K5"], n5,
                  ratio_full=a, ratio_thin=b)
    return out


def yield_rows(sims, days):
    """Reported: MWh absorbed per MW of battery power per year (full-power hours a year) for every
    battery size, from the delivered-headroom simulation, over the units curtailed at least once."""
    rows = []
    configs = sims[0].configs
    for kind in (None, "WIND", "PVGR"):
        caps = {}
        ab = [0.0] * len(configs)
        for sim in sims:
            for res, u in sim.units.items():
                if kind is not None and u["kind"] != kind:
                    continue
                if u["cur"]["counted"] <= 0:
                    continue
                caps[res] = u["cap"]
                for j in range(len(configs)):
                    ab[j] += u["ab"]["delivered"][j]
        sumcap = sum(caps.values())
        for j, (f, hrs) in enumerate(configs):
            fph = ab[j] / (f * sumcap) * 365.0 / days if sumcap > 0 and days > 0 else None
            rows.append({"kind": kind or "ALL", "power_share": f, "hours": hrs, "units": len(caps),
                         "battery_mw": round(f * sumcap, 1), "absorbed_mwh": round(ab[j], 1),
                         "full_power_hours_per_year": round(fph, 1) if fph is not None else None})
    return rows


def era_row(label, sim, days, stamps, hists, era, cadence):
    nu, cur, ab = h3.totals(sim)
    li = sim.configs.index(h3.LITTLE)
    cc, cd = cur["counted"], cur["delivered"]
    r = {"set": label, "days": days, "mean_stamps_per_day": round(stamps / float(days), 1) if days else None,
         "units": nu, "counted_mwh": round(cc, 1), "delivered_mwh": round(cd, 1),
         "delivered_over_counted": round(cd / cc, 5) if cc > 0 else None,
         "little_absorbed_mwh": round(ab["delivered"][li], 1),
         "little_absorbed_share_of_counted": round(ab["delivered"][li] / cc, 5) if cc > 0 else None,
         "little_not_lost_share": round(h3.not_lost(cc, cd, ab["delivered"][li]), 5) if cc > 0 else None}
    for kind in h2.KINDS:
        key = (era, cadence, kind, "k2")
        r[kind + "_k2_events"] = hists.count(key)
        r[kind + "_k2_median_shortfall"] = hists.median(key)
        r[kind + "_k2_mean_minutes"] = hists.mean_minutes(key)
    return r


def lag_rows(hists):
    rows = []
    for era, cadence in (("A", "full"), ("B", "full"), ("B", "thin")):
        for kind in h2.KINDS:
            for b in range(5, BUCKET_MAX_MIN + 1, 5):
                key = (era, cadence, kind, b)
                n = hists.count(key)
                if n:
                    rows.append({"era": era, "cadence": cadence, "kind": kind, "minutes": b, "n": n,
                                 "median_shortfall": hists.median(key)})
    return rows
