# SPDX-License-Identifier: Apache-2.0
"""hsl-2 core: when curtailment lifts, do Texas wind and solar units reach the power they declared?

While ERCOT curtails a wind or solar unit, nobody can see what it could have produced; the unit's
operator telemeters an estimate, the High Sustained Limit (HSL), and every public figure for
curtailed energy in Texas is built from it. hsl-2 checks that estimate at the two moments when it
meets a measurement:

- release: the unit's last curtailed snapshot declares HSL_C; two snapshots later (uncurtailed for
  both; SCED runs about every 5 minutes, so about 10 minutes) it delivers OUT_E;
- onset: the unit delivers OUT_A at a steady uncurtailed snapshot; two snapshots later (curtailed
  for both) it declares HSL_B.

The fleet's own weather is taken out with a control ratio c = (output at the later time) /
(output at the earlier time), summed over the same steady uncurtailed units of the same kind
(wind or solar) at both times. Shortfalls:

    release  d = 1 - OUT_E / (HSL_C * c)          onset  d = 1 - (OUT_A * c) / HSL_B

Both are about 0 for a unit whose curtailed HSL is right, and about b / (1 + b) for a unit that
declares (1 + b) times what it can deliver. A placebo (three steady uncurtailed snapshots, same
formula as release) shows what the method gives when nothing happened.

Reported only (amendment A1 of 2027-01-01, written before any analysis): the release shortfall
2..8 snapshots after the last curtailed one while the unit stays uncurtailed (a shortfall that
fades with time is restart lag; one that stays is an estimate that ran high), and the same for
deep releases (curtailed at least 10% below HSL at the last curtailed snapshot).

Rules: docs/hsl2-plan.md (Pre-registration id: hsl-2). Snapshot states and bins come from
hsl1_core. Standard library only. MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents
working in MV2's name. Apache-2.0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsl1_core as h1  # noqa: E402

GAP_MAX_S = 1200        # consecutive snapshots of a unit: at most 20 minutes apart
EV_MIN_HSL = 10.0       # the declared HSL an event is measured against: at least 10 MW
CTRL_MIN_HSL = 5.0      # control units: HSL at least 5 MW
CTRL_MIN_UNITS = 10     # control units needed at both times (the event's unit excluded)
CTRL_LO, CTRL_HI = 0.5, 2.0   # events are dropped when the fleet itself moved more than 2x
MIN_EVENTS = 30         # rated unit: at least 30 release events
MIN_HALF = 15
HIGH = 0.10
MIN_FLEET_EVENTS = 5000
MIN_KIND_EVENTS = 1000
KINDS = ("WIND", "PVGR")
WHICH = ("off", "on", "pl")    # release, onset, placebo
LAG_MAX = 8             # reported only: release shortfall up to 8 snapshots after the last curtailed one
DEEP = 0.10             # reported only: deep release = HSL_C - BP_C >= 10% of HSL_C

P_STATED = {"R1": 0.55, "R2": 0.45, "R3": 0.55, "R4": 0.50, "R5": 0.45, "R6": 0.55}


def state_of(st, hsl, bp, out):
    """'off', 'curt' (Base Point <= HSL - 2 MW) or 'unc', with hsl-1's validity rule."""
    if not h1.valid_online(st, hsl, bp, out):
        return "off"
    return "curt" if bp <= hsl - h1.CURT_MW else "unc"


def unit_series(rows):
    """{unit: (kind, [(epoch, state, hsl, out, base_point), ...])} in time order, one entry per
    time stamp (the first row wins when a file repeats a unit and time stamp)."""
    by = {}
    for r in rows:
        e, res, typ, st, hsl, bp, out = r[:7]
        kind = h1.irr_kind(typ)
        if kind is None:
            continue
        got = by.get(res)
        if got is None:
            got = by[res] = (kind, {})
        if e not in got[1]:
            got[1][e] = (e, state_of(st, hsl, bp, out), hsl, out, bp)
    return {res: (kind, [d[e] for e in sorted(d)]) for res, (kind, d) in by.items()}


def steady_flags(seq):
    """True where the snapshot and the one before it are both uncurtailed, at most 20 min apart."""
    fl = [False] * len(seq)
    for i in range(1, len(seq)):
        fl[i] = (seq[i][1] == "unc" and seq[i - 1][1] == "unc" and 0 < seq[i][0] - seq[i - 1][0] <= GAP_MAX_S)
    return fl


def control_index(series):
    """{kind: {epoch: {unit: output}}} over steady uncurtailed snapshots with HSL >= 5 MW."""
    idx = {k: {} for k in KINDS}
    for res, (kind, seq) in series.items():
        fl = steady_flags(seq)
        for i, s in enumerate(seq):
            if fl[i] and s[2] >= CTRL_MIN_HSL:
                idx[kind].setdefault(s[0], {})[res] = s[3]
    return idx


