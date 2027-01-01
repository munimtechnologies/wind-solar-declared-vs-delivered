# SPDX-License-Identifier: Apache-2.0
"""hsl-1 core: do Texas wind and solar units declare more available power than they deliver?

Every ERCOT wind (WGR) and solar (PVGR) resource telemeters its High Sustained Limit (HSL), the
output it says it could produce right now. Public curtailment estimates for Texas (HSL minus
base point, or HSL minus actual output), ERCOT's wind/solar planning profiles and the wind term
of Physical Responsive Capability all take that self-reported number at face value. hsl-1 checks
it against the unit's own telemetered output at moments when the unit was NOT curtailed, i.e.
when nothing stopped it from producing its HSL.

Rules (docs/hsl1-plan.md, Pre-registration id: hsl-1):
- IRR row: Resource Type starts with WIND or PVGR.
- On-line and valid: status starts with ON and does not contain TEST; HSL, Base Point and
  Telemetered Net Output are numbers; HSL >= 1 MW.
- Curtailed snapshot: Base Point <= HSL - 2 MW (ERCOT's own WGR curtailment test).
- Settled uncurtailed snapshot: on-line and valid, not curtailed, the unit's previous snapshot
  was on-line and valid at most 20 minutes earlier, and its last curtailed snapshot (if any) is
  more than 15 minutes earlier (ramp-back after release is not counted), and HSL >= 5 MW.
- Gap ratio r = (HSL - output) / HSL on settled uncurtailed snapshots, binned in 0.005 steps on
  [-1, 1] (clipped); medians are bin centres.
- Snapshot weight: 24 h / number of distinct SCED time stamps in that day's IRR rows.

Standard library only. MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in
MV2's name. Apache-2.0.
"""
import csv
import datetime as dt
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sced_parse as sp  # noqa: E402

UTC = dt.timezone.utc
SPLIT_E = int(dt.datetime(2025, 6, 1, tzinfo=UTC).timestamp())   # same split as truth-4

CURT_MW = 2.0
SETTLE_S = 900
PREV_MAX_S = 1200
MIN_HSL = 1.0
UNC_MIN_HSL = 5.0      # settled uncurtailed snapshots need HSL >= 5 MW (dawn/dusk noise)
BIN = 0.005
NBINS = 400
MIN_RATED = 200
MIN_HALF = 100
HIGH_GAP = 0.10
SEED = 20261229
N_PERM = 2000

P_STATED = {"H1": 0.70, "H2": 0.50, "H3": 0.60, "H4": 0.60, "H5": 0.35, "H6": 0.40, "H7": 0.55}

NEEDED = ("SCED Time Stamp", "Resource Name", "Resource Type", "HSL", "Base Point",
          "Telemetered Resource Status", "Telemetered Net Output")


def irr_kind(rtype):
    t = (rtype or "").strip().upper()
    if t.startswith("WIND"):
        return "WIND"
    if t.startswith("PVGR"):
        return "PVGR"
    return None


def is_online(status):
    s = (status or "").strip().upper()
    return s.startswith("ON") and "TEST" not in s


def bin_index(r):
    if r < -1.0:
        r = -1.0
    i = int(math.floor((r + 1.0) / BIN))
    return min(max(i, 0), NBINS - 1)


def bin_centre(i):
    return -1.0 + (i + 0.5) * BIN


def hist_median(h):
    """Lower median of a binned histogram as a bin centre; None if empty."""
    n = sum(h)
    if n == 0:
        return None
    c = 0
    for i, k in enumerate(h):
        c += k
        if 2 * c >= n:
            return round(bin_centre(i), 6)
    return None


def add_hist(a, b):
    return [x + y for x, y in zip(a, b)]


# ------------------------------------------------------------------ parsing

