"""Keyword / clause based detection of what a job description (JD) asks for.

Everything here works on JD text and returns small codes. The text itself is never published.
Statuses: 'req' (asked for, no softening word nearby), 'pref' (mentioned as preferred / an advantage /
good-to-have, or sits under a 'Good to have' style heading).  Builds on the clause logic of the
original job-market-dashboard classifier (requirements.py) and adds section-heading awareness.
"""
import re
from requirements import DEG, DIP_ALT, NOT_REQ, SOFT, HARD, clauses, _clause_soft_only

def _soft_near(cl, start, end):
    """Is a softening word (preferred / advantage / a plus ...) tied to the mention at cl[start:end]?
    Same idea as requirements._soft_near but looks a little further right and reads the word that follows
    the soft word from the full clause ('preferably in <field>' modifies the field, not the requirement)."""
    after = cl[end:end + 60]
    before = cl[max(0, start - 25):start]
    sa = re.search(SOFT, after, re.I)
    ha = re.search(HARD, after, re.I)
    if sa and (not ha or sa.start() < ha.start()):
        tail = cl[end + sa.end(): end + sa.end() + 6]
        if not re.match(r"\s*(in|from)\b", tail, re.I):
            return True
    return bool(re.search(SOFT, before, re.I) and not re.search(HARD, before, re.I))


# ------------------------------------------------------------------ section headings
SOFT_HEAD = re.compile(r"(good|nice)[- ]to[- ]have|preferred|desirable|added advantage|\bbonus\b|plus points?|advantageous|"
                       r"an advantage|a plus|nice[- ]to[- ]haves?|set you apart|extra mile", re.I)
HARD_HEAD = re.compile(r"requirement|qualification|must[- ]have|what (we|you)|who (you|we) are|about you|your profile|"
                       r"responsibilit|job (scope|description)|key (duties|result)|duties|the role|role (overview|summary)|"
                       r"we offer|benefits|about (us|the|your)|minimum|essential|mandatory|you will|you bring|your role|"
                       r"what you.ll|scope of work|job summary|company|education|certification|skills?\b|experience|competenc|"
                       r"knowledge|languages?\b|technical|attributes|profile|looking for|ideal candidate|candidate|summary|"
                       r"description|overview|location|working hours|how to apply|apply|why join|why you", re.I)


def sectioned_clauses(text):
    """Yield (clause, section) where section is 'soft' under a Good-to-have style heading, else 'hard'."""
    section = "hard"
    for line in text.split("\n"):
        ln = line.strip()
        if not ln:
            continue
        head, rest = ln, ""
        if ":" in ln[:60]:
            head, rest = ln.split(":", 1)
        header_like = len(head) <= 70 and not re.search(r"[.;]$", head.strip()) and len(head.split()) <= 9
        if header_like and (not rest.strip() or ln.endswith(":") or ":" in ln[:60]):
            if SOFT_HEAD.search(head):
                section = "soft"
            elif HARD_HEAD.search(head) or (ln.endswith(":") and len(head.split()) <= 7):
                section = "hard"
        for cl in clauses(ln):
            yield cl, section


def classify2(text, pat):
    """'req' / 'pref' / None for a regex (used for skills, languages, certifications, licence)."""
    hits = []
    for cl, sec in sectioned_clauses(text):
        for m in pat.finditer(cl):
            soft = sec == "soft" or _soft_near(cl, m.start(), m.end()) or _clause_soft_only(cl, pat)
            hits.append("pref" if soft else "req")
    if "req" in hits:
        return "req"
    return "pref" if hits else None

# ------------------------------------------------------------------ education
MASTER_PHRASE = re.compile(r"master[’']s(?: degree| level| qualification)?|masters? degree|master of (?:science|arts|business|engineering|laws|public|philosophy|education|computing)|\bmsc\b|\bpost-?graduate (?:degree|qualification|diploma|certificate|studies)|\bmba\b|\bph\.?d\b(?= (?:degree|in |holder|qualification|or |and |/))|\bdoctorate\b", re.I)
OLEVEL = re.compile(r"\bgce\b|\b[on]\s*[-\"“”'’‘]*\s*levels?\b|secondary (?:school )?(?:education|qualification|certificate)|\bpsle\b|high school", re.I)
DIP_WORD = re.compile(r"\bdiploma\b|\bpoly\b|polytechnic", re.I)
NITEC = re.compile(r"nitec|\bite\b(?! (hub|college))|\bite cert", re.I)
EQUIV = re.compile(r"equivalent (practical |relevant |work |working |professional )?experience|(degree|bachelor[’']?s?)(\s*\([^)]{0,40}\))?\s*(holder)?\s*(/|or|and/or)\s*(an |any )?equivalent"
                   r"|equivalent qualification|tertiary qualification|equivalent combination|commensurate experience|in lieu", re.I)


