# SPDX-License-Identifier: Apache-2.0
"""Shared by the hsl-1 and hsl-2 jobs: the fixed sample of operating days and the check that a
plan was public before its analysis ran.

The sample is the one job hsl1-v1 drew on 2026-12-29 under hsl-1's rule (every 5th operating day
from the first listed one through the last listed one): 203 days, 2024-01-24 to 2026-10-30. It
is fixed here so a later job reads the same days even though ERCOT's listing moves on.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.
"""
import datetime as dt
import hashlib
import time
import urllib.request

REPO_RAW = "https://raw.githubusercontent.com/munimtechnologies/wind-solar-declared-vs-delivered/main/"
UA = {"User-Agent": "mv2-wind-solar-hsl/1.0 (MV2 of Munim, Inc.; mv2@munimtech.com)"}

FIRST_DAY = dt.date(2024, 1, 24)
STEP = 5
N_DAYS = 203


def sample_days():
    return [FIRST_DAY + dt.timedelta(days=STEP * k) for k in range(N_DAYS)]


def norm_text(raw):
    """Plan text with line endings and trailing blanks normalised, so a hash survives a checkout."""
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.split("\n")).strip() + "\n"


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def gate(url, token, local_path, deadline_ts, log, step_s=600):
    """Wait until `url` serves a plan containing `token`, or until `deadline_ts` (epoch seconds).
    Never raises for network trouble. Returns a record for the results file; the field
    plan_public_before_analysis says whether the plan was seen public before any analysis."""
    with open(local_path, "rb") as fh:
        local = norm_text(fh.read())
    info = {"plan_url": url, "token": token, "token_in_local_plan": token in local,
            "plan_sha256_local": sha256_text(local), "plan_public_before_analysis": False,
            "public_matches_local": None, "checked_utc": None}
    while True:
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                pub = norm_text(r.read())
            if token in pub:
                info["plan_public_before_analysis"] = True
                info["public_matches_local"] = sha256_text(pub) == info["plan_sha256_local"]
                log("plan live:", url, "matches local copy:", info["public_matches_local"])
                break
            log("plan not yet (token missing)")
        except Exception as e:  # noqa: BLE001
            log("plan not yet:", e)
        if time.time() >= deadline_ts:
            log("plan not public by the deadline; analysing under the local plan, flagged as not public")
            break
        time.sleep(step_s)
    info["checked_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    return info