def iter_irr_rows(lines):
    """IRR rows of a 60d_SCED_Gen_Resource_Data CSV as
    (utc_epoch, resource, type, status, hsl, base_point, net_output, qse, local_date_text).
    QSE is optional (empty when a file lacks the column)."""
    reader = csv.reader(lines)
    header = [sp.norm(h) for h in next(reader)]
    idx = {h: i for i, h in enumerate(header)}
    missing = [c for c in NEEDED if c not in idx]
    if missing:
        raise ValueError("missing columns: %s" % missing)
    its, iname, ityp, ihsl, ibp, ist, iout = (idx[c] for c in NEEDED)
    irep = idx.get(sp.REPEAT)
    iqse = idx.get("QSE")
    width = max(its, iname, ityp, ihsl, ibp, ist, iout,
                irep if irep is not None else 0, iqse if iqse is not None else 0) + 1
    cache = {}
    for row in reader:
        if len(row) < width:
            continue
        typ = row[ityp].strip().upper()
        if irr_kind(typ) is None:
            continue
        ts = row[its].strip()
        if not ts:
            continue
        key = (ts, irep is not None and row[irep].strip().upper() == "Y")
        e = cache.get(key)
        if e is None:
            local = dt.datetime.strptime(ts, "%m/%d/%Y %H:%M:%S")
            e = int(sp.central_to_utc(local, key[1]).timestamp())
            cache[key] = e
        yield (e, row[iname].strip(), typ, row[ist].strip().upper(), sp.to_float(row[ihsl].strip()),
               sp.to_float(row[ibp].strip()), sp.to_float(row[iout].strip()),
               row[iqse].strip() if iqse is not None else "", ts[:10])


def day_weight(rows):
    ts = {r[0] for r in rows}
    return 24.0 / len(ts) if ts else 0.0


def valid_online(st, hsl, bp, out):
    return is_online(st) and hsl is not None and bp is not None and out is not None and hsl >= MIN_HSL


# ------------------------------------------------------------------ accumulation

class Unit(object):
    def __init__(self, name, kind):
        self.name = name
        self.kind = kind
        self.qse_counts = {}
        self.max_hsl = 0.0
        self.prev_e = None
        self.prev_on = False
        self.last_curt = None
        self.hist = [[0] * NBINS, [0] * NBINS]
        self.n_unc = [0, 0]
        self.exc = [0.0, 0.0]        # sum max(HSL - out, 0) * w, settled uncurtailed (MWh)
        self.decl = [0.0, 0.0]       # sum HSL * w, settled uncurtailed
        self.deliv = [0.0, 0.0]      # sum out * w, settled uncurtailed
        self.n_on = 0
        self.n_curt = 0
        self.n_settling = 0
        self.k_curt = 0.0            # sum max(HSL - out, 0) * w, curtailed
        self.k_bp = 0.0              # sum (HSL - BP) * w, curtailed
        self.k_all = 0.0             # sum max(HSL - out, 0) * w, every valid on-line snapshot
        self.overgen = 0             # curtailed snapshots with out > BP + max(2 MW, 5% HSL)
        self.prc = 0.0               # sum min(max(HSL - out, 0), 0.2 HSL) * w, settled uncurtailed

    def qse(self):
        if not self.qse_counts:
            return ""
        best = max(self.qse_counts.values())
        return sorted(k for k, v in self.qse_counts.items() if v == best)[0]


def observe(u, e, st, hsl, bp, out, w, qse=""):
    """Feed one snapshot (in time order for the unit). Returns (class, r) with class one of
    'off', 'curt', 'unc', 'settling' and r the gap ratio for 'unc' (else None)."""
    on = valid_online(st, hsl, bp, out)
    prev_ok = u.prev_on and u.prev_e is not None and 0 < e - u.prev_e <= PREV_MAX_S
    if qse:
        u.qse_counts[qse] = u.qse_counts.get(qse, 0) + 1
    cls, r = "off", None
    if on:
        u.n_on += 1
        if hsl > u.max_hsl:
            u.max_hsl = hsl
        gap = hsl - out
        u.k_all += max(gap, 0.0) * w
        if bp <= hsl - CURT_MW:
            u.last_curt = e
            u.n_curt += 1
            u.k_curt += max(gap, 0.0) * w
            u.k_bp += (hsl - bp) * w
            if out > bp + max(CURT_MW, 0.05 * hsl):
                u.overgen += 1
            cls = "curt"
        elif prev_ok and hsl >= UNC_MIN_HSL and (u.last_curt is None or e - u.last_curt > SETTLE_S):
            h = 0 if e < SPLIT_E else 1
            r = gap / hsl
            u.hist[h][bin_index(r)] += 1
            u.n_unc[h] += 1
            u.exc[h] += max(gap, 0.0) * w
            u.decl[h] += hsl * w
            u.deliv[h] += out * w
            if u.kind == "WIND":
                u.prc += min(max(gap, 0.0), 0.2 * hsl) * w
            cls = "unc"
        else:
            u.n_settling += 1
            cls = "settling"
    u.prev_e = e
    u.prev_on = on
    return cls, r