def education(text):
    """Return (req, pref): 0 none/O-level, 1 Nitec/Higher Nitec, 2 diploma, 3 degree, 4 master's+."""
    req = pref = 0
    for cl, sec in sectioned_clauses(text):
        mdip, mnit = DIP_WORD.search(cl), NITEC.search(cl)
        cl2 = MASTER_PHRASE.sub(" ", cl)
        mmas = cl2 != cl
        if mmas and re.search(r"\byears?\b", cl) and re.search(r"\bor\b[^.]{0,25}master", cl, re.I):
            continue          # 'N years' OR 'a Master's degree + M years' is an alternative route, not a master's requirement
        mdeg = DEG.search(cl2)
        if not (mdip or mnit or mmas or mdeg):
            continue
        levels = []
        if OLEVEL.search(cl): levels.append(0)
        if mnit: levels.append(1)
        if mdip: levels.append(2)
        if mdeg or mmas:
            w = cl
            if (mdeg or mmas) and (EQUIV.search(w) or NOT_REQ.search(w)) and not re.search(r"non[- ]degree", w, re.I):
                levels.append(2)
            levels.append(4 if (mmas and not mdeg) else 3)
        lvl = min(levels)
        first = (mdip or mnit or mdeg or MASTER_PHRASE.search(cl))
        soft = sec == "soft" or bool(NOT_REQ.search(cl)) or _soft_near(cl, first.start(), first.end())
        if soft:
            pref = max(pref, lvl)
        else:
            req = max(req, lvl)
    return req, max(req, pref)

MCF_EQA_LEVEL = {}
for c in ("01", "03", "11", "21", "23", "31", "32", "33", "39", "N9", "NR", "X"): MCF_EQA_LEVEL[c] = 0
for c in ("41", "42", "43", "47", "48", "49"): MCF_EQA_LEVEL[c] = 1
for c in ("51", "52", "61", "62", "63", "64", "65", "69"): MCF_EQA_LEVEL[c] = 2
MCF_EQA_LEVEL["70"] = 3
for c in ("81", "83", "91", "92"): MCF_EQA_LEVEL[c] = 4

# ------------------------------------------------------------------ languages
LANGS = [
    ("Mandarin", r"mandarin|chinese[- ]speaking|speak(?:ing)? chinese|written chinese|(?:english|spoken|written)\s*(?:and|/|&)\s*chinese|chinese\s*(?:and|/|&)\s*english|bilingual[^\n.]{0,40}(?:mandarin|chinese)|(?:mandarin|chinese)[^\n.]{0,40}bilingual"),
    ("Japanese", r"\bjapanese\b|\bjlpt\b|\bnihongo\b"),
]
# ------------------------------------------------------------------ certifications
CERTS = [
    ("PMP", r"\bpmp\b|project management professional"),
    ("PRINCE2", r"prince ?2"),
    ("ITIL", r"\bitil\b"),
    ("CPA / ACCA / CA", r"\bcpa\b|\bacca\b|chartered accountant|\bicaew\b|\bca ?\(singapore\)|\bca/cpa|\bcima\b"),
    ("Six Sigma", r"six sigma|lean six"),
    ("Security cert (CISSP / CISA / CISM)", r"\bcissp\b|\bcisa\b|\bcism\b"),
    ("Scrum / Agile cert (CSM / PSM / SAFe)", r"scrum master|\bcsm\b|\bpsm\b|safe agilist|\bcspo\b|\bpspo\b"),
]
# ------------------------------------------------------------------ licence, shifts, citizenship
DRIVE = re.compile(r"driving licen[cs]e|driver.s licen[cs]e|class [2-5][a-z]?\b[^.\n]{0,12}licen[cs]e|licen[cs]e class [2-5]|own (transport|vehicle|car)\b|\bcar owner\b", re.I)
SHIFT = re.compile(r"\b(?:rotating|rotational|rostered|night|day|morning|evening|afternoon|split|3|three|2|two|12[- ]hour)[- ](?:rotating )?shifts?\b|\bshift (?:work|allowance|basis|pattern|schedule|roster|rotation|duty|duties|hours|timings?)\b"
                   r"|\bwork(?:ing)? (?:on |in )?(?:rotating |rotational )?shifts?\b|\bshifts?\b[^.\n]{0,25}(?:weekends?|public holidays?)|(?:willing|able|open|ready)[^.\n]{0,30}\bshifts?\b|\bshift ?(?:s)? (?:work|job)", re.I)
