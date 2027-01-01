# SPDX-License-Identifier: Apache-2.0
"""hsl-2 job: when curtailment lifts, do ERCOT wind and solar units reach the power they declared
while curtailed? Graded once against docs/hsl2-plan.md (Pre-registration id: hsl-2).

Reads only the wind/solar rows that the hsl-1 job cached from the public 60-Day SCED Disclosure
Reports (the fixed sample of 203 operating days); it downloads nothing from ERCOT.

Order:
 1. check the cache holds the sampled days (at least 190 of 203, else stop);
 2. wait until the plan is public on main of munimtechnologies/wind-solar-declared-vs-delivered
    (up to --wait-hours); if it is not public by then, analyse anyway and record
    plan_public_before_analysis = false with the plan's SHA-256;
 3. pass 1 (events, release-lag profile and curtailed energy), unit medians, pass 2 (adjusted
    curtailment), grade R1-R6.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python hsl2_job.py --data-dir DATA --out-dir OUT [--wait-hours H] [--cache-wait-hours C]
"""
import argparse
import datetime as dt
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hsl1_core as h1  # noqa: E402
import hsl1_job as j1  # noqa: E402
import hsl2_core as h2  # noqa: E402
import prereg  # noqa: E402

PLAN_URL = prereg.REPO_RAW + "docs/hsl2-plan.md"
PLAN_TOKEN = "Pre-registration id: hsl-2."
PLAN_LOCAL = os.path.join(HERE, "hsl2-plan.md")
MIN_DAYS = 190


def cached_days(cdir):
    return [d for d in prereg.sample_days() if os.path.exists(j1.cache_path(cdir, d))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--wait-hours", type=float, default=6.0)
    ap.add_argument("--cache-wait-hours", type=float, default=0.0)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out_dir, exist_ok=True)
    cdir = os.path.join(a.data_dir, "irr")
    started = dt.datetime.now(h1.UTC).isoformat()

    days = prereg.sample_days()
    have = cached_days(cdir)
    while len(have) < len(days) and time.time() < t0 + a.cache_wait_hours * 3600:
        j1.log("cache holds", len(have), "of", len(days), "days; waiting for the hsl-1 job to fill it")
        time.sleep(600)
        have = cached_days(cdir)
    data_note = {"sample": "fixed: every 5th operating day from 2024-01-24 (203 days), cached by the hsl-1 job",
                 "days_wanted": len(days), "days_cached": len(have),
                 "first_day": days[0].isoformat(), "last_day": days[-1].isoformat(),
                 "missing": [d.isoformat() for d in days if d not in set(have)]}
    with open(os.path.join(a.out_dir, "hsl2_data.json"), "w", encoding="utf-8") as fh:
        json.dump(data_note, fh, indent=1)
    j1.log("cached days", len(have), "of", len(days))
    if len(have) < MIN_DAYS:
        j1.log("cache too thin; nothing analysed")
        return 4

    plan = prereg.gate(PLAN_URL, PLAN_TOKEN, PLAN_LOCAL, t0 + a.wait_hours * 3600, j1.log)
    if not plan["token_in_local_plan"]:
        j1.log("local plan lacks its id; nothing analysed")
        return 3

    acc = h2.Acc()
    for n, day in enumerate(sorted(have)):
        acc.feed_day(j1.read_compact(j1.cache_path(cdir, day)))
        if (n + 1) % 40 == 0:
            j1.log("pass 1:", n + 1, "days")
    rows, med = h2.unit_stats(acc)
    for day in sorted(have):
        acc.adjust_day(j1.read_compact(j1.cache_path(cdir, day)), med)
    h2.add_adjusted(rows, acc)
    scores = h2.score(acc, rows)
    b, nb = h1.brier(scores)
    rep = h2.reported(acc, rows)

    j1.write_csv(os.path.join(a.out_dir, "hsl2_units.csv"), rows)
    out = {"preregistration": "hsl-2", "plan": "docs/hsl2-plan.md", "plan_check": plan,
           "started_utc": started, "finished_utc": dt.datetime.now(h1.UTC).isoformat(), "data": data_note,
           "days_fed": acc.days, "units": len(rows), "rated_units": len(med),
           "predictions": scores, "brier": b, "brier_n": nb, "coin_brier": 0.25, "reported": rep}
    with open(os.path.join(a.out_dir, "hsl2.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# hsl-2 results (machine-written)", "",
             "Days fed %d of %d sampled (%s to %s); IRR units %d, rated %d." % (
                 acc.days, len(days), data_note["first_day"], data_note["last_day"], len(rows), len(med)),
             "Plan public before analysis: %s (plan SHA-256 %s)." % (
                 plan["plan_public_before_analysis"], plan["plan_sha256_local"]), "",
             "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, v in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, v["value"], v["n"], v["p_stated"], word[v["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (b, nb), "",
              "Reported: " + json.dumps(rep, default=str)]
    with open(os.path.join(a.out_dir, "hsl2.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