def month_of(e):
    return dt.datetime.fromtimestamp(e, tz=UTC).strftime("%Y-%m")


class Fleet(object):
    def __init__(self):
        self.units = {}
        self.month_hist = {}
        self.days = 0
        self.hours = 0.0
        self.k_adj = {}

    def feed_day(self, rows):
        """Pass 1: one operating day's IRR rows (any order). Days must be fed in date order."""
        w = day_weight(rows)
        if w <= 0:
            return
        self.days += 1
        self.hours += 24.0
        for r in sorted(rows, key=lambda x: (x[1], x[0])):
            e, res, typ, st, hsl, bp, out, qse = r[:8]
            kind = irr_kind(typ)
            if kind is None:
                continue
            u = self.units.get(res)
            if u is None:
                u = self.units[res] = Unit(res, kind)
            cls, g = observe(u, e, st, hsl, bp, out, w, qse)
            if cls == "unc":
                m = month_of(e)
                h = self.month_hist.get(m)
                if h is None:
                    h = self.month_hist[m] = [0] * NBINS
                h[bin_index(g)] += 1

    def adjust_day(self, rows, med):
        """Pass 2: curtailed energy after removing each rated unit's own uncurtailed median gap."""
        w = day_weight(rows)
        for r in rows:
            e, res, typ, st, hsl, bp, out = r[:7]
            m = med.get(res)
            if m is None or not valid_online(st, hsl, bp, out):
                continue
            if bp <= hsl - CURT_MW:
                self.k_adj[res] = self.k_adj.get(res, 0.0) + max(hsl * (1.0 - m) - out, 0.0) * w


# ------------------------------------------------------------------ statistics

def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    rk = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            rk[order[k]] = avg
        i = j + 1
    return rk


def pearson(a, b):
    n = len(a)
    if n < 2:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    if saa <= 0 or sbb <= 0:
        return None
    return sab / math.sqrt(saa * sbb)


def spearman(a, b):
    return pearson(ranks(a), ranks(b))


def between_ss(values, groups):
    """Between-group sum of squares of values (lists aligned)."""
    n = len(values)
    grand = sum(values) / n
    acc = {}
    for v, g in zip(values, groups):
        s = acc.setdefault(g, [0.0, 0])
        s[0] += v
        s[1] += 1
    return sum(c * (t / c - grand) ** 2 for t, c in acc.values())


def perm_test(values, groups, strata, n_perm, seed):
    """p for between-group SS, shuffling values within strata. Returns (obs, null_mean, p)."""
    obs = between_ss(values, groups)
    rng = random.Random(seed)
    by = {}
    for i, s in enumerate(strata):
        by.setdefault(s, []).append(i)
    ge, tot = 0, 0.0
    for _ in range(n_perm):
        v = list(values)
        for s in sorted(by):
            idx = by[s]
            vals = [values[i] for i in idx]
            rng.shuffle(vals)
            for i, x in zip(idx, vals):
                v[i] = x
        b = between_ss(v, groups)
        tot += b
        if b >= obs - 1e-12:
            ge += 1
    return obs, tot / n_perm, (1 + ge) / (1.0 + n_perm)


