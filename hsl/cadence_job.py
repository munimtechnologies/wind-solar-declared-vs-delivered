# SPDX-License-Identifier: Apache-2.0
"""hsl-cad job: do the hsl-1/2/3 results depend on the disclosure's 15- versus 5-minute spacing?
Graded once against docs/cadence-plan.md (Pre-registration id: hsl-cad).

Reads only the wind/solar rows the hsl-1 job cached from ERCOT's public 60-Day SCED Disclosure
Reports (the fixed sample of 203 operating days); downloads nothing from ERCOT.

Order:
 1. check the cache holds the sampled days (at least 190 of 203, else stop);
 2. wait until the plan is public on main (up to --wait-hours); if it is not, analyse anyway and
    record plan_public_before_analysis = false with the plan's SHA-256;
 3. pass 1: hsl-2's pass 1 over all days (rebuilds m_u, checked against the published hsl-2),
    capacities, release lags by minutes for era A, era B, and era B thinned to 15 minutes, and
    hsl-2's pass 1 separately on era A, era B and era B thinned;
 4. pass 2: hsl-3's battery simulation on era A, era B and era B thinned, and hsl-2's adjustment
    on era A and era B with each set's own m_u; grade K1-K5 once.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python cadence_job.py --data-dir DATA --out-dir OUT [--wait-hours H]
"""
import argparse
import csv
import datetime as dt
import gzip
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cadence_core as cc  # noqa: E402  (fetches the published modules if they are not here)
import sced_parse as sp  # noqa: E402
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402
import hsl3_core as h3  # noqa: E402
import prereg  # noqa: E402

JOB = "hslcad-v1"
PLAN_URL = prereg.REPO_RAW + "docs/cadence-plan.md"
PLAN_TOKEN = "Pre-registration id: hsl-cad."
PLAN_LOCAL = os.path.join(HERE, "cadence-plan.md")
MIN_DAYS = 190
HSL2_RATED = 295
HSL2_COUNTED_MWH = 5175104.1


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def cache_path(cdir, day):
    return os.path.join(cdir, "irr-%s.csv.gz" % day.isoformat())


