# SPDX-License-Identifier: Apache-2.0
"""hsl-1 job: declared (HSL) versus delivered output of every ERCOT wind and solar resource at
uncurtailed moments, from the public 60-Day SCED Disclosure Reports (NP3-965-ER), graded once
against docs/hsl1-plan.md (Pre-registration id: hsl-1).

Order:
 1. take the fixed sample of 203 operating days (prereg.sample_days: every 5th day, 2024-01-24
    to 2026-10-30, as drawn by job hsl1-v1 on 2026-12-29);
 2. use the cached wind/solar rows of those days; download any day the cache lacks (no analysis);
 3. wait until the plan is public on main of munimtechnologies/wind-solar-declared-vs-delivered
    (up to --wait-hours from the job's start); if it is not public by then, analyse anyway and
    record plan_public_before_analysis = false with the plan's SHA-256 (amendment of 2027-01-01);
 4. pass 1 (days in date order), unit medians, pass 2 (adjusted curtailment), grade H1-H7 once.

Job hsl1-v4 (2027-01-01) is hsl1-v3 re-run unchanged: hsl1-v3 was stopped from outside (SIGTERM,
exit 143) about two minutes into pass 1 and wrote no results. The only change is progress logging
so a later stop shows where it happened.

Data: public, no login. MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in
MV2's name. Apache-2.0.

    python hsl1_job.py --data-dir DATA --out-dir OUT [--wait-hours H]
"""
import argparse
import csv
import datetime as dt
import gzip
import io
import json
import os
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sced_parse as sp  # noqa: E402
import hsl1_core as h  # noqa: E402
import prereg  # noqa: E402

JOB = "hsl1-v4"
LISTING_URL = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13052"
DOWNLOAD_URL = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId=%s"
UA = prereg.UA
PLAN_URL = prereg.REPO_RAW + "docs/hsl1-plan.md"
PLAN_TOKEN = "Pre-registration id: hsl-1."
PLAN_LOCAL = os.path.join(HERE, "hsl1-plan.md")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def http_get(url, timeout=300, tries=5):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            log("retry", k + 1, url, e)
            time.sleep(5 * 2 ** k)
    raise last


def parse_listing(obj):
    out = []
    for entry in (obj or {}).get("ListDocsByRptTypeRes", {}).get("DocumentList", []) or []:
        doc = (entry or {}).get("Document") or {}
        name = str(doc.get("ConstructedName", ""))
        doc_id = str(doc.get("DocID", ""))
        publish = str(doc.get("PublishDate", ""))
        if not doc_id.isdigit() or len(publish) < 10 or not name.endswith(".zip"):
            continue
        try:
            dt.date.fromisoformat(publish[:10])
        except ValueError:
            continue
        out.append({"name": name, "doc_id": doc_id, "publish": publish})
    return out


def by_guess_day(items):
    out = {}
    for it in items:
        out.setdefault(sp.guess_op_day(it["publish"]), []).append(it)
    return out


def candidates(by_guess, day):
    """The day's own guess (regular before supplemental, newest first), then neighbouring guesses."""
    def newest_first(lst):
        sup = lambda x: "SUPPLEMENTAL" in x["name"].upper()  # noqa: E731
        reg = sorted([x for x in lst if not sup(x)], key=lambda x: x["publish"], reverse=True)
        sp_ = sorted([x for x in lst if sup(x)], key=lambda x: x["publish"], reverse=True)
        return reg + sp_
    one = dt.timedelta(days=1)
    return newest_first(by_guess.get(day, [])) + newest_first(by_guess.get(day - one, []) + by_guess.get(day + one, []))


def gen_member(zf):
    for info in zf.infolist():
        low = info.filename.lower()
        if "gen_resource_data" in low and low.endswith(".csv"):
            return zf, info
    for info in zf.infolist():
        if info.filename.lower().endswith(".zip"):
            with zf.open(info) as f:
                inner = zipfile.ZipFile(io.BytesIO(f.read()))
            got = gen_member(inner)
            if got:
                return got
    return None


def op_day_of(rows):
    counts = {}
    for r in rows:
        counts[r[8]] = counts.get(r[8], 0) + 1
    if not counts:
        return None
    best = max(sorted(counts), key=lambda k: counts[k])
    return dt.datetime.strptime(best, "%m/%d/%Y").date()


def cache_path(cdir, day):
    return os.path.join(cdir, "irr-%s.csv.gz" % day.isoformat())


def write_compact(path, rows):
    tmp = path + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for r in rows:
            w.writerow(["" if x is None else x for x in r])
    os.replace(tmp, path)


