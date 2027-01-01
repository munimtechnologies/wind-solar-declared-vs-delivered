# SPDX-License-Identifier: Apache-2.0
"""hsl-3 core: how much of Texas's counted wind and solar curtailment is not really lost once a
unit has even a little storage?

Counted curtailment is what public totals report: while a unit is curtailed, declared HSL minus
what it produced. hsl-2 measured (graded 2027-01-01) that units deliver less than their
curtailed HSL when the curtailment lifts; scaling each rated unit's HSL by (1 - m_u), its own
median release shortfall, gives "delivered" headroom. hsl-3 splits counted curtailment into:

- phantom: counted minus delivered headroom (declared, never deliverable);
- absorbed: delivered headroom that a small battery at the unit would have taken in while the
  unit was curtailed (to be sold later, when the unit is not curtailed);
- lost: the rest.

Battery model (fixed in docs/hsl3-plan.md, Pre-registration id: hsl-3): power P = f x cap_u,
energy P x h, round-trip efficiency 0.85 charged on the way in, empty at the start of every
sampled day. cap_u = the unit's 99th percentile declared HSL over the sample (1-MW bins, lower
edge). While curtailed the battery charges min(P, headroom) until full; while uncurtailed it
discharges up to P; off-line or invalid snapshots do nothing. Each snapshot lasts w = 24 h / the
day's number of SCED time stamps, as in hsl-1 and hsl-2.

Standard library only. MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in
MV2's name. Apache-2.0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402

FRACS = (0.02, 0.05, 0.10, 0.25, 0.50)   # battery power as a share of cap_u
HOURS = (1.0, 2.0, 4.0)                  # battery duration at full power
CONFIGS = tuple((f, h) for f in FRACS for h in HOURS)
LITTLE = (0.05, 2.0)                     # "a little storage": 5% of the unit's size, 2 hours
BIG = (0.50, 2.0)
ETA = 0.85
CAP_Q = 0.99
CAP_BIN_MW = 1.0
CAP_NBINS = 3000
FULL = 0.99                              # a unit-day is "fully absorbed" at >= 99% of its headroom
MIN_UNITS = 50
MIN_KIND_UNITS = 20
MIN_UNIT_DAYS = 1000
VERSIONS = ("counted", "delivered")

P_STATED = {"S1": 0.45, "S2": 0.50, "S3": 0.55, "S4": 0.50, "S5": 0.50, "S6": 0.40}


def cap_bin(hsl):
    i = int(hsl // CAP_BIN_MW)
    return min(max(i, 0), CAP_NBINS - 1)


class CapAcc(object):
    """Capacity proxy per unit: 99th percentile of the HSL declared in on-line, valid snapshots."""

    def __init__(self):
        self.h = {}

    def feed_series(self, series):
        """series from hsl2_core.unit_series (one day)."""
        for res, (kind, seq) in series.items():
            hh = self.h.get(res)
            for s in seq:
                if s[1] == "off":
                    continue
                if hh is None:
                    hh = self.h[res] = [0] * CAP_NBINS
                hh[cap_bin(s[2])] += 1

    def caps(self):
        out = {}
        for res in sorted(self.h):
            hh = self.h[res]
            n = sum(hh)
            c = 0
            for i, k in enumerate(hh):
                c += k
                if c >= CAP_Q * n:
                    if i > 0:
                        out[res] = i * CAP_BIN_MW
                    break
        return out


def simulate(seq, w, cap, scale, configs=CONFIGS):
    """One unit-day. seq: [(epoch, state, hsl, out, bp)] in time order (hsl2_core.unit_series);
    w: hours per snapshot; cap: MW; scale multiplies the declared HSL (1 for counted headroom,
    1 - m_u for delivered). Returns (headroom MWh while curtailed, [MWh absorbed per config])."""
    n = len(configs)
    start = None
    for i, s in enumerate(seq):
        if s[1] == "curt":
            start = i
            break
    if start is None:
        return 0.0, [0.0] * n
    pw = [f * cap * w for f, h in configs]      # MWh the battery can move in one snapshot
    ecap = [f * cap * h for f, h in configs]    # MWh it can hold
    soc = [0.0] * n
    ab = [0.0] * n
    cur = 0.0
    for s in seq[start:]:
        st = s[1]
        if st == "curt":
            head = (s[2] * scale - s[3]) * w
            if head <= 0:
                continue
            cur += head
            for j in range(n):
                c = head if head < pw[j] else pw[j]
                room = (ecap[j] - soc[j]) / ETA
                if room < c:
                    c = room
                if c > 0:
                    soc[j] += ETA * c
                    ab[j] += c
        elif st == "unc":
            for j in range(n):
                if soc[j] > 0:
                    d = pw[j] if pw[j] < soc[j] else soc[j]
                    soc[j] -= d
    return cur, ab


class Sim(object):
    """Pass over the sample for hsl-2's rated units (those with a median release shortfall)."""

    def __init__(self, caps, med, configs=CONFIGS):
        self.caps = caps
        self.med = med
        self.configs = configs
        self.li = configs.index(LITTLE) if LITTLE in configs else None
        self.units = {}
        self.unit_days = {v: 0 for v in VERSIONS}
        self.full_days = {v: 0 for v in VERSIONS}

    def feed_day(self, rows):
        w = h1.day_weight(rows)
        if w <= 0:
            return
        self.feed_series(h2.unit_series(rows), w)

    def feed_series(self, series, w):
        n = len(self.configs)
        for res in sorted(series):
            kind, seq = series[res]
            m = self.med.get(res)
            cap = self.caps.get(res)
            if m is None or not cap:
                continue
            u = self.units.get(res)
            if u is None:
                u = self.units[res] = {"kind": kind, "cap": cap, "m": m,
                                       "cur": {v: 0.0 for v in VERSIONS},
                                       "ab": {v: [0.0] * n for v in VERSIONS},
                                       "days": {v: 0 for v in VERSIONS}, "full": {v: 0 for v in VERSIONS}}
            for v, scale in (("counted", 1.0), ("delivered", 1.0 - m)):
                cur, ab = simulate(seq, w, cap, scale, self.configs)
                if cur <= 0:
                    continue
                u["cur"][v] += cur
                for j in range(n):
                    u["ab"][v][j] += ab[j]
                u["days"][v] += 1
                self.unit_days[v] += 1
                if self.li is not None and ab[self.li] >= FULL * cur:
                    u["full"][v] += 1
                    self.full_days[v] += 1