def unit_stats(fleet):
    """Per-unit summary rows (all units) and {rated unit: median gap ratio over both halves}."""
    rows, med = [], {}
    for name in sorted(fleet.units):
        u = fleet.units[name]
        hall = add_hist(u.hist[0], u.hist[1])
        n_unc = u.n_unc[0] + u.n_unc[1]
        m_all = hist_median(hall)
        rated = n_unc >= MIN_RATED
        if rated:
            med[name] = m_all
        rows.append({"unit": name, "kind": u.kind, "qse": u.qse(), "max_hsl_mw": round(u.max_hsl, 1),
                     "n_online": u.n_on, "n_curtailed": u.n_curt, "n_settling": u.n_settling,
                     "n_uncurtailed_H1": u.n_unc[0], "n_uncurtailed_H2": u.n_unc[1], "rated": rated,
                     "median_gap_ratio": m_all,
                     "median_gap_ratio_H1": hist_median(u.hist[0]) if u.n_unc[0] >= MIN_HALF else None,
                     "median_gap_ratio_H2": hist_median(u.hist[1]) if u.n_unc[1] >= MIN_HALF else None,
                     "declared_mwh_uncurtailed": round(u.decl[0] + u.decl[1], 2),
                     "delivered_mwh_uncurtailed": round(u.deliv[0] + u.deliv[1], 2),
                     "declared_minus_delivered_mwh_uncurtailed": round(u.exc[0] + u.exc[1], 2),
                     "hsl_minus_output_mwh_curtailed": round(u.k_curt, 2),
                     "hsl_minus_base_point_mwh_curtailed": round(u.k_bp, 2),
                     "hsl_minus_output_mwh_all_online": round(u.k_all, 2),
                     "overgen_curtailed_snapshots": u.overgen,
                     "wind_prc_term_mwh_uncurtailed": round(u.prc, 2) if u.kind == "WIND" else None})
    return rows, med


def add_adjusted(rows, fleet):
    for r in rows:
        r["curtailed_mwh_adjusted"] = round(fleet.k_adj[r["unit"]], 2) if r["unit"] in fleet.k_adj else (
            0.0 if r["rated"] else None)


def grade(v, ok, p, n, **extra):
    d = {"value": v, "n": n, "p_stated": p, "held": None if ok is None else bool(ok)}
    d.update(extra)
    return d


def score(fleet, rows, n_perm=N_PERM, seed=SEED):
    """Grade H1-H7 once. `rows` from unit_stats + add_adjusted."""
    out = {}
    hall = [0] * NBINS
    for u in fleet.units.values():
        hall = add_hist(hall, add_hist(u.hist[0], u.hist[1]))
    n_all = sum(hall)
    m = hist_median(hall)
    out["H1"] = grade(m, None if n_all < 10000 or m is None else abs(m) <= 0.01, P_STATED["H1"], n_all)

    rated = [r for r in rows if r["rated"]]
    nr = len(rated)
    hi = sum(1 for r in rated if r["median_gap_ratio"] >= HIGH_GAP)
    share = hi / float(nr) if nr else None
    out["H2"] = grade(share, None if nr < 50 else share >= 0.05, P_STATED["H2"], nr, units_high=hi)

    both = [r for r in rows if r["median_gap_ratio_H1"] is not None and r["median_gap_ratio_H2"] is not None]
    rho = spearman([r["median_gap_ratio_H1"] for r in both], [r["median_gap_ratio_H2"] for r in both]) \
        if len(both) >= 2 else None
    out["H3"] = grade(rho, None if len(both) < 30 or rho is None else rho >= 0.50, P_STATED["H3"], len(both))

    exc = sorted((r["declared_minus_delivered_mwh_uncurtailed"] for r in rated), reverse=True)
    tot = sum(exc)
    top_n = int(math.ceil(0.1 * nr)) if nr else 0
    top = sum(exc[:top_n]) / tot if tot > 0 else None
    out["H4"] = grade(top, None if nr < 50 or top is None else top >= 0.50, P_STATED["H4"], nr, top_units=top_n)

    k = sum(r["hsl_minus_output_mwh_curtailed"] for r in rated)
    ka = sum(r["curtailed_mwh_adjusted"] or 0.0 for r in rated)
    ratio5 = ka / k if k > 0 else None
    out["H5"] = grade(ratio5, None if nr < 50 or ratio5 is None else ratio5 <= 0.90, P_STATED["H5"], nr,
                      curtailed_mwh=round(k, 1), adjusted_mwh=round(ka, 1))

    kall = sum(r["hsl_minus_output_mwh_all_online"] for r in rated)
    ratio6 = kall / k if k > 0 else None
    out["H6"] = grade(ratio6, None if nr < 50 or ratio6 is None else ratio6 >= 1.15, P_STATED["H6"], nr,
                      all_online_mwh=round(kall, 1), curtailed_mwh=round(k, 1))

    counts = {}
    for r in rated:
        if r["qse"]:
            counts[r["qse"]] = counts.get(r["qse"], 0) + 1
    keep = [r for r in rated if r["qse"] and counts[r["qse"]] >= 3]
    groups = sorted({r["qse"] for r in keep})
    if len(groups) >= 3:
        obs, null, p = perm_test([r["median_gap_ratio"] for r in keep], [r["qse"] for r in keep],
                                 [r["kind"] for r in keep], n_perm, seed)
        out["H7"] = grade(p, p < 0.01, P_STATED["H7"], len(keep), qses=len(groups),
                          between_ss=round(obs, 6), null_mean=round(null, 6), n_perm=n_perm)
    else:
        out["H7"] = grade(None, None, P_STATED["H7"], len(keep), qses=len(groups))
    return out