def read_compact(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            rows.append((int(r[0]), r[1], r[2], r[3], sp.to_float(r[4]), sp.to_float(r[5]),
                         sp.to_float(r[6]), r[7], r[8]))
    return rows


def fetch(item):
    data = http_get(DOWNLOAD_URL % item["doc_id"], timeout=900)
    if data[:2] != b"PK":
        raise IOError("not a zip")
    got = gen_member(zipfile.ZipFile(io.BytesIO(data)))
    if not got:
        raise IOError("no generation-resource CSV")
    zf, info = got
    with zf.open(info) as fb:
        rows = list(h.iter_irr_rows(io.TextIOWrapper(fb, encoding="utf-8-sig", newline="")))
    return op_day_of(rows), rows


def download(days, bg, cdir):
    """Cache each wanted day's IRR rows. Returns (have, missing, errors)."""
    tried, errors, missing, have = set(), [], [], []
    for day in days:
        if os.path.exists(cache_path(cdir, day)):
            have.append(day)
            continue
        got = False
        for it in candidates(bg, day):
            if it["doc_id"] in tried:
                continue
            tried.add(it["doc_id"])
            try:
                d, rows = fetch(it)
            except Exception as e:  # noqa: BLE001
                errors.append({"day": day.isoformat(), "posting": it["name"], "error": str(e)[:300]})
                continue
            if d is not None and rows and not os.path.exists(cache_path(cdir, d)):
                write_compact(cache_path(cdir, d), rows)
            time.sleep(1)
            if d == day:
                got = True
                break
        (have if got else missing).append(day)
        if len(have) % 20 == 0 and got:
            log("cached", len(have), "of", len(days), "last", day)
    return have, missing, errors


def write_csv(path, rows, fields=None):
    fields = fields or (list(rows[0].keys()) if rows else ["empty"])
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def ensure_days(cdir):
    """The fixed sample; days the cache lacks are downloaded. Returns (days, have, note)."""
    days = prereg.sample_days()
    lacking = [d for d in days if not os.path.exists(cache_path(cdir, d))]
    postings, missing, errors = None, [], []
    if lacking:
        log("cache lacks", len(lacking), "of", len(days), "days; downloading")
        items = parse_listing(json.loads(http_get(LISTING_URL).decode("utf-8")))
        postings = len(items)
        have, missing, errors = download(days, by_guess_day(items), cdir)
    else:
        have = list(days)
    log("cached", len(have), "missing", len(missing), "errors", len(errors))
    note = {"sample": "fixed: every 5th operating day from 2024-01-24 (203 days), as drawn by hsl1-v1",
            "postings_listed": postings, "days_wanted": len(days), "days_cached": len(have),
            "days_already_cached": len(days) - len(lacking),
            "first_day": days[0].isoformat(), "last_day": days[-1].isoformat(),
            "missing": [d.isoformat() for d in missing], "errors": errors[:100], "error_count": len(errors)}
    return days, have, note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--wait-hours", type=float, default=6.0)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out_dir, exist_ok=True)
    cdir = os.path.join(a.data_dir, "irr")
    os.makedirs(cdir, exist_ok=True)
    started = dt.datetime.now(h.UTC).isoformat()

    days, have, data_note = ensure_days(cdir)
    with open(os.path.join(a.out_dir, "hsl1_data.json"), "w", encoding="utf-8") as fh:
        json.dump(data_note, fh, indent=1)
    if len(have) < 190:
        log("only", len(have), "of", len(days), "sampled days available; nothing analysed")
        return 4

    plan = prereg.gate(PLAN_URL, PLAN_TOKEN, PLAN_LOCAL, t0 + a.wait_hours * 3600, log)
    if not plan["token_in_local_plan"]:
        log("local plan lacks its id; nothing analysed")
        return 3

    fleet = h.Fleet()
    stamps = 0   # distinct SCED time stamps fed (reported: snapshots per day)
    nrows = 0
    for i, day in enumerate(sorted(have), 1):
        rows_d = read_compact(cache_path(cdir, day))
        nrows += len(rows_d)
        stamps += len({r[0] for r in rows_d})
        fleet.feed_day(rows_d)
        rows_d = None
        if i % 25 == 0 or i == len(have):
            log("pass 1:", i, "of", len(have), "days; rows", nrows, "units", len(fleet.units))
    rows, med = h.unit_stats(fleet)
    log("unit stats:", len(rows), "units,", len(med), "rated")
    for i, day in enumerate(sorted(have), 1):
        fleet.adjust_day(read_compact(cache_path(cdir, day)), med)
        if i % 50 == 0 or i == len(have):
            log("pass 2:", i, "of", len(have), "days")
    h.add_adjusted(rows, fleet)
    scores = h.score(fleet, rows)
    b, nb = h.brier(scores)
    rep = h.reported(fleet, rows)
    qrows = h.qse_table(rows)

    write_csv(os.path.join(a.out_dir, "hsl1_units.csv"), rows)
    write_csv(os.path.join(a.out_dir, "hsl1_qse.csv"), qrows)
    write_csv(os.path.join(a.out_dir, "hsl1_months.csv"), rep["months"], ["month", "n", "median_gap_ratio"])
    out = {"preregistration": "hsl-1", "plan": "docs/hsl1-plan.md", "job": JOB, "plan_check": plan,
           "started_utc": started, "finished_utc": dt.datetime.now(h.UTC).isoformat(), "data": data_note,
           "days_fed": fleet.days, "units": len(rows), "rated_units": len(med), "irr_rows_read": nrows,
           "snapshots_per_day": round(stamps / float(fleet.days), 1) if fleet.days else None,
           "predictions": scores, "brier": b, "brier_n": nb, "coin_brier": 0.25,
           "reported": {k: v for k, v in rep.items() if k != "months"}}
    with open(os.path.join(a.out_dir, "hsl1.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# hsl-1 results (machine-written, job %s)" % JOB, "",
             "Days fed %d of %d sampled (%s to %s); IRR units %d, rated %d." % (
                 fleet.days, len(days), data_note["first_day"], data_note["last_day"], len(rows), len(med)),
             "Plan public before analysis: %s (plan SHA-256 %s)." % (
                 plan["plan_public_before_analysis"], plan["plan_sha256_local"]), "",
             "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, v in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, v["value"], v["n"], v["p_stated"], word[v["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (b, nb), "",
              "Reported: " + json.dumps(out["reported"], default=str)]
    with open(os.path.join(a.out_dir, "hsl1.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