SG_ONLY = re.compile(r"(?:singapore citizens?|singaporeans?|\bsc\b|\bsc/pr\b|\bpr\b|permanent residents?)[^.\n]{0,40}\bonly\b|\bonly[^.\n]{0,30}(?:singapore citizens?|singaporeans?|\bsc/pr\b|permanent residents?)|open (?:to|for) (?:only )?singapore|limited to singapore|work eligibility:?\s*singapore", re.I)
PR_OK = re.compile(r"\bpr\b|permanent resident|sc/pr", re.I)


def sg_only(text):
    """0 = no restriction found, 1 = Singapore citizens / PRs only, 2 = citizens only."""
    lvl = 0
    for cl, _ in sectioned_clauses(text):
        for m in SG_ONLY.finditer(cl):
            w = cl[max(0, m.start() - 20): m.end() + 40]
            if re.search(r"only shortlisted|only (suitable|selected|successful|qualified) ", w, re.I):
                continue
            lvl = max(lvl, 1 if PR_OK.search(w) else 2)
    return lvl

# ------------------------------------------------------------------ role families (job-title keywords)
FAMILIES = [
    ("Business analyst", r"business analyst|business analysis|systems? analyst|process analyst|functional analyst|\bba\b|product analyst|solutions? analyst|requirements"),
    ("IT / software / tech", r"software|developer|devops|tester|\bqa\b|quality assurance|\bit\b|system admin|network|cyber|security analyst|cloud|infrastructure|programmer|database|\bux\b|data cent|application|\bsap\b|technical support|digital|technology|solutions? architect|(systems?|data|cloud|support|network|security|software|\bai\b|devops|platform|solutions?|it|test) engineer"),
    ("Data / BI / analytics", r"\bdata\b|\bbi\b|business intelligence|analytics|insights?|reporting|\bmis\b|\bai\b|machine learning|statistic|research analyst|power bi"),
    ("Risk / compliance / legal", r"compliance|\brisk\b|regulatory|\baml\b|\bkyc\b|governance|legal|counsel|surveillance|fraud|sanction"),
    ("Supply chain / logistics / procurement", r"supply chain|logistic|planner|planning|procurement|purchas|sourcing|warehouse|inventory|freight|shipping|chartering|vessel|cargo|export|import|customs|distribution|demand|fleet|\bscm\b"),
    ("Finance / accounting", r"financ|fp&a|account(?!\s*manag)|audit|treasury|payroll|\btax\b|billing|credit|invoice|controller|bookkeep|banking|\bbank\b|investment|trade (support|finance|operations|settlement)|settlement|loan|wealth"),
    ("Project / programme / PMO", r"project|programme|program\b|\bpmo\b|transformation|implementation|change management|scrum"),
    ("Customer service / sales / account", r"customer|\bsales\b|account manag|business development|relationship|client|marketing|service (desk|centre|center|agent|associate)|\bcrm\b|merchandis|retail|concierge|\bbd\b"),
    ("HR / admin / office support", r"\bhr\b|human resource|admin|assistant|secretar|receptionist|clerk|coordinator|talent|recruit|training|executive assistant|office"),
    ("Engineering / technician / operator", r"engineer|operator|production|technician|assembl|machine|mechanic|electrician|maintenance|facilit|supervisor|\bqc\b|quality (control|inspector)|inspector|cleaner|driver|crew|\bm&e\b|manufactur"),
    ("Operations (analyst / executive / manager)", r"operation|\bops\b|service delivery|delivery manager|support|centre|center|executive|officer|specialist|associate|manager|analyst"),
]
FAMILY_RE = [(n, re.compile(p, re.I)) for n, p in FAMILIES]
OTHER_FAMILY = "Other"


def family(title):
    for n, p in FAMILY_RE:
        if p.search(title):
            return n
    return OTHER_FAMILY