def control_ratio(idx, kind, t1, t2, res):
    """Fleet control ratio (same rule as in day_events): output at t2 over output at t1, summed
    over control units present at both times, `res` left out. None if unusable."""
    a = idx[kind].get(t1) or {}
    b = idx[kind].get(t2) or {}
    n, s1, s2 = 0, 0.0, 0.0
    for k, v in a.items():
        if k != res and k in b:
            n += 1
            s1 += v
            s2 += b[k]
    if n < CTRL_MIN_UNITS or s1 <= 0:
        return None
    c = s2 / s1
    return c if CTRL_LO <= c <= CTRL_HI else None


def day_events(series):
    """Events of one operating day. Returns (events, skipped): events are
    (unit, kind, which, epoch of the curtailed snapshot (first snapshot for a placebo), shortfall);
    skipped counts qualifying triples dropped for lack of a usable control ratio."""
    idx = control_index(series)
    cache = {}
    events = []
    skipped = {w: 0 for w in WHICH}

    def ratio(kind, t1, t2, res):
        key = (kind, t1, t2)
        got = cache.get(key)
        if got is None:
            a = idx[kind].get(t1) or {}
            b = idx[kind].get(t2) or {}
            common = [k for k in a if k in b]
            got = cache[key] = (len(common), sum(a[k] for k in common), sum(b[k] for k in common), a, b)
        n, s1, s2, a, b = got
        if res in a and res in b:
            n, s1, s2 = n - 1, s1 - a[res], s2 - b[res]
        if n < CTRL_MIN_UNITS or s1 <= 0:
            return None
        c = s2 / s1
        return c if CTRL_LO <= c <= CTRL_HI else None

    for res in sorted(series):
        kind, seq = series[res]
        fl = steady_flags(seq)
        for i in range(len(seq) - 2):
            a, b, c = seq[i], seq[i + 1], seq[i + 2]
            if not (0 < b[0] - a[0] <= GAP_MAX_S and 0 < c[0] - b[0] <= GAP_MAX_S):
                continue
            sa, sb, sc = a[1], b[1], c[1]
            if sa == "curt" and sb == "unc" and sc == "unc" and a[2] >= EV_MIN_HSL:
                cr = ratio(kind, a[0], c[0], res)
                if cr is None:
                    skipped["off"] += 1
                else:
                    events.append((res, kind, "off", a[0], 1.0 - c[3] / (a[2] * cr)))
            elif sa == "unc" and fl[i] and sb == "curt" and sc == "curt" and c[2] >= EV_MIN_HSL:
                cr = ratio(kind, a[0], c[0], res)
                if cr is None:
                    skipped["on"] += 1
                else:
                    events.append((res, kind, "on", c[0], 1.0 - (a[3] * cr) / c[2]))
            elif sa == "unc" and fl[i] and sb == "unc" and sc == "unc" and a[2] >= EV_MIN_HSL:
                cr = ratio(kind, a[0], c[0], res)
                if cr is None:
                    skipped["pl"] += 1
                else:
                    events.append((res, kind, "pl", a[0], 1.0 - c[3] / (a[2] * cr)))
    return events, skipped


def release_lags(series):
    """Reported only (amendment A1). For every last curtailed snapshot C (HSL_C >= 10 MW) followed
    by uncurtailed snapshots C+1, C+2, ... (each at most 20 min after the one before), the
    shortfall 1 - OUT_{C+k} / (HSL_C x c(t_C, t_{C+k})) for k = 2..LAG_MAX, stopping at the first
    snapshot that is not uncurtailed or not consecutive; k without a usable control ratio is left
    out. k = 2 is exactly the graded release event. Returns [(kind, k, seconds after C, d, deep)]."""
    idx = control_index(series)
    out = []
    for res in sorted(series):
        kind, seq = series[res]
        n = len(seq)
        for i in range(n - 2):
            a = seq[i]
            if a[1] != "curt" or a[2] < EV_MIN_HSL:
                continue
            deep = (a[2] - a[4]) >= DEEP * a[2]
            for k in range(1, LAG_MAX + 1):
                j = i + k
                if j >= n:
                    break
                if seq[j][1] != "unc" or not (0 < seq[j][0] - seq[j - 1][0] <= GAP_MAX_S):
                    break
                if k < 2:
                    continue
                cr = control_ratio(idx, kind, a[0], seq[j][0], res)
                if cr is None:
                    continue
                out.append((kind, k, seq[j][0] - a[0], 1.0 - seq[j][3] / (a[2] * cr), deep))
    return out


