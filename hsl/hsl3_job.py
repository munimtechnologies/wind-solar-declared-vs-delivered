# SPDX-License-Identifier: Apache-2.0
"""hsl-3 job: how much of Texas's counted wind and solar curtailment is phantom (declared, never
deliverable) or would have been absorbed by even a little storage at the unit? Graded once
against docs/hsl3-plan.md (Pre-registration id: hsl-3).

Reads only the wind/solar rows the hsl-1 job cached from ERCOT's public 60-Day SCED Disclosure
Reports (the fixed sample of 203 operating days); downloads nothing from ERCOT.

Order:
 1. check the cache holds the sampled days (at least 190 of 203, else stop);
 2. wait until the plan is public on main of munimtechnologies/wind-solar-declared-vs-delivered
    (up to --wait-hours); if it is not public by then, analyse anyway and record
    plan_public_before_analysis = false with the plan's SHA-256;
 3. pass 1: hsl-2's pass 1 unchanged (to rebuild each rated unit's median release shortfall
    m_u, checked against the published hsl-2 totals), each unit's capacity proxy, and the
    per-day SCED cadence diagnostic;
 4. pass 2: the battery simulation for every rated unit and sampled day; grade S1-S6 once.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python hsl3_job.py --data-dir DATA --out-dir OUT [--wait-hours H]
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
import sced_parse as sp  # noqa: E402
import hsl1_core as h1  # noqa: E402
import hsl2_core as h2  # noqa: E402
import hsl3_core as h3  # noqa: E402
import prereg  # noqa: E402

JOB = "hsl3-v1"
PLAN_URL = prereg.REPO_RAW + "docs/hsl3-plan.md"
PLAN_TOKEN = "Pre-registration id: hsl-3."
PLAN_LOCAL = os.path.join(HERE, "hsl3-plan.md")
MIN_DAYS = 190
# hsl-2 as graded on 2027-01-01 (job hsl2-v2, data/hsl2-v2/hsl2.json)
HSL2_RATED = 295
HSL2_COUNTED_MWH = 5175104.1
HSL2_ADJUSTED_MWH = 4712152.6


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
    ap.add_argument("--wait-hours", type=float, default=4.0)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out_dir, exist_ok=True)
    cdir = os.path.join(a.data_dir, "irr")
    started = dt.datetime.now(h1.UTC).isoformat()

    days = prereg.sample_days()
    have = [d for d in days if os.path.exists(cache_path(cdir, d))]
    data_note = {"sample": "fixed: every 5th operating day from 2024-01-24 (203 days), cached by the hsl-1 job",
                 "days_wanted": len(days), "days_cached": len(have),
                 "first_day": days[0].isoformat(), "last_day": days[-1].isoformat(),
                 "missing": [d.isoformat() for d in days if d not in set(have)]}
    with open(os.path.join(a.out_dir, "hsl3_data.json"), "w", encoding="utf-8") as fh:
        json.dump(data_note, fh, indent=1)
    log("cached days", len(have), "of", len(days))
    if len(have) < MIN_DAYS:
        log("cache too thin; nothing analysed")
        return 4

    plan = prereg.gate(PLAN_URL, PLAN_TOKEN, PLAN_LOCAL, t0 + a.wait_hours * 3600, log)
    if not plan["token_in_local_plan"]:
        log("local plan lacks its id; nothing analysed")
        return 3

    acc2 = h2.Acc()
    capacc = h3.CapAcc()
    cad = []
    for n, day in enumerate(sorted(have), 1):
        rows = read_compact(cache_path(cdir, day))
        acc2.feed_day(rows)
        capacc.feed_series(h2.unit_series(rows))
        c = h3.cadence(rows)
        c["day"] = day.isoformat()
        cad.append(c)
        rows = None
        if n % 40 == 0 or n == len(have):
            log("pass 1:", n, "of", len(have), "days")
    _, med = h2.unit_stats(acc2)
    caps = capacc.caps()
    log("rated units", len(med), "caps", len(caps))

    sim = h3.Sim(caps, med)
    for n, day in enumerate(sorted(have), 1):
        sim.feed_day(read_compact(cache_path(cdir, day)))
        if n % 40 == 0 or n == len(have):
            log("pass 2:", n, "of", len(have), "days")

    nu, cur, _ = h3.totals(sim)
    check = {"rated_units": len(med), "counted_mwh": round(cur["counted"], 1),
             "delivered_mwh": round(cur["delivered"], 1),
             "published_rated_units": HSL2_RATED, "published_counted_mwh": HSL2_COUNTED_MWH,
             "published_adjusted_mwh": HSL2_ADJUSTED_MWH}
    check["matches_published_hsl2"] = (len(med) == HSL2_RATED
                                       and abs(cur["counted"] - HSL2_COUNTED_MWH) <= 2.0
                                       and abs(cur["delivered"] - HSL2_ADJUSTED_MWH) <= 2.0)
    log("hsl-2 rebuilt:", check)

    scores = h3.score(sim)
    b, nb = h1.brier(scores)
    grid = h3.grid(sim)
    units = h3.unit_rows(sim)
    stamps = [c["stamps"] for c in cad]
    gaps = sorted(c["median_gap_s"] for c in cad if c["median_gap_s"] is not None)
    cadence_note = {"days": len(cad), "mean_stamps_per_day": round(sum(stamps) / float(len(stamps)), 1),
                    "min_stamps": min(stamps), "max_stamps": max(stamps),
                    "median_of_daily_median_gap_s": gaps[(len(gaps) - 1) // 2] if gaps else None,
                    "days_with_gaps_over_400s": sum(1 for c in cad if c["gaps_over_400s"] > 0)}

    write_csv(os.path.join(a.out_dir, "hsl3_units.csv"), units)
    write_csv(os.path.join(a.out_dir, "hsl3_grid.csv"), grid)
    write_csv(os.path.join(a.out_dir, "hsl3_cadence.csv"), cad,
              ["day", "stamps", "median_gap_s", "max_gap_s", "gaps_over_400s"])
    out = {"preregistration": "hsl-3", "plan": "docs/hsl3-plan.md", "job": JOB, "plan_check": plan,
           "started_utc": started, "finished_utc": dt.datetime.now(h1.UTC).isoformat(), "data": data_note,
           "battery": {"power_shares": list(h3.FRACS), "hours": list(h3.HOURS), "little": list(h3.LITTLE),
                       "big": list(h3.BIG), "round_trip_efficiency": h3.ETA, "cap_quantile": h3.CAP_Q},
           "hsl2_check": check, "units_simulated": nu, "unit_days": dict(sim.unit_days),
           "full_days": dict(sim.full_days), "predictions": scores, "brier": b, "brier_n": nb,
           "coin_brier": 0.25, "cadence": cadence_note,
           "little_by_kind": [r for r in grid if (r["power_share"], r["hours"]) == h3.LITTLE]}
    with open(os.path.join(a.out_dir, "hsl3.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# hsl-3 results (machine-written, job %s)" % JOB, "",
             "Days fed %d of %d sampled (%s to %s); rated units simulated %d." % (
                 len(have), len(days), data_note["first_day"], data_note["last_day"], nu),
             "Plan public before analysis: %s (plan SHA-256 %s)." % (
                 plan["plan_public_before_analysis"], plan["plan_sha256_local"]),
             "hsl-2 rebuilt and matches the published totals: %s." % check["matches_published_hsl2"], "",
             "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, v in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, v["value"], v["n"], v["p_stated"], word[v["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (b, nb), "",
              "Cadence: " + json.dumps(cadence_note), "",
              "| kind | power share | hours | absorbed share of counted | not-lost share of counted |",
              "|---|---|---|---|---|"]
    for r in grid:
        lines.append("| %s | %g | %g | %s | %s |" % (r["kind"], r["power_share"], r["hours"],
                                                   r["absorbed_share_of_counted"], r["not_lost_share_of_counted"]))
    with open(os.path.join(a.out_dir, "hsl3.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
