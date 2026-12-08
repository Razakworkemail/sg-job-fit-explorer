#!/usr/bin/env python3
"""Shared loading + enrichment code, copied from the job-market-dashboard pipeline
(/workspace/eddy/job-market-dashboard/scripts/prepare.py) with the RG-specific parts removed.
build_public.py imports this module. Read-only on all source data."""
import argparse, collections, csv, html, json, os, re, statistics as st, sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = "/workspace/linkedin-market-scan"
sys.path.insert(0, HERE)
from requirements import flags  # noqa: E402

# ---------------------------------------------------------------- Linda's rules (reused)
def load_linda_rules():
    src = open(os.path.join(SRC, "sector.py")).read().split("if __name__")[0]
    src = src.replace("rows=json.load(open('rows.json'))", "")
    ns = {}
    exec(src, ns)
    return ns["sector"], ns["BL"], ns["ANAL"]

SECTOR, INSURANCE_BL, ANALYST_TITLE = load_linda_rules()

# ---------------------------------------------------------------- helpers
def clean_html(s):
    s = html.unescape(re.sub(r"<(br|/p|/li|/ul|/div)[^>]*>", "\n", s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", s)

def norm_co(s):
    s = (s or "").lower().replace("’", "'")
    s = re.sub(r"\b(pte\.?|ltd\.?|limited|private|singapore|\(s\)|llp|co\.)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def norm_title(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())).strip()

def pct(a, b):
    return round(100.0 * a / b, 1) if b else None

# ---------------------------------------------------------------- agency classification
AGENCY_KW = re.compile(
    r"recruit|staffing|\bpersonnel\b|manpower|employment agency|\bsearch\b|\btalent\b|career consultant|"
    r"human resource|hr consultancy|hr advisory|\bhr services\b|outsourc|\bhunter\b", re.I)

def load_overrides():
    ov = {}
    with open(os.path.join(HERE, "agency_overrides.csv"), newline="") as f:
        for row in csv.DictReader(f):
            ov[row["normalised_company"].strip()] = (row["agency_or_direct"].strip(), row["note"].strip())
    return ov

def poster_type(co, li_industry, overrides):
    n = norm_co(co)
    if n in overrides:
        return overrides[n][0], "manual override"
    if li_industry and re.search(r"Staffing and Recruiting|Human Resources Services", li_industry):
        return "Agency", "LinkedIn industry = Staffing and Recruiting / HR Services"
    if AGENCY_KW.search(n):
        return "Agency", "poster-name keyword"
    return "Direct", "no agency signal"

# ---------------------------------------------------------------- seniority groups
MCF_LEVEL_GROUP = {
    "Fresh/entry level": "Entry / junior", "Non-executive": "Entry / junior", "Junior Executive": "Entry / junior",
    "Executive": "Executive", "Senior Executive": "Senior executive", "Professional": "Senior executive",
    "Manager": "Manager and above", "Middle Management": "Manager and above", "Senior Management": "Manager and above",
}
LI_LEVEL_GROUP = {
    "Internship": "Entry / junior", "Entry level": "Entry / junior", "Associate": "Executive", "Executive": "Executive",
    "Mid-Senior level": "Senior executive", "Director": "Manager and above", "Not Applicable": "Not stated",
}
LEVEL_ORDER = ["Entry / junior", "Executive", "Senior executive", "Manager and above", "Not stated"]

def years_bucket(y):
    if y is None: return "Not stated"
    if y == 0: return "0 (none)"
    if y <= 2: return "1-2"
    if y <= 4: return "3-4"
    if y <= 7: return "5-7"
    return "8+"
YEARS_ORDER = ["0 (none)", "1-2", "3-4", "5-7", "8+", "Not stated"]

# ---------------------------------------------------------------- skills (JD text, both sources)
SKILLS = [
    # name, regex, RG status
    ("Excel", r"\bexcel\b|spreadsheet", "Has (advanced)"),
    ("Power BI / Tableau / dashboards", r"power ?bi|tableau|\bdashboards?\b", "Has (Power BI)"),
    ("UAT / testing", r"\buat\b|user acceptance test", "Has"),
    ("Requirements gathering / BRD", r"requirements? (gathering|elicitation|analysis|document)|\bbrd\b|business requirements", "Has"),
    ("Stakeholder management", r"stakeholder", "Has"),
    ("Process improvement / SOPs", r"process improvement|process mapping|process documentation|\bsops?\b|standard operating procedure|continuous improvement", "Has"),
    ("Reporting / MIS", r"\breporting\b|management reports?|\bmis reports?\b", "Has"),
    ("Data analysis", r"data analy|data analytics", "Has (Excel/Power BI)"),
    ("Project coordination / management", r"project (coordinat|management|tracking)|programme management", "Has"),
    ("SQL", r"\bsql\b|mysql|t-sql|postgres", "Gap (learning)"),
    ("Power Automate / Power Platform", r"power automate|power platform|power apps|power query", "Gap (learning next)"),
    ("Python", r"\bpython\b", "Basic"),
    ("VBA / macros", r"\bvba\b|macros?\b", "Not claimed"),
    ("SAP", r"\bsap\b", "Not claimed"),
    ("Agile / Scrum", r"\bagile\b|\bscrum\b", "Not claimed"),
    ("Jira", r"\bjira\b", "Not claimed"),
]
SKILL_RE = [(n, re.compile(p, re.I), s) for n, p, s in SKILLS]

# ---------------------------------------------------------------- load sources
def load_mcf():
    rows = json.load(open(os.path.join(SRC, "rows.json")))
    allj = json.load(open(os.path.join(SRC, "all.json")))
    det_dir = next(d for d in [os.path.join(ROOT, "data", "raw_mcf_details"), "/workspace/eddy/job-market-dashboard/data/raw_mcf_details"] if os.path.isdir(d))
    out = []
    for r in rows:
        det = json.load(open(os.path.join(det_dir, r["uuid"] + ".json")))
        sq = " ".join((q.get("question") or "") for q in (det.get("screeningQuestions") or []))
        desc = clean_html(det.get("description")) + ("\nScreening question: " + sq if sq else "")
        out.append(dict(
            source="MCF", job_id=r["uuid"], posting_date=r["date"], title=r["title"], poster=r["co"],
            hiring_company=r.get("hc") or "", salary_min=r["mn"], salary_max=r["mx"],
            levels=r["lvl"], employment_types=r["et"], categories=r["cat"],
            skill_tags=[s["skill"] for s in allj[r["uuid"]].get("skills", [])],
            min_years=det.get("minimumYearsExperience"), desc=desc, url=r["url"], li_industry=""))
    return out

def load_linkedin():
    meta = {c["id"]: c for c in json.load(open(os.path.join(SRC, "cand_an.json")))}
    out = []
    for i, c in meta.items():
        s = open(os.path.join(SRC, "jd", f"{i}.html"), encoding="utf-8", errors="replace").read()
        m = re.search(r"show-more-less-html__markup[^>]*>(.*?)</div>", s, re.S)
        desc = clean_html(m.group(1)) if m else ""
        sen = [k.replace("Seniority level", "").strip() for k in c["crit"] if k.startswith("Seniority")]
        ind = [k.replace("Industries", "").strip() for k in c["crit"] if k.startswith("Industries")]
        emp = [k.replace("Employment type", "").strip() for k in c["crit"] if k.startswith("Employment")]
        out.append(dict(
            source="LinkedIn", job_id=i, posting_date=c["date"], title=c["title"], poster=c["co"],
            hiring_company="", salary_min=None, salary_max=None, levels=sen, employment_types=emp,
            categories=ind, skill_tags=[], min_years=None, desc=desc,
            url=f"https://www.linkedin.com/jobs/view/{i}/", li_industry=" and ".join(ind),
            easy_apply=c.get("ea")))
    return out

YRS_RE = re.compile(r"(\d{1,2})\s*(?:\+|\s*[-–—]\s*\d{1,2}|\s+to\s+\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b", re.I)
def years_from_text(desc):
    low = desc.lower(); out = []
    for m in YRS_RE.finditer(low):
        n = int(m.group(1)); ctx = low[max(0, m.start() - 60): m.end() + 60]
        if n > 20: continue
        if re.search(r"look back|over \d+ years|for \d+ years|years of (excellence|history)|anniversary|established|\d+-year (contract|traineeship|programme|program)|year traineeship|bonded|year bond", ctx):
            continue
        if not re.search(r"experience|exp\b|working|relevant|background|track record", ctx):
            continue
        out.append(n)
    return min(out) if out else None

# ---------------------------------------------------------------- enrich
def enrich(recs, overrides):
    dup_counter = collections.Counter((r["source"], norm_co(r["poster"]), norm_title(r["title"])) for r in recs)
    for r in recs:
        rr = dict(title=r["title"], co=r["poster"], hc=r["hiring_company"], cat=r["categories"])
        r["sector"] = SECTOR(rr)
        r["insurance_blocklisted"] = bool(INSURANCE_BL.search(r["poster"] + r["hiring_company"])) or any(
            "Insurance" in c for c in r["categories"])
        r["analyst_type_title"] = bool(ANALYST_TITLE.search(r["title"]))
        r["poster_type"], r["poster_type_basis"] = poster_type(r["poster"], r["li_industry"], overrides)
        lvl = r["levels"][0] if r["levels"] else ""
        r["level"] = lvl or "Not stated"
        r["level_group"] = (MCF_LEVEL_GROUP if r["source"] == "MCF" else LI_LEVEL_GROUP).get(lvl, "Not stated")
        # salary: MCF only; drop placeholders (<500: $1/$2 hidden), hourly and intern/part-time allowances (<1500)
        if r["source"] == "MCF" and r["salary_max"] is not None:
            if r["salary_max"] < 500:
                r["salary_status"] = "Hidden / placeholder"
            elif r["salary_max"] < 1500:
                r["salary_status"] = "Hourly / intern / part-time"
            else:
                r["salary_status"] = "Monthly"
        else:
            r["salary_status"] = "Not available (LinkedIn guest page)"
        ok = r["salary_status"] == "Monthly"
        r["salary_mid"] = (r["salary_min"] + r["salary_max"]) / 2 if ok else None
        r["reaches_5k"] = (r["salary_max"] >= 5000) if ok else None
        r["overlaps_5_6k"] = (r["salary_min"] <= 6000 and r["salary_max"] >= 5000) if ok else None
        # experience years
        if r["source"] == "MCF":
            r["years"] = r["min_years"]; r["years_basis"] = "MCF minimumYearsExperience field"
        else:
            r["years"] = years_from_text(r["desc"]); r["years_basis"] = "parsed from LinkedIn JD text"
        r["years_bucket"] = years_bucket(r["years"])
        # HR filters from JD text
        d, s, m = flags(r["desc"])
        r["degree_status"] = d or "Not mentioned"
        r["sql_status"] = s or "Not mentioned"
        r["mandarin_status"] = m or "Not mentioned"
        r["degree_blocks"] = d == "required"
        r["sql_blocks"] = s == "required"
        r["mandarin_blocks"] = m == "required"
        r["fit_rg"] = not (r["degree_blocks"] or r["sql_blocks"] or r["mandarin_blocks"])
        r["blockers"] = ", ".join(x for x, b in [("Degree", r["degree_blocks"]), ("SQL", r["sql_blocks"]),
                                                 ("Mandarin", r["mandarin_blocks"])] if b) or "None"
        low = r["desc"].lower()
        r["mentions_degree"] = bool(re.search(r"degree|bachelor|university graduate|undergraduate|b\.?sc|diploma or degree", low))
        r["mentions_sql"] = bool(re.search(r"\bsql\b|mysql|t-sql|postgres", low))
        r["mentions_mandarin"] = bool(re.search(r"mandarin|chinese|bilingual", low))
        skills = [n for n, p, _ in SKILL_RE if p.search(r["desc"])]
        r["skills_in_jd"] = skills
        r["possible_duplicate"] = dup_counter[(r["source"], norm_co(r["poster"]), norm_title(r["title"]))] > 1
        r["jd_chars"] = len(r["desc"])
    return recs

