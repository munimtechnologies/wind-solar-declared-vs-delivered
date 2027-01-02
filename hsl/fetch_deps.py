# SPDX-License-Identifier: Apache-2.0
"""Makes the program's published modules importable for the cadence check (hsl-cad).

In a clone of the repository the modules sit next to this file and nothing is fetched. In a sealed
job whose folder holds only the new files, they are downloaded once from the commit that released
v0.2.0 (392417877eceeb201fd8d41f46c8469f4c0d14ce), so the code that runs is exactly the code that
was published and graded.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.
"""
import os
import sys
import tempfile
import urllib.request

COMMIT = "392417877eceeb201fd8d41f46c8469f4c0d14ce"
BASE = ("https://raw.githubusercontent.com/munimtechnologies/wind-solar-declared-vs-delivered/%s/hsl/"
        % COMMIT)
MODULES = ("sced_parse.py", "prereg.py", "hsl1_core.py", "hsl2_core.py", "hsl3_core.py")
UA = {"User-Agent": "mv2-wind-solar-hsl/1.0 (MV2 of Munim, Inc.; mv2@munimtech.com)"}
HERE = os.path.dirname(os.path.abspath(__file__))


def _put_first(d):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)


def ensure():
    """Returns the folder the modules are imported from (and puts it first on sys.path)."""
    if all(os.path.exists(os.path.join(HERE, m)) for m in MODULES):
        _put_first(HERE)
        return HERE
    d = os.path.join(tempfile.gettempdir(), "hsl-deps-" + COMMIT[:12])
    os.makedirs(d, exist_ok=True)
    for m in MODULES:
        p = os.path.join(d, m)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            continue
        req = urllib.request.Request(BASE + m, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        tmp = p + ".part"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, p)
    _put_first(d)
    return d