def read_compact(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            rows.append((int(r[0]), r[1], r[2], r[3], sp.to_float(r[4]), sp.to_float(r[5]),
                         sp.to_float(r[6]), r[7], r[8]))
    return rows


def write_csv(path, rows, fields=None):
    fields = fields or (list(rows[0].keys()) if rows else ["empty"])
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--wait-hours", type=float, default=6.0)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out_dir, exist_ok=True)
    cdir = os.path.join(a.data_dir, "irr")
    started = dt.datetime.now(h1.UTC).isoformat()

    days = prereg.sample_days()
    have = sorted(d for d in days if os.path.exists(cache_path(cdir, d)))
    data_note = {"sample": "fixed: every 5th operating day from 2024-01-24 (203 days), cached by the hsl-1 job",
                 "days_wanted": len(days), "days_cached": len(have),
                 "era_split_day": cc.ERA_SPLIT_DAY.isoformat(),
                 "days_era_A": sum(1 for d in have if cc.era_of(d) == "A"),
                 "days_era_B": sum(1 for d in have if cc.era_of(d) == "B"),
                 "missing": [d.isoformat() for d in days if d not in set(have)]}
    with open(os.path.join(a.out_dir, "cad_data.json"), "w", encoding="utf-8") as fh:
        json.dump(data_note, fh, indent=1)
    log("cached days", len(have), "of", len(days))
    if len(have) < MIN_DAYS:
        log("cache too thin; nothing analysed")
        return 4

    plan = prereg.gate(PLAN_URL, PLAN_TOKEN, PLAN_LOCAL, t0 + a.wait_hours * 3600, log)
    if not plan["token_in_local_plan"]:
        log("local plan lacks its id; nothing analysed")
        return 3

    acc_all = h2.Acc()
    acc = {"A": h2.Acc(), "B": h2.Acc(), "Bt": h2.Acc()}
    capacc = h3.CapAcc()
    hists = cc.Hists()
    stamps = {"A": 0, "B": 0, "Bt": 0}
    ndays = {"A": 0, "B": 0, "Bt": 0}
    for n, day in enumerate(have, 1):
        rows = read_compact(cache_path(cdir, day))
        era = cc.era_of(day)
        acc_all.feed_day(rows)
        series = h2.unit_series(rows)
        capacc.feed_series(series)
        cc.feed_lags(hists, series, era, "full")
        series = None
        acc[era].feed_day(rows)
        stamps[era] += len({r[0] for r in rows})
        ndays[era] += 1
        if era == "B":
            tr = cc.thin(rows)
            acc["Bt"].feed_day(tr)
            cc.feed_lags(hists, h2.unit_series(tr), "B", "thin")
            stamps["Bt"] += len({r[0] for r in tr})
            ndays["Bt"] += 1
            tr = None
        rows = None
        if n % 20 == 0 or n == len(have):
            log("pass 1:", n, "of", len(have), "days")
    _, med = h2.unit_stats(acc_all)
    caps = capacc.caps()
    meds = {k: h2.unit_stats(v)[1] for k, v in acc.items()}
    counted_all = sum(acc_all.units[u]["k_curt"] for u in med)
    check = {"rated_units": len(med), "counted_mwh": round(counted_all, 1),
             "published_rated_units": HSL2_RATED, "published_counted_mwh": HSL2_COUNTED_MWH,
             "matches_published_hsl2": len(med) == HSL2_RATED and abs(counted_all - HSL2_COUNTED_MWH) <= 2.0}
    log("hsl-2 rebuilt:", check, "rated per set:", {k: len(v) for k, v in meds.items()})

    sims = {"A": h3.Sim(caps, med), "B": h3.Sim(caps, med), "Bt": h3.Sim(caps, med)}
    adj = {"A": h2.Acc(), "B": h2.Acc(), "Bt": h2.Acc()}
    for n, day in enumerate(have, 1):
        rows = read_compact(cache_path(cdir, day))
        era = cc.era_of(day)
        sims[era].feed_day(rows)
        adj[era].adjust_day(rows, meds[era])
        if era == "B":
            sims["Bt"].feed_day(cc.thin(rows))
            adj["Bt"].adjust_day(rows, meds["Bt"])   # era-B energy, m_u from the thinned events
        rows = None
        if n % 20 == 0 or n == len(have):
            log("pass 2:", n, "of", len(have), "days")

    li = sims["B"].configs.index(h3.LITTLE)
    nub, cur_b, ab_b = h3.totals(sims["B"])
    nut, cur_t, ab_t = h3.totals(sims["Bt"])
    common = sorted(set(meds["B"]) & set(meds["Bt"]))
    r_full, k_b, ka_b = cc.adjusted_ratio(acc["B"], adj["B"], common)
    r_thin, _, ka_t = cc.adjusted_ratio(acc["B"], adj["Bt"], common)
    r_a, k_a, ka_a = cc.adjusted_ratio(acc["A"], adj["A"], sorted(meds["A"]))
    v = {"k1_ratio": round(cur_t["counted"] / cur_b["counted"], 5) if cur_b["counted"] > 0 else None,
         "k1_units": min(nub, nut),
         "k2_ratio": round(ab_t["delivered"][li] / ab_b["delivered"][li], 5) if ab_b["delivered"][li] > 0 else None,
         "k2_units": min(nub, nut),
         "k3_full": hists.median(*cc.both_kinds("B", "full", "match")),
         "k3_thin": hists.median(*cc.both_kinds("B", "thin", "match")),
         "k3_n_full": hists.count(*cc.both_kinds("B", "full", "match")),
         "k3_n_thin": hists.count(*cc.both_kinds("B", "thin", "match")),
         "k4_full": hists.median(*cc.both_kinds("B", "full", "k2")),
         "k4_thin": hists.median(*cc.both_kinds("B", "thin", "k2")),
         "k4_n_full": hists.count(*cc.both_kinds("B", "full", "k2")),
         "k4_n_thin": hists.count(*cc.both_kinds("B", "thin", "k2")),
         "k5_full": round(r_full, 5) if r_full is not None else None,
         "k5_thin": round(r_thin, 5) if r_thin is not None else None,
         "k5_units": len(common)}
    scores = cc.checks(v)
    b, nb = h1.brier(scores)

    def rho(x, y):
        both = sorted(set(x) & set(y))
        r = h1.spearman([x[u] for u in both], [y[u] for u in both]) if len(both) >= 2 else None
        return {"units": len(both), "spearman": round(r, 4) if r is not None else None}

    reported = {
        "era_A_adjusted_over_counted_own_m": {"ratio": round(r_a, 5) if r_a is not None else None,
                                              "units": len(meds["A"]), "counted_mwh": round(k_a, 1),
                                              "adjusted_mwh": round(ka_a, 1)},
        "era_B_adjusted_over_counted": {"units": len(common), "counted_mwh": round(k_b, 1),
                                        "adjusted_mwh_m_full": round(ka_b, 1),
                                        "adjusted_mwh_m_thin": round(ka_t, 1)},
        "unit_median_agreement": {"A_vs_B_thin": rho(meds["A"], meds["Bt"]),
                                  "B_full_vs_B_thin": rho(meds["B"], meds["Bt"]),
                                  "A_vs_B_full": rho(meds["A"], meds["B"])},
        "rated_units_per_set": {k: len(x) for k, x in meds.items()},
    }
    eras = [cc.era_row("A (15-min, to 2025-12-04)", sims["A"], ndays["A"], stamps["A"], hists, "A", "full"),
            cc.era_row("B (5-min, from 2025-12-09)", sims["B"], ndays["B"], stamps["B"], hists, "B", "full"),
            cc.era_row("B thinned to 15-min", sims["Bt"], ndays["Bt"], stamps["Bt"], hists, "B", "thin")]
    lags = cc.lag_rows(hists)
    ylds = cc.yield_rows([sims["A"], sims["B"]], len(have))
    units = []
    for u in sorted(med):
        units.append({"unit": u, "kind": acc_all.units[u]["kind"], "m_all": med[u],
                      "m_A": meds["A"].get(u), "m_B": meds["B"].get(u), "m_B_thin": meds["Bt"].get(u)})

    write_csv(os.path.join(a.out_dir, "cad_eras.csv"), eras)
    write_csv(os.path.join(a.out_dir, "cad_lags.csv"), lags,
              ["era", "cadence", "kind", "minutes", "n", "median_shortfall"])
    write_csv(os.path.join(a.out_dir, "cad_yield.csv"), ylds)
    write_csv(os.path.join(a.out_dir, "cad_units.csv"), units,
              ["unit", "kind", "m_all", "m_A", "m_B", "m_B_thin"])
    out = {"preregistration": "hsl-cad", "plan": "docs/cadence-plan.md", "job": JOB, "plan_check": plan,
           "started_utc": started, "finished_utc": dt.datetime.now(h1.UTC).isoformat(), "data": data_note,
           "hsl2_check": check, "measured": v, "checks": scores, "brier": b, "brier_n": nb, "coin_brier": 0.25,
           "reported": reported, "eras": eras}
    with open(os.path.join(a.out_dir, "cad.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# hsl-cad results (machine-written, job %s)" % JOB, "",
             "Days fed %d of %d (era A %d, era B %d). Plan public before analysis: %s (SHA-256 %s)." % (
                 len(have), len(days), ndays["A"], ndays["B"], plan["plan_public_before_analysis"],
                 plan["plan_sha256_local"]),
             "hsl-2 rebuilt and matches the published totals: %s." % check["matches_published_hsl2"], "",
             "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, s in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, s["value"], s["n"], s["p_stated"], word[s["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (b, nb), "",
              "Measured: " + json.dumps(v), "", "Reported: " + json.dumps(reported), "",
              "| set | days | stamps/day | counted MWh | delivered/counted | little absorbed share | not-lost share |"
              " wind k2 median (min) | solar k2 median (min) |",
              "|---|---|---|---|---|---|---|---|---|"]
    for r in eras:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s (%s) | %s (%s) |" % (
            r["set"], r["days"], r["mean_stamps_per_day"], r["counted_mwh"], r["delivered_over_counted"],
            r["little_absorbed_share_of_counted"], r["little_not_lost_share"], r["WIND_k2_median_shortfall"],
            r["WIND_k2_mean_minutes"], r["PVGR_k2_median_shortfall"], r["PVGR_k2_mean_minutes"]))
    with open(os.path.join(a.out_dir, "cad.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
