#!/usr/bin/env python3
"""Build docs/data/listings.json (and data/listings_coded.csv) for SG Job Fit Explorer.

Reads (read-only):
  /workspace/linkedin-market-scan/{rows.json,all.json,cand_an.json,jd/*.html,sector.py}
  MCF job details cache (data/raw_mcf_details/ here, else the original dashboard's cache)
Writes ONLY per-listing numeric / coded flags plus aggregate top-poster counts.
No titles, JD text, company names per listing, URLs, contacts or application data are written.
"""
import collections, csv, json, os, re, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pipeline as P      # noqa: E402  (loading + enrichment copied from the original dashboard)
import detect as D        # noqa: E402

DAY0 = date(2026, 11, 1)

SECTORS = ["Data centres", "Maritime / shipping", "Healthcare", "Logistics / supply chain", "FMCG / consumer",
           "Finance ops (non-insurance)", "Public / statutory", "Tech / IT services", "Other / general", "Insurance"]
FAMILIES = [f for f, _ in D.FAMILIES] + [D.OTHER_FAMILY]

# gate = used as a hard filter; core skills are generic and only feed the skill-match figure.
SKILLS = [
    ("Excel", r"(?:ms|microsoft)[ -]?excel|\bexcel\b(?! (?:in|at|under|with|as|and thrive|within)\b)|spreadsheets?|google sheets|vlookup|pivot table", True),
    ("Power BI / Tableau / dashboards", r"power ?bi|tableau|qlik|looker|\bdashboards?\b", True),
    ("SQL", r"\bsql\b|mysql|t-sql|postgres", True),
    ("Python", r"\bpython\b", True),
    ("Power Automate / Power Platform", r"power automate|power platform|power apps", True),
    ("VBA / macros", r"\bvba\b|\bmacros?\b", True),
    ("SAP", r"\bsap\b", True),
    ("UAT / testing", r"\buat\b|user acceptance test", False),
    ("Requirements gathering / BRD", r"requirements? (gathering|elicitation|analysis|document)|\bbrd\b|business requirements", False),
    ("Project coordination / management", r"project (coordinat|management|tracking)|programme management", False),
    ("Agile / Scrum", r"\bagile\b|\bscrum\b", True),
    ("Jira", r"\bjira\b", True),
    ("Stakeholder management", r"stakeholder", False),
    ("Process improvement / SOPs", r"process improvement|process mapping|process documentation|\bsops?\b|standard operating procedure|continuous improvement", False),
    ("Reporting / MIS", r"\breporting\b|management reports?|\bmis reports?\b", False),
    ("Data analysis", r"data analy|data analytics", False),
]
SKILL_RE = [re.compile(p, re.I) for _, p, _ in SKILLS]
CERT_RE = [re.compile(p, re.I) for _, p in D.CERTS]
LANG_RE = [re.compile(p, re.I) for _, p in D.LANGS]
INSURANCE = re.compile(r"insurance|assurance|\baia\b|hsbc life|allianz|prudential|great eastern|manulife|aviva|tokio|msig|\baxa\b|ntuc income", re.I)

COLUMNS = ["source", "sector", "family", "emp", "edu_req", "edu_pref", "edu_decl", "years", "sal_min", "sal_max",
           "agency", "dup", "day", "sk_req", "sk_any", "cert_req", "cert_any", "lang_req", "lang_any",
           "drive", "shift", "sg_only"]


def emp_mask(r):
    m = 0
    for e in r["employment_types"]:
        e = e.lower()
        if "intern" in e or "attach" in e or "volunteer" in e: m |= 8
        elif "part" in e: m |= 4
        elif "contract" in e or "temp" in e or "freelance" in e: m |= 2
        else: m |= 1               # permanent / full-time / other
    return m or 1


