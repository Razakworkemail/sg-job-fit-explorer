import re

DEG = re.compile(r"degree|bachelor|university graduate|undergraduate", re.I)
# Alternatives that let a diploma / experience holder in.
DIP_ALT = re.compile(
    r"diploma|\bpoly\b|polytechnic|\bite\b|nitec|equivalent (practical |relevant |work |working |professional )?experience"
    r"|(degree|bachelor[’']?s?)(\s*\([^)]{0,40}\))?\s*(holder)?\s*(/|or|and/or)\s*(an |any )?equivalent"
    r"|equivalent qualification|tertiary qualification"
    r"|equivalent combination|commensurate experience|in lieu", re.I)
NOT_REQ = re.compile(r"(degree|bachelor)[^.\n]{0,20}(not required|not mandatory|not necessary|not essential)", re.I)

MAND = re.compile(r"mandarin|chinese[- ]speaking|speak(?:ing)? chinese|written chinese|(?:english|spoken|written)\s*(?:and|/|&)\s*chinese|chinese\s*(?:and|/|&)\s*english|bilingual[^\n.]{0,40}(?:mandarin|chinese)|(?:mandarin|chinese)[^\n.]{0,40}bilingual", re.I)
SQL = re.compile(r"\bsql\b|mysql|t-sql|postgres|pl/sql|ms sql|sql server", re.I)

SOFT = r"beneficial|prefer(?:red|ably|ence)?|advantage(?:ous)?|added advantage|a plus|plus point|nice[- ]to[- ]have|good[- ]to[- ]have|bonus|desirable|ideally|would be (?:an? )?(?:plus|advantage)"
HARD = r"requir(?:ed|ement)?|must|essential|mandatory|compulsory"


def clauses(text):
    parts = re.split(r"[\n•●▪◦;]|(?<=[.!?])\s+(?=[A-Z(])|\s[-–]\s", text)
    return [p.strip() for p in parts if p and p.strip()]


def _soft_near(cl, start, end):
    """Is a soft word tied to the mention? Look right after it (e.g. 'Mandarin preferred')
    and just before it (e.g. 'preferably Mandarin')."""
    after = cl[end:end + 45]
    before = cl[max(0, start - 25):start]
    # cut 'after' at next comma-less sentence? keep simple
    soft_after = re.search(SOFT, after, re.I)
    hard_after = re.search(HARD, after, re.I)
    if soft_after and (not hard_after or soft_after.start() < hard_after.start()):
        # 'preferably in <field>' modifies the field, not the requirement
        tail = after[soft_after.end():soft_after.end() + 4]
        if not re.match(r"\s*(in|from)\b", tail, re.I):
            return True
    if re.search(SOFT, before, re.I) and not re.search(HARD, before, re.I):
        return True
    return False


def _clause_soft_only(cl, pat):
    """For language/skill mentions: the clause has a soft word, no hard word, and the
    soft word comes after the first mention of the item in the clause."""
    first = pat.search(cl)
    soft = re.search(SOFT, cl, re.I)
    hard = re.search(HARD, cl, re.I)
    return bool(first and soft and not hard and soft.start() > first.start())


def classify(text, pat, diploma_alt=False):
    hits = []
    for cl in clauses(text):
        for m in pat.finditer(cl):
            if diploma_alt:
                w = cl[max(0, m.start() - 80): m.end() + 80]
                if NOT_REQ.search(w):
                    hits.append('preferred'); continue
                if DIP_ALT.search(w) and not re.search(r"non[- ]degree", w, re.I):
                    # but 'Diploma or Degree ... preferred' -> still open to diploma
                    hits.append('diploma_ok'); continue
            if _soft_near(cl, m.start(), m.end()) or (not diploma_alt and _clause_soft_only(cl, pat)):
                hits.append('preferred')
            else:
                hits.append('required')
    for s in ('required', 'diploma_ok', 'preferred'):
        if s in hits:
            return s
    return None


def flags(text):
    return classify(text, DEG, True), classify(text, SQL), classify(text, MAND)
