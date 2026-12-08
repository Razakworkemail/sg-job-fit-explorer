# SG Job Fit Explorer

A free, static web page where **you** enter your education, years of experience, skills, languages,
certifications, target roles and minimum salary, and it shows **where you fit best in the Singapore job
market**: your fit rate, the best role families and sectors for you, what blocks you most, which skill to
learn next, pay for your matching jobs, and agency vs direct employers.

It runs **100% in your browser**: no server, no analytics, no cookies, no form submission, nothing stored.
Built by Razak Saleh. Neutral, non-commercial; not career advice.

> Live at https://razakworkemail.github.io/sg-job-fit-explorer/ (data: listings from 2 Nov to 2 Dec 2026).
> To publish: push this folder and set GitHub Pages to *Deploy from a branch → `/docs`*.

![Example: diploma holder, 3 years, Excel + Power BI](screenshot-1.png)

## What you enter (all optional; sensible defaults: Diploma, 2 years, Excel)

| Input | How it is used |
|---|---|
| Highest education (none/O-level, Nitec/Higher Nitec, diploma, degree, master's+) | A listing is blocked if its JD asks for a higher level |
| Years of experience (+ optional "apply even if the job asks 1–2 years more") | Blocked if the listing's minimum years are higher |
| Skills (9 tool/technical chips + 7 core-skill chips) | Tool/technical skills **filter**: a JD that *requires* a tool you did not tick blocks the job. Core skills (UAT, requirements, project management, stakeholder, process improvement, reporting, data analysis) describe duties in most JDs, so they only feed the "skill match" figure |
| Languages: Mandarin, Japanese | Blocked if the JD requires a language you did not tick. Malay, Tamil, Korean, Hindi etc. each appear in under 0.5% of listings, so they are **not** offered |
| Certifications: PMP, PRINCE2, ITIL, CPA/ACCA/CA, Six Sigma, CISSP/CISA/CISM, Scrum/Agile certs | Blocked if the JD requires a certificate you did not tick |
| Driving licence; can do shift work | Blocked when the JD requires a licence / mentions shifts and you said no |
| Work status: citizen / PR / foreigner | Blocked by "Singaporeans only" or "SC/PR only" wording |
| Target role families (11 + Other) | Narrows the headline numbers to the families you pick; the role chart still shows all |
| Minimum monthly salary (+ whether to count jobs with no salary) | A job is "matching" if it fits **and** its posted maximum is ≥ your minimum |
| Exclude sectors (incl. Insurance), job type, agency vs direct, source, strict mode, count repeats once | Preferences / filters |

## What you get (recomputed live)

1. **Headline + KPIs**: listings considered (with MCF / LinkedIn split), your fit rate, number of matching jobs, median posted pay, biggest single blocker, skill match.
2. **Best role families** and **best sectors** (stacked bars: matching / fit but pay below your minimum / blocked) with a table of listings, fit rate, matching count, median posted pay and sample size; sortable by matching jobs, fit rate or median pay.
3. **What is blocking you**: for listings that meet your preferences and pay minimum but are blocked, how many are blocked *only* by each requirement (fix it and the job opens) and how many in total.
4. **Skills to learn next**: a greedy ranking (skills, certificates, languages) by how many extra matching jobs each unlocks, in order, plus the number it unlocks on its own.
5. **Pay distribution** for matching jobs (histogram of salary midpoints, median and middle half).
6. **Agencies vs direct** split of matching jobs, fit rate by poster type, and the top posters of the whole dataset (aggregate counts only).
7. Always visible: sample sizes, caveats and a per-field reliability table.

## How "fit" is decided

For each listing the page computes the list of **blockers** from your answers:

* **Education**: JD-derived minimum level (0 none/O-level, 1 Nitec/Higher Nitec, 2 diploma, 3 degree, 4 master's+) > yours. "Degree or equivalent experience" and "diploma or degree" count as diploma-level (same rule as the original dashboard).
* **Years**: listing minimum years (> yours + stretch). Not stated → no requirement.
* **Languages, tool skills, certifications, licence**: *required* in the JD and not ticked. "Preferred / advantage / good to have" items, and items under a "Good to have" heading, are *not* blockers unless **Strict mode** is on.
* **Shift work / citizenship**: as above.

A listing is **fit** when it has no blockers; **matching** when it is fit and passes your pay minimum. Fit rate = fit ÷ listings considered. Unlock counts and "biggest blocker" only look at blocked listings that already meet your preferences and pay minimum.
Strict mode also counts preferred items and the employer-declared minimum qualification on MyCareersFuture (MCF) as requirements.

## Data and limits

| Source | Listings | Posted |
|---|---|---|
| MyCareersFuture public job listings + its public job-detail API (JD text, minimum years, declared qualification) | 2,424 | 2 Nov – 2 Dec 2026 |
| LinkedIn public guest job pages (JD text only) | 549 | 18 Nov – 2 Dec 2026 |

* Collected by about 40 **targeted keyword searches** (business analyst, operations analyst/executive, supply chain, planning, coordinator, power bi, data centre, maritime, …). It is **not** a random sample of Singapore jobs and roles outside those searches are mostly missing.
* One month snapshot. 117 listings are repeat postings (same source, company and title); they are counted once by default.
* Salary exists only for MCF: 2,385 of 2,973 listings (placeholders such as $1–$2 and hourly/intern amounts removed). LinkedIn listings have none.
* All detection is **keyword / clause based** on ad wording, not a person reading each ad. An ad is not a hiring rule. "Blocked" means "the ad asks for it".
* Role family comes from job-title keywords (titles are not published); sector rules come from the original market scan; agency vs direct is an estimate from the poster name, LinkedIn industry and a manual list.

### Detection reliability (counts are listings out of 2,973)

Spot checks were done by eye on random samples (not a formal accuracy study). "n" is the number of ads I read.

| Field | Signal found | Reliability | Spot check |
|---|---|---|---|
| Education level | 1,635 ask for ≥ Nitec (degree 808, diploma 741, Nitec 72, master's+ 14) | Medium-high | n=26: 25 clearly right, 1 odd (a pay line "Diploma: $17.05/hr"). Early master's rules had many false hits (words like "masters of their craft", "PhD" in an agency name); these were tightened and fixed |
| Years | 2,782 state a number (MCF field; LinkedIn parsed: 358 of 549) | High (MCF) / medium-high (LinkedIn) | n=14 LinkedIn: 14 right (range lower bound used) |
| Tool skills (9) | 1,181 require at least one | Medium-high for names such as SQL, Python, Power BI; a name can appear in another sense (e.g. "Azure SQL") | n=16 SQL ads: 16 plausible (8 required, 8 preferred) |
| Core skills (7) | 2,151 mention one | Low as a filter (generic duty wording), so used only for "skill match" | not used for blocking |
| Mandarin | 122 require, 43 prefer | High | every ad flagged as requiring it was also "required" in the original classifier; 9 original "required" cases became "preferred" because they sit under a Good-to-have heading |
| Japanese | 23 require, 34 mention | Medium (small sample) | |
| Certifications (7) | 198 mention, 115 as required | High for the name; medium for required vs preferred ("or equivalent" not detected) | |
| Driving licence | 59 require, 31 prefer | High for the mention | n=14: 14 plausible |
| Shift work | 185 mention shifts | Medium-high | n=14: 13 right; "Day shift" schedule lines also flagged |
| Citizen / PR only | 34 (14 citizen/PR, 20 citizen-only) | High when found, but small and many restricted ads do not say so | n=20: 18 right before a fix; the 2 false hits were removed |
| Role family | 29 fall in "Other" | Medium | n=~100 titles read; some fit two families |
| Salary | 2,385 have one | High where shown | MCF-declared |

Not added because the JDs give no usable signal: Malay/Tamil/Korean (each < 0.5%), degree *subject*, citizenship quotas other than the strict phrases above.

## Privacy

* 100% client-side. No analytics, no cookies, no form submission, nothing written to local storage (so there is no storage label). A Content-Security-Policy allows only this site and the Chart.js CDN; `connect-src 'self'` and `form-action 'none'`.
* The only third-party request is `chart.js@4.4.7` from jsDelivr (with a Subresource Integrity hash), so jsDelivr sees a normal page request. Self-host that file if you need zero third-party requests.
* The public data (`docs/data/listings.json`, `data/listings_coded.csv`) has **only per-listing numbers/flags**: source, sector code, role-family code, job-type mask, education levels, minimum years, skill / certification / language bitmasks, driving / shift / citizen-only flags, salary min/max, agency flag, repeat flag, posting day.
  **No** job titles, JD text, per-listing company names, URLs, contacts, or anyone's application data. The top-poster table is an aggregate count of listings per poster name.
* `python3 scripts/privacy_scan.py` verifies this (see below). The employer phone number that appears in a job title/URL in the original dashboard's `fact_jobs.csv` (row 896) is not carried over; the scan fails if it appears.

## Rebuild and run

```bash
cd /workspace/eddy/sg-job-fit-explorer
# only if the MCF job-detail cache is missing (about 10-15 minutes; public API)
python3 scripts/fetch_mcf_details.py
python3 scripts/build_public.py      # -> docs/data/listings.json and data/listings_coded.csv
python3 scripts/privacy_scan.py      # must print PASS
python3 -m http.server 8771 --directory docs   # open http://localhost:8771/
```

Python 3 standard library only. Inputs are read from `/workspace/linkedin-market-scan/` (read-only). If `data/raw_mcf_details/` is not here, `build_public.py` reads the cache of the original `job-market-dashboard` folder.

## Files

```
docs/index.html, styles.css, app.js     the static page (GitHub Pages source = /docs)
docs/data/listings.json                  coded per-listing data (about 177 KB)
data/listings_coded.csv                  same data as CSV (for Power BI / Excel)
scripts/pipeline.py                      loading + enrichment copied from job-market-dashboard (RG-specific parts removed)
scripts/requirements.py                  original degree/SQL/Mandarin clause classifier
scripts/detect.py                        education level, languages, certs, licence, shifts, citizen-only, role families
scripts/build_public.py                  builds the public data
scripts/privacy_scan.py                  checks the output for titles, companies, JD text, URLs, e-mails, phones
scripts/agency_overrides.csv             manual agency / direct labels
scripts/fetch_mcf_details.py             downloads public MCF job details
screenshot-1.png, screenshot-2.png       example profiles
```

## Examples

* **Screenshot 1**: Diploma, 3 years, Excel + Power BI.
* **Screenshot 2**: Degree, 6 years, SQL + Python, minimum S$5,000/month.