def brier(scores):
    s = [(v["p_stated"] - (1.0 if v["held"] else 0.0)) ** 2 for v in scores.values() if v["held"] is not None]
    return (round(sum(s) / len(s), 4) if s else None), len(s)


def reported(fleet, rows):
    """Numbers the plan reports but does not grade."""
    rated = [r for r in rows if r["rated"]]
    res = {}
    for kind in ("WIND", "PVGR"):
        rs = [r for r in rated if r["kind"] == kind]
        ms = sorted(r["median_gap_ratio"] for r in rs)
        hall = [0] * NBINS
        for u in fleet.units.values():
            if u.kind == kind:
                hall = add_hist(hall, add_hist(u.hist[0], u.hist[1]))
        res[kind] = {"rated_units": len(rs),
                     "snapshot_median_gap_ratio": hist_median(hall),
                     "median_of_unit_medians": ms[len(ms) // 2] if ms else None,
                     "units_gap_ge_0.10": sum(1 for x in ms if x >= HIGH_GAP),
                     "units_gap_le_-0.05": sum(1 for x in ms if x <= -0.05),
                     "declared_mwh_uncurtailed": round(sum(r["declared_mwh_uncurtailed"] for r in rs), 1),
                     "delivered_mwh_uncurtailed": round(sum(r["delivered_mwh_uncurtailed"] for r in rs), 1),
                     "curtailed_hsl_minus_output_mwh": round(sum(r["hsl_minus_output_mwh_curtailed"] for r in rs), 1),
                     "curtailed_hsl_minus_base_point_mwh": round(
                         sum(r["hsl_minus_base_point_mwh_curtailed"] for r in rs), 1),
                     "curtailed_adjusted_mwh": round(sum(r["curtailed_mwh_adjusted"] or 0.0 for r in rs), 1)}
    nc = sum(u.n_curt for u in fleet.units.values())
    og = sum(u.overgen for u in fleet.units.values())
    res["overgen_share_of_curtailed_snapshots"] = round(og / float(nc), 5) if nc else None
    prc = sum(u.prc for u in fleet.units.values() if u.kind == "WIND")
    res["wind_prc_term_avg_mw_uncurtailed_rdf1"] = round(prc / fleet.hours, 2) if fleet.hours else None
    res["months"] = [{"month": k, "n": sum(h), "median_gap_ratio": hist_median(h)}
                     for k, h in sorted(fleet.month_hist.items())]
    return res


def qse_table(rows):
    acc = {}
    for r in rows:
        if not r["rated"]:
            continue
        a = acc.setdefault(r["qse"] or "(none)", {"qse": r["qse"] or "(none)", "rated_units": 0, "wind": 0,
                                                  "solar": 0, "ms": [], "decl": 0.0, "exc": 0.0})
        a["rated_units"] += 1
        a["wind" if r["kind"] == "WIND" else "solar"] += 1
        a["ms"].append(r["median_gap_ratio"])
        a["decl"] += r["declared_mwh_uncurtailed"]
        a["exc"] += r["declared_minus_delivered_mwh_uncurtailed"]
    out = []
    for k in sorted(acc):
        a = acc[k]
        ms = sorted(a["ms"])
        out.append({"qse": a["qse"], "rated_units": a["rated_units"], "wind_units": a["wind"],
                    "solar_units": a["solar"], "median_unit_gap_ratio": ms[len(ms) // 2],
                    "mean_unit_gap_ratio": round(sum(ms) / len(ms), 5),
                    "declared_minus_delivered_share": round(a["exc"] / a["decl"], 5) if a["decl"] > 0 else None})
    return out