def totals(sim, kind=None):
    n = len(sim.configs)
    cur = {v: 0.0 for v in VERSIONS}
    ab = {v: [0.0] * n for v in VERSIONS}
    nu = 0
    for res in sorted(sim.units):
        u = sim.units[res]
        if kind is not None and u["kind"] != kind:
            continue
        if u["cur"]["counted"] <= 0:
            continue
        nu += 1
        for v in VERSIONS:
            cur[v] += u["cur"][v]
            for j in range(n):
                ab[v][j] += u["ab"][v][j]
    return nu, cur, ab


def not_lost(cc, cd, abl):
    """Share of counted curtailment that is phantom or absorbed: (cc - cd + absorbed) / cc."""
    return (cc - cd + abl) / cc if cc > 0 else None


def unit_rows(sim):
    li = sim.li
    rows = []
    for res in sorted(sim.units):
        u = sim.units[res]
        cc, cd = u["cur"]["counted"], u["cur"]["delivered"]
        r = {"unit": res, "kind": u["kind"], "cap_mw": u["cap"], "m_u": u["m"],
             "counted_mwh": round(cc, 2), "delivered_mwh": round(cd, 2),
             "curtailed_days": u["days"]["counted"],
             "little_absorbed_delivered_mwh": round(u["ab"]["delivered"][li], 2),
             "little_absorbed_counted_mwh": round(u["ab"]["counted"][li], 2),
             "little_not_lost_share": round(not_lost(cc, cd, u["ab"]["delivered"][li]), 5) if cc > 0 else None,
             "little_full_days": u["full"]["delivered"]}
        for j, (f, h) in enumerate(sim.configs):
            r["absorbed_delivered_mwh_f%g_h%g" % (f, h)] = round(u["ab"]["delivered"][j], 2)
        rows.append(r)
    return rows


