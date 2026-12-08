"""Fetch public MyCareersFuture job details (description + minimumYearsExperience)
for every listing in Linda's rows.json. Read-only public API; caches one JSON per uuid.
Usage: python3 scripts/fetch_mcf_details.py [--workers 6]
"""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

SRC = "/workspace/linkedin-market-scan/rows.json"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw_mcf_details")
os.makedirs(OUT, exist_ok=True)
rows = json.load(open(SRC))

def get(u):
    f = os.path.join(OUT, u + ".json")
    if os.path.exists(f) and os.path.getsize(f) > 500:
        return "cached"
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"https://api.mycareersfuture.gov.sg/v2/jobs/{u}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            b = urllib.request.urlopen(req, timeout=30).read()
            json.loads(b)
            open(f, "wb").write(b)
            return "ok"
        except Exception as e:
            err = str(e); time.sleep(2 + attempt * 2)
    return "ERR " + err

import collections
c = collections.Counter()
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(get, [r["uuid"] for r in rows]):
        c[r.split()[0]] += 1
print(dict(c))