def main():
    recs = P.enrich(P.load_mcf() + P.load_linkedin(), P.load_overrides())
    det_dir = next(d for d in [os.path.join(ROOT, "data", "raw_mcf_details"),
                               "/workspace/eddy/job-market-dashboard/data/raw_mcf_details"] if os.path.isdir(d))
    # repeat postings: keep the earliest of each (source, company, title)
    seen, order = set(), sorted(range(len(recs)), key=lambda i: (recs[i]["posting_date"], i))
    dup = {}
    for i in order:
        k = (recs[i]["source"], P.norm_co(recs[i]["poster"]), P.norm_title(recs[i]["title"]))
        dup[i] = 1 if k in seen else 0
        seen.add(k)

    rows, stat = [], collections.Counter()
    posters = collections.Counter(); poster_type = {}
    for i, r in enumerate(recs):
        t = r["desc"]
        insurance = bool(INSURANCE.search(r["poster"] + " " + r["hiring_company"])) or any("Insurance" in c for c in r["categories"])
        sector = SECTORS.index("Insurance") if insurance else SECTORS.index(r["sector"])
        fam = FAMILIES.index(D.family(r["title"]))
        e_req, e_pref = D.education(t)
        decl = 0
        if r["source"] == "MCF":
            decl = D.MCF_EQA_LEVEL.get(str(json.load(open(os.path.join(det_dir, r["job_id"] + ".json"))).get("ssecEqa")), 0)
        sk_req = sk_any = 0
        for b, (rx, (_, _, _)) in enumerate(zip(SKILL_RE, SKILLS)):
            s = D.classify2(t, rx)
            if s: sk_any |= 1 << b
            if s == "req": sk_req |= 1 << b
        c_req = c_any = 0
        for b, rx in enumerate(CERT_RE):
            s = D.classify2(t, rx)
            if s: c_any |= 1 << b
            if s == "req": c_req |= 1 << b
        l_req = l_any = 0
        for b, rx in enumerate(LANG_RE):
            s = D.classify2(t, rx)
            if s: l_any |= 1 << b
            if s == "req": l_req |= 1 << b
        ds = D.classify2(t, D.DRIVE)
        drive = 2 if ds == "req" else 1 if ds == "pref" else 0
        shift = 1 if D.SHIFT.search(t) else 0
        sgo = D.sg_only(t)
        ok = r["salary_status"] == "Monthly"
        yrs = r["years"]
        y, m, d = map(int, r["posting_date"].split("-"))
        rows.append([0 if r["source"] == "MCF" else 1, sector, fam, emp_mask(r), e_req, e_pref, decl,
                     None if yrs is None else int(yrs), int(r["salary_min"]) if ok else None,
                     int(r["salary_max"]) if ok else None, 1 if r["poster_type"] == "Agency" else 0, dup[i],
                     (date(y, m, d) - DAY0).days, sk_req, sk_any, c_req, c_any, l_req, l_any, drive, shift, sgo])
        if not dup[i]:
            posters[r["poster"].strip()] += 1; poster_type[r["poster"].strip()] = r["poster_type"]

    # top posters: aggregate counts only (names of employers / agencies, no per-listing link)
    top = [{"name": n.title() if n.isupper() else n, "type": poster_type[n], "n": c}
           for n, c in posters.most_common(15)]
    out = {
        "built": "2026-12-08",
        "sources": {"MCF": {"label": "MyCareersFuture", "from": "2026-11-02", "to": "2026-12-02"},
                    "LinkedIn": {"label": "LinkedIn (public guest pages)", "from": "2026-11-18", "to": "2026-12-02"}},
        "day0": DAY0.isoformat(),
        "dims": {
            "sectors": SECTORS, "families": FAMILIES,
            "skills": [{"name": n, "gate": g} for n, _, g in SKILLS],
            "certs": [n for n, _ in D.CERTS], "langs": [n for n, _ in D.LANGS],
            "emp": ["Permanent / full-time", "Contract / temporary", "Part-time", "Internship / volunteer"],
            "edu": ["No formal / O-level", "Nitec / Higher Nitec", "Diploma", "Degree", "Master's or higher"],
        },
        "columns": COLUMNS, "rows": rows, "top_posters": top,
    }
    os.makedirs(os.path.join(ROOT, "docs", "data"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "data", "listings.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "listings_coded.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(COLUMNS); w.writerows(rows)
    print("wrote", len(rows), "listings;", os.path.getsize(os.path.join(ROOT, "docs", "data", "listings.json")), "bytes")


if __name__ == "__main__":
    main()