def score(sim):
    """Grade S1-S6 once."""
    g = h1.grade
    li, bi = sim.configs.index(LITTLE), sim.configs.index(BIG)
    nu, cur, ab = totals(sim)
    cc, cd = cur["counted"], cur["delivered"]
    ud = sim.unit_days["delivered"]
    enough = nu >= MIN_UNITS and ud >= MIN_UNIT_DAYS
    out = {}

    n1 = not_lost(cc, cd, ab["delivered"][li])
    out["S1"] = g(n1, None if not enough or n1 is None else n1 >= 0.20, P_STATED["S1"], nu,
                  counted_mwh=round(cc, 1), delivered_mwh=round(cd, 1),
                  phantom_share=round((cc - cd) / cc, 5) if cc > 0 else None,
                  absorbed_share=round(ab["delivered"][li] / cc, 5) if cc > 0 else None)

    big = ab["delivered"][bi]
    r2 = ab["delivered"][li] / big if big > 0 else None
    out["S2"] = g(r2, None if not enough or r2 is None else r2 >= 0.25, P_STATED["S2"], nu,
                  little_mwh=round(ab["delivered"][li], 1), big_mwh=round(big, 1))

    nw, cw, aw = totals(sim, "WIND")
    ns, cs, as_ = totals(sim, "PVGR")
    sw = aw["delivered"][li] / cw["delivered"] if cw["delivered"] > 0 else None
    ss = as_["delivered"][li] / cs["delivered"] if cs["delivered"] > 0 else None
    if nw < MIN_KIND_UNITS or ns < MIN_KIND_UNITS or sw is None or ss is None:
        out["S3"] = g(None, None, P_STATED["S3"], min(nw, ns), wind_share=sw, solar_share=ss)
    else:
        diff = round(sw - ss, 6)
        out["S3"] = g(diff, diff > 0, P_STATED["S3"], min(nw, ns), wind_share=round(sw, 5),
                      solar_share=round(ss, 5), wind_units=nw, solar_units=ns)

    ac = ab["counted"][li]
    r4 = ab["delivered"][li] / ac if ac > 0 else None
    out["S4"] = g(r4, None if not enough or r4 is None else r4 <= 0.95, P_STATED["S4"], nu,
                  absorbed_counted_mwh=round(ac, 1), absorbed_delivered_mwh=round(ab["delivered"][li], 1))

    r5 = sim.full_days["delivered"] / float(ud) if ud else None
    out["S5"] = g(r5, None if not enough or r5 is None else r5 >= 0.25, P_STATED["S5"], ud,
                  full_days=sim.full_days["delivered"])

    shares = []
    for res in sorted(sim.units):
        u = sim.units[res]
        if u["cur"]["counted"] > 0:
            shares.append(not_lost(u["cur"]["counted"], u["cur"]["delivered"], u["ab"]["delivered"][li]))
    hi = sum(1 for x in shares if x >= 0.30)
    r6 = hi / float(len(shares)) if shares else None
    out["S6"] = g(r6, None if not enough or r6 is None else r6 >= 0.20, P_STATED["S6"], len(shares),
                  units_ge_0_30=hi)
    return out


def grid(sim):
    """Reported: absorbed share of counted curtailment for every battery size, by kind."""
    rows = []
    for kind in (None, "WIND", "PVGR"):
        nu, cur, ab = totals(sim, kind)
        cc, cd = cur["counted"], cur["delivered"]
        for j, (f, h) in enumerate(sim.configs):
            rows.append({"kind": kind or "ALL", "power_share": f, "hours": h, "units": nu,
                         "counted_mwh": round(cc, 1), "delivered_mwh": round(cd, 1),
                         "absorbed_delivered_mwh": round(ab["delivered"][j], 1),
                         "absorbed_counted_mwh": round(ab["counted"][j], 1),
                         "absorbed_share_of_counted": round(ab["delivered"][j] / cc, 5) if cc > 0 else None,
                         "not_lost_share_of_counted": round(not_lost(cc, cd, ab["delivered"][j]), 5)
                         if cc > 0 else None})
    return rows


def cadence(rows):
    """Reported diagnostic for one day: distinct SCED time stamps and the gaps between them."""
    ts = sorted({r[0] for r in rows})
    gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
    if not gaps:
        return {"stamps": len(ts), "median_gap_s": None, "max_gap_s": None, "gaps_over_400s": 0}
    return {"stamps": len(ts), "median_gap_s": gaps[(len(gaps) - 1) // 2], "max_gap_s": gaps[-1],
            "gaps_over_400s": sum(1 for x in gaps if x > 400)}
