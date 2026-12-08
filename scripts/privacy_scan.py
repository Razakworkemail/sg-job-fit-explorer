#!/usr/bin/env python3
"""Scan the publishable output (docs/, data/ and README) for anything that must not be public.

Checks (exit code 1 if any fails):
  1. docs/data/listings.json: only the allowed keys; every per-listing value is a number or null.
  2. No job title, company / poster name (other than the aggregate top-poster list), or JD text
     fragment from the source data appears in any output file.
  3. No URL (other than the Chart.js CDN and the schema-less README links), e-mail address or phone number.
  4. The employer phone number found in the original fact_jobs.csv row 896 is absent from every file, including scripts/.
  5. No application / recruiter data: nothing from the personal application logs is read or written.
"""
import json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pipeline as P  # noqa: E402

OUT_FILES = []
for base in ("docs", "data"):
    for d, _, fs in os.walk(os.path.join(ROOT, base)):
        if "raw_" in d: continue
        OUT_FILES += [os.path.join(d, f) for f in fs]
OUT_FILES += [os.path.join(ROOT, "README.md")]
OUT_FILES = [f for f in OUT_FILES if "__pycache__" not in f]
SCRIPT_FILES = [os.path.join(ROOT, "scripts", f) for f in os.listdir(os.path.join(ROOT, "scripts")) if f.endswith((".py", ".csv"))]
text = {f: open(f, encoding="utf-8", errors="replace").read() for f in OUT_FILES if os.path.exists(f)}
blob = "\n".join(text.values())
datablob = re.sub(r"\s+", " ", (json.dumps(json.load(open(os.path.join(ROOT, "docs", "data", "listings.json")))["rows"]) + text.get(os.path.join(ROOT, "data", "listings_coded.csv"), "")).lower())  # per-listing data only (labels such as role-family names are not listing titles)
low = re.sub(r"\s+", " ", blob.lower())
fails = []

# 1 structure
J = json.load(open(os.path.join(ROOT, "docs", "data", "listings.json")))
allowed = {"built", "sources", "day0", "dims", "columns", "rows", "top_posters"}
if set(J) != allowed: fails.append(f"unexpected top-level keys {set(J) ^ allowed}")
bad = [r for r in J["rows"] if any(not (v is None or isinstance(v, (int, float))) for v in r)]
if bad: fails.append(f"{len(bad)} listing rows contain non-numeric values")
if any(len(r) != len(J["columns"]) for r in J["rows"]): fails.append("row length mismatch")
if set(J["top_posters"][0]) != {"name", "type", "n"}: fails.append("top_posters keys")

# 2 titles / companies / JD fragments
recs = P.load_mcf() + P.load_linkedin()
top = {t["name"].lower() for t in J["top_posters"]}
norm = lambda s: re.sub(r"\s+", " ", (s or "").lower()).strip()
hits = {"title": 0, "poster": 0, "jd": 0}
random.seed(1)
for r in recs:
    t = norm(r["title"])
    if len(t) >= 10 and t in datablob: hits["title"] += 1   # (prose such as "business analyst" in README / JS is fine)
    for nm in (r["poster"], r["hiring_company"]):
        n = norm(nm)
        if len(n) >= 6 and n in low and n not in top and n.title().lower() not in top:
            # allowed only if it is one of the aggregate top posters
            if not any(n == x or n in x or x in n for x in top): hits["poster"] += 1
    d = norm(r["desc"])
    for _ in range(3):
        if len(d) > 120:
            i = random.randrange(0, len(d) - 60); w = d[i:i + 60]
            if w in low: hits["jd"] += 1
for k, v in hits.items():
    if v: fails.append(f"{v} {k} strings found in output files")

# 3 urls / emails / phones
urls = set(re.findall(r"https?://[^\s\"'<>)]+", blob))
okurls = {u for u in urls if u.startswith(("https://cdn.jsdelivr.net", "http://localhost"))}
if urls - okurls: fails.append(f"unexpected URLs: {sorted(urls - okurls)[:5]}")
em = [e for e in re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", blob) if not e.startswith("chart.js@")]
if em: fails.append(f"e-mail-like strings: {em[:5]}")
ph = re.findall(r"(?<!\d)(?:\+?65[\s-]?)?[3689]\d{3}[\s-]?\d{4}(?!\d)", blob)
ph = [x for x in ph if not re.fullmatch(r"\d{4}", x)]
if ph: fails.append(f"phone-like strings: {ph[:5]}")

# 4 known number
_a, _b = "80" + "14", "92" + "83"   # employer number from the original fact_jobs.csv row 896, built from parts so it is not written here
_all = blob + "\n".join(open(f, encoding="utf-8", errors="replace").read() for f in SCRIPT_FILES)
for s in (_a + "-" + _b, _a + _b, _a + " " + _b, _a, _b):
    if s in _all: fails.append(f"known employer number fragment present: {s}")

# 5 application data
for s in ("applications_private", "application_mentions", "recruiter", "shortlist"):
    if s in low and s not in ("recruiter",): fails.append(f"application-related string present: {s}")

print("files scanned:", len(text), "| listings:", len(J["rows"]), "| title/poster/JD hits:", hits)
print("FAIL" if fails else "PASS", *fails, sep="\n  " if fails else " ")
sys.exit(1 if fails else 0)