class Acc(object):
    def __init__(self):
        self.units = {}
        self.kind_hist = {(k, w): [0] * h1.NBINS for k in KINDS for w in WHICH}
        self.skipped = {w: 0 for w in WHICH}
        self.days = 0
        self.stamps = 0
        self.k_adj = {}
        self.lag_hist = {(kd, k, dp): [0] * h1.NBINS for kd in KINDS
                         for k in range(2, LAG_MAX + 1) for dp in (False, True)}
        self.lag_secs = {(kd, k): 0.0 for kd in KINDS for k in range(2, LAG_MAX + 1)}

    def unit(self, res, kind):
        u = self.units.get(res)
        if u is None:
            u = self.units[res] = {"kind": kind, "off": [[0] * h1.NBINS, [0] * h1.NBINS],
                                   "on": [[0] * h1.NBINS, [0] * h1.NBINS], "n_off": [0, 0], "n_on": [0, 0],
                                   "n_curt": 0, "k_curt": 0.0}
        return u

    def feed_day(self, rows):
        """Pass 1: one operating day's IRR rows (any order)."""
        w = h1.day_weight(rows)
        if w <= 0:
            return
        self.days += 1
        self.stamps += len({r[0] for r in rows})
        series = unit_series(rows)
        for res, (kind, seq) in series.items():
            u = self.unit(res, kind)
            for s in seq:
                if s[1] == "curt":
                    u["n_curt"] += 1
                    u["k_curt"] += max(s[2] - s[3], 0.0) * w
        events, skipped = day_events(series)
        for res, kind, which, e, d in events:
            b = h1.bin_index(d)
            self.kind_hist[(kind, which)][b] += 1
            if which == "pl":
                continue
            half = 0 if e < h1.SPLIT_E else 1
            u = self.units[res]
            u[which][half][b] += 1
            u["n_" + which][half] += 1
        for k, v in skipped.items():
            self.skipped[k] += v
        for kind, k, secs, d, deep in release_lags(series):
            self.lag_hist[(kind, k, deep)][h1.bin_index(d)] += 1
            self.lag_secs[(kind, k)] += secs

    def adjust_day(self, rows, med):
        """Pass 2: curtailed energy with each rated unit's curtailed HSL scaled by (1 - its median
        release shortfall)."""
        w = h1.day_weight(rows)
        for res, (kind, seq) in unit_series(rows).items():
            m = med.get(res)
            if m is None:
                continue
            for s in seq:
                if s[1] == "curt":
                    self.k_adj[res] = self.k_adj.get(res, 0.0) + max(s[2] * (1.0 - m) - s[3], 0.0) * w


def unit_stats(acc):
    """Per-unit rows (all units) and {rated unit: median release shortfall}."""
    rows, med = [], {}
    for name in sorted(acc.units):
        u = acc.units[name]
        n_off = u["n_off"][0] + u["n_off"][1]
        n_on = u["n_on"][0] + u["n_on"][1]
        rated = n_off >= MIN_EVENTS
        m = h1.hist_median(h1.add_hist(u["off"][0], u["off"][1]))
        if rated:
            med[name] = m
        rows.append({"unit": name, "kind": u["kind"],
                     "n_release_H1": u["n_off"][0], "n_release_H2": u["n_off"][1],
                     "n_onset_H1": u["n_on"][0], "n_onset_H2": u["n_on"][1], "rated": rated,
                     "median_release_shortfall": m,
                     "median_release_shortfall_H1": h1.hist_median(u["off"][0]) if u["n_off"][0] >= MIN_HALF else None,
                     "median_release_shortfall_H2": h1.hist_median(u["off"][1]) if u["n_off"][1] >= MIN_HALF else None,
                     "median_onset_shortfall": h1.hist_median(h1.add_hist(u["on"][0], u["on"][1]))
                     if n_on >= MIN_EVENTS else None,
                     "n_curtailed": u["n_curt"],
                     "hsl_minus_output_mwh_curtailed": round(u["k_curt"], 2)})
    return rows, med


def add_adjusted(rows, acc):
    for r in rows:
        r["curtailed_mwh_adjusted"] = round(acc.k_adj.get(r["unit"], 0.0), 2) if r["rated"] else None


def score(acc, rows):
    """Grade R1-R6 once. `rows` from unit_stats + add_adjusted."""
    out = {}
    g = h1.grade
    hw, hs = acc.kind_hist[("WIND", "off")], acc.kind_hist[("PVGR", "off")]
    hall = h1.add_hist(hw, hs)
    n_all = sum(hall)
    m = h1.hist_median(hall)
    out["R1"] = g(m, None if n_all < MIN_FLEET_EVENTS or m is None else m >= 0.02, P_STATED["R1"], n_all)

    rated = [r for r in rows if r["rated"]]
    nr = len(rated)
    hi = sum(1 for r in rated if r["median_release_shortfall"] >= HIGH)
    share = hi / float(nr) if nr else None
    out["R2"] = g(share, None if nr < 50 else share >= 0.10, P_STATED["R2"], nr, units_high=hi)

    both = [r for r in rows if r["median_release_shortfall_H1"] is not None
            and r["median_release_shortfall_H2"] is not None]
    rho = h1.spearman([r["median_release_shortfall_H1"] for r in both],
                      [r["median_release_shortfall_H2"] for r in both]) if len(both) >= 2 else None
    out["R3"] = g(rho, None if len(both) < 30 or rho is None else rho >= 0.40, P_STATED["R3"], len(both))

    pair = [r for r in rated if r["median_onset_shortfall"] is not None]
    rho4 = h1.spearman([r["median_release_shortfall"] for r in pair],
                       [r["median_onset_shortfall"] for r in pair]) if len(pair) >= 2 else None
    out["R4"] = g(rho4, None if len(pair) < 30 or rho4 is None else rho4 >= 0.30, P_STATED["R4"], len(pair))

    k = sum(r["hsl_minus_output_mwh_curtailed"] for r in rated)
    ka = sum(r["curtailed_mwh_adjusted"] or 0.0 for r in rated)
    k_every = sum(r["hsl_minus_output_mwh_curtailed"] for r in rows)
    ratio5 = ka / k if k > 0 else None
    out["R5"] = g(ratio5, None if nr < 50 or ratio5 is None else ratio5 <= 0.90, P_STATED["R5"], nr,
                  curtailed_mwh=round(k, 1), adjusted_mwh=round(ka, 1),
                  rated_share_of_all_curtailed_mwh=round(k / k_every, 4) if k_every > 0 else None)

    nw, ns = sum(hw), sum(hs)
    mw, ms = h1.hist_median(hw), h1.hist_median(hs)
    if nw < MIN_KIND_EVENTS or ns < MIN_KIND_EVENTS:
        out["R6"] = g(None, None, P_STATED["R6"], min(nw, ns), wind_median=mw, solar_median=ms,
                      wind_events=nw, solar_events=ns)
    else:
        diff = round(mw - ms, 6)
        out["R6"] = g(diff, diff > 0, P_STATED["R6"], min(nw, ns), wind_median=mw, solar_median=ms,
                      wind_events=nw, solar_events=ns)
    return out


def lag_profile(acc, kind):
    """Reported only (amendment A1): per k = 2..LAG_MAX, events, median shortfall, and the same
    for deep releases, with the mean minutes after the last curtailed snapshot."""
    prof = []
    for k in range(2, LAG_MAX + 1):
        hs, hd = acc.lag_hist[(kind, k, False)], acc.lag_hist[(kind, k, True)]
        ha = h1.add_hist(hs, hd)
        n = sum(ha)
        prof.append({"k": k, "n": n, "median_shortfall": h1.hist_median(ha),
                     "n_deep": sum(hd), "median_shortfall_deep": h1.hist_median(hd),
                     "mean_minutes": round(acc.lag_secs[(kind, k)] / n / 60.0, 2) if n else None})
    return prof


def reported(acc, rows):
    """Numbers the plan reports but does not grade."""
    res = {"skipped_no_control": dict(acc.skipped),
           "snapshots_per_day": round(acc.stamps / float(acc.days), 1) if acc.days else None}
    for kind in KINDS:
        rs = [r for r in rows if r["rated"] and r["kind"] == kind]
        ms = sorted(r["median_release_shortfall"] for r in rs)
        d = {"rated_units": len(rs),
             "median_of_unit_medians": ms[len(ms) // 2] if ms else None,
             "units_shortfall_ge_0.10": sum(1 for x in ms if x >= HIGH),
             "units_shortfall_le_-0.05": sum(1 for x in ms if x <= -0.05),
             "curtailed_hsl_minus_output_mwh": round(sum(r["hsl_minus_output_mwh_curtailed"] for r in rs), 1),
             "curtailed_adjusted_mwh": round(sum(r["curtailed_mwh_adjusted"] or 0.0 for r in rs), 1)}
        for w, label in (("off", "release"), ("on", "onset"), ("pl", "placebo")):
            hist = acc.kind_hist[(kind, w)]
            d[label + "_events"] = sum(hist)
            d[label + "_median_shortfall"] = h1.hist_median(hist)
        d["release_lag_profile"] = lag_profile(acc, kind)
        res[kind] = d
    return res
