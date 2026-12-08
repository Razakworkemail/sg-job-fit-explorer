/* SG Job Fit Explorer. 100% client-side. Reads data/listings.json (coded flags, no text) and
   recomputes everything in the browser whenever the form changes. No network calls except that
   one JSON file and the Chart.js library; nothing is stored. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => (n == null ? "–" : Math.round(n).toLocaleString("en-SG"));
  const money = (n) => (n == null ? "–" : "S$" + Math.round(n).toLocaleString("en-SG"));
  const pct = (a, b) => (b ? (100 * a / b).toFixed(1) + "%" : "–");
  const popbits = (m) => { let c = 0; while (m) { c += m & 1; m >>>= 1; } return c; };
  function quant(arr, q) {
    if (!arr.length) return null;
    const a = arr.slice().sort((x, y) => x - y), pos = (a.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
    return a[lo] + (a[hi] - a[lo]) * (pos - lo);
  }
  const median = (a) => quant(a, 0.5);
  const COL = { match: "#107c10", below: "#e8a33d", blocked: "#d2d0ce", only: "#a4262c", multi: "#e6a5a8", direct: "#01b8aa", agency: "#f2c811" };

  let D = null, R = [], GATE = 0;
  const charts = {};
  const state = { sortFam: "match", sortSec: "match" };

  // ------------------------------------------------------------------ load
  fetch("data/listings.json", { cache: "no-cache", credentials: "omit" })
    .then((r) => r.json())
    .then((d) => { D = d; init(); })
    .catch(() => { $("headline").textContent = "Could not load the data file (data/listings.json)."; });

  function init() {
    const cols = D.columns;
    R = D.rows.map((a) => { const o = {}; cols.forEach((c, i) => (o[c] = a[i])); return o; });
    D.dims.skills.forEach((s, i) => { if (s.gate) GATE |= 1 << i; });
    buildForm();
    $("profile").addEventListener("input", recompute);
    $("profile").addEventListener("change", recompute);
    $("profile").addEventListener("submit", (e) => e.preventDefault());
    $("sortFam").addEventListener("change", (e) => { state.sortFam = e.target.value; recompute(); });
    $("sortSec").addEventListener("change", (e) => { state.sortSec = e.target.value; recompute(); });
    $("btnReset").addEventListener("click", () => { setProfile({}); });
    $("ex1").addEventListener("click", () => setProfile({ edu: 2, years: 3, skills: ["Excel", "Power BI / Tableau / dashboards"] }));
    $("ex2").addEventListener("click", () => setProfile({ edu: 3, years: 6, skills: ["SQL", "Python"] }));
    renderStatic();
    setProfile({});
  }

  // ------------------------------------------------------------------ form
  function chip(container, group, idx, label, checked, neg) {
    const l = document.createElement("label");
    l.className = "chip" + (neg ? " neg" : "");
    const i = document.createElement("input");
    i.type = "checkbox"; i.dataset.group = group; i.dataset.idx = idx; i.checked = !!checked;
    const s = document.createElement("span"); s.textContent = label;
    l.appendChild(i); l.appendChild(s); container.appendChild(l);
  }
  function buildForm() {
    $("fEdu").innerHTML = D.dims.edu.map((e, i) => `<option value="${i}">${esc(e)}</option>`).join("");
    D.dims.skills.forEach((s, i) => chip($(s.gate ? "chipsGate" : "chipsCore"), "skill", i, s.name));
    D.dims.langs.forEach((l, i) => chip($("chipsLang"), "lang", i, l));
    D.dims.certs.forEach((c, i) => chip($("chipsCert"), "cert", i, c));
    D.dims.families.forEach((f, i) => chip($("chipsFam"), "fam", i, f));
    D.dims.sectors.forEach((s, i) => chip($("chipsSector"), "sec", i, s, false, true));
    D.dims.emp.forEach((e, i) => chip($("chipsEmp"), "emp", i, e, i < 2));
  }
  function setProfile(p) {
    $("fEdu").value = p.edu != null ? p.edu : 2;
    $("fYears").value = p.years != null ? p.years : 2;
    $("fStretch").value = "0"; $("fSalary").value = 0; $("fUnknownPay").checked = true;
    $("fStatus").value = "0"; $("fShift").checked = true; $("fDrive").checked = false;
    $("fPoster").value = ""; $("fSource").value = ""; $("fStrict").checked = false; $("fDedupe").checked = true;
    const want = new Set(p.skills != null ? p.skills : ["Excel"]);
    document.querySelectorAll("#profile input[data-group]").forEach((i) => {
      const g = i.dataset.group, k = +i.dataset.idx;
      i.checked = g === "skill" ? want.has(D.dims.skills[k].name) : g === "emp" ? k < 2 : false;
    });
    recompute();
  }
  function readProfile() {
    const p = {
      edu: +$("fEdu").value, years: Math.max(0, +$("fYears").value || 0), stretch: +$("fStretch").value,
      minSal: Math.max(0, +$("fSalary").value || 0), unk: $("fUnknownPay").checked, status: +$("fStatus").value,
      shiftOK: $("fShift").checked, drive: $("fDrive").checked, strict: $("fStrict").checked, dedupe: $("fDedupe").checked,
      poster: $("fPoster").value, source: $("fSource").value, skills: 0, langs: 0, certs: 0, emp: 0,
      fams: new Set(), excl: new Set(),
    };
    document.querySelectorAll("#profile input[data-group]:checked").forEach((i) => {
      const k = +i.dataset.idx;
      switch (i.dataset.group) {
        case "skill": p.skills |= 1 << k; break;
        case "lang": p.langs |= 1 << k; break;
        case "cert": p.certs |= 1 << k; break;
        case "emp": p.emp |= 1 << k; break;
        case "fam": p.fams.add(k); break;
        case "sec": p.excl.add(k); break;
      }
    });
    return p;
  }

  // ------------------------------------------------------------------ matching logic
  function blockers(r, p) {
    const b = [];
    const needEdu = p.strict ? Math.max(r.edu_pref, r.edu_decl) : r.edu_req;
    if (needEdu > p.edu) b.push("edu");
    if ((r.years == null ? 0 : r.years) > p.years + p.stretch) b.push("yrs");
    let m = (p.strict ? r.lang_any : r.lang_req) & ~p.langs;
    for (let i = 0; m; i++, m >>>= 1) if (m & 1) b.push("lang:" + i);
    m = (p.strict ? r.sk_any : r.sk_req) & GATE & ~p.skills;
    for (let i = 0; m; i++, m >>>= 1) if (m & 1) b.push("skill:" + i);
    m = (p.strict ? r.cert_any : r.cert_req) & ~p.certs;
    for (let i = 0; m; i++, m >>>= 1) if (m & 1) b.push("cert:" + i);
    if ((p.strict ? r.drive >= 1 : r.drive === 2) && !p.drive) b.push("drive");
    if (r.shift && !p.shiftOK) b.push("shift");
    if (r.sg_only > 0 && (p.status === 2 || (p.status === 1 && r.sg_only === 2))) b.push("cit");
    return b;
  }
  function keyInfo(k) {
    if (k === "edu") return { label: "Education level", type: "fixed" };
    if (k === "yrs") return { label: "Years of experience", type: "fixed" };
    if (k === "drive") return { label: "Driving licence", type: "fixed" };
    if (k === "shift") return { label: "Shift work", type: "fixed" };
    if (k === "cit") return { label: "Citizen / PR-only ads", type: "fixed" };
    const [t, i] = k.split(":");
    if (t === "skill") return { label: D.dims.skills[+i].name, type: "skill" };
    if (t === "cert") return { label: D.dims.certs[+i], type: "cert" };
    return { label: D.dims.langs[+i], type: "lang" };
  }
  function payOK(r, p) {
    if (!p.minSal) return true;
    return r.sal_max == null ? p.unk : r.sal_max >= p.minSal;
  }
  function stats(list) {
    const n = list.length;
    let fit = 0, match = 0, below = 0;
    const mins = [], maxs = [], mids = [];
    for (const e of list) {
      if (e.ok) { fit++; if (e.pay) match++; else below++; }
      if (e.ok && e.pay && e.r.sal_max != null) { mins.push(e.r.sal_min); maxs.push(e.r.sal_max); mids.push((e.r.sal_min + e.r.sal_max) / 2); }
    }
    return { n, fit, match, below, blocked: n - fit, fitRate: n ? fit / n : null, nPay: mids.length,
             medMin: median(mins), medMax: median(maxs), medMid: median(mids) };
  }
  function sortGroups(groups, mode) {
    const g = groups.slice();
    const small = (x) => x.s.n < 10;
    g.sort((a, b) => {
      if (mode === "fit") { if (small(a) !== small(b)) return small(a) ? 1 : -1; return (b.s.fitRate || 0) - (a.s.fitRate || 0); }
      if (mode === "pay") { const x = a.s.medMid, y = b.s.medMid; if ((x == null) !== (y == null)) return x == null ? 1 : -1; return (y || 0) - (x || 0); }
      return b.s.match - a.s.match || b.s.fit - a.s.fit;
    });
    return g;
  }

  // ------------------------------------------------------------------ main recompute
  let pending = false;
  function recompute() { if (pending) return; pending = true; requestAnimationFrame(() => { pending = false; compute(); }); }

  function compute() {
    const p = readProfile();
    const base = [];
    for (const r of R) {
      if (p.dedupe && r.dup) continue;
      if (p.source !== "" && r.source !== +p.source) continue;
      if (!(r.emp & p.emp)) continue;
      const bl = blockers(r, p);
      base.push({ r, bl, ok: bl.length === 0, pay: payOK(r, p) });
    }
    const secOK = (e) => !p.excl.has(e.r.sector);
    const famOK = (e) => p.fams.size === 0 || p.fams.has(e.r.family);
    const posOK = (e) => p.poster === "" || e.r.agency === +p.poster;
    const U = base.filter((e) => secOK(e) && famOK(e) && posOK(e));
    const S = stats(U);
    const nMcf = U.filter((e) => e.r.source === 0).length, nLi = U.length - nMcf;

    // blockers among listings that otherwise meet your preferences and pay minimum
    const P = U.filter((e) => !e.ok && e.pay);
    const total = {}, only = {};
    P.forEach((e) => e.bl.forEach((k) => { total[k] = (total[k] || 0) + 1; if (e.bl.length === 1) only[k] = (only[k] || 0) + 1; }));
    const bkeys = Object.keys(total).sort((a, b) => (only[b] || 0) - (only[a] || 0) || total[b] - total[a]);

    // skills to learn next: greedy, by extra matching jobs unlocked
    const cands = [];
    D.dims.skills.forEach((s, i) => { if (s.gate && !(p.skills >> i & 1)) cands.push("skill:" + i); });
    D.dims.certs.forEach((c, i) => { if (!(p.certs >> i & 1)) cands.push("cert:" + i); });
    D.dims.langs.forEach((l, i) => { if (!(p.langs >> i & 1)) cands.push("lang:" + i); });
    const alone = (k) => P.reduce((n, e) => n + (e.bl.length > 0 && e.bl.every((x) => x === k) ? 1 : 0), 0);
    const learned = new Set(), order = []; let cum = 0;
    let rem = cands.slice();
    for (let step = 0; step < 8 && rem.length; step++) {
      let best = null, bg = 0;
      for (const c of rem) {
        let g = 0;
        for (const e of P) if (e.bl.every((x) => learned.has(x) || x === c) && !e.bl.every((x) => learned.has(x))) g++;
        if (g > bg || (g === bg && g > 0 && best && (total[c] || 0) > (total[best] || 0))) { bg = g; best = c; }
      }
      if (!best || bg === 0) break;
      learned.add(best); cum += bg; order.push({ k: best, gain: bg, cum, alone: alone(best), total: total[best] || 0 });
      rem = rem.filter((x) => x !== best);
    }

    // family / sector / agency groups
    const famBase = base.filter((e) => secOK(e) && posOK(e));
    const fams = D.dims.families.map((name, i) => ({ name, i, s: stats(famBase.filter((e) => e.r.family === i)) })).filter((g) => g.s.n > 0);
    const secBase = base.filter((e) => famOK(e) && posOK(e));
    const secs = D.dims.sectors.map((name, i) => ({ name, i, s: stats(secBase.filter((e) => e.r.sector === i)) })).filter((g) => g.s.n > 0 && !p.excl.has(g.i));
    const agBase = base.filter((e) => secOK(e) && famOK(e));
    const ags = [["Direct employers", 0], ["Agencies", 1]].map(([name, v]) => ({ name, i: v, s: stats(agBase.filter((e) => e.r.agency === v)) }));

    // skill match among matching jobs
    let have = 0, ask = 0, nm = 0;
    U.forEach((e) => { if (e.ok && e.pay && e.r.sk_any) { have += popbits(e.r.sk_any & p.skills); ask += popbits(e.r.sk_any); nm++; } });

    // pay histogram
    const edges = [2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000, 12000];
    const labels = ["<2k", "2–3k", "3–4k", "4–5k", "5–6k", "6–7k", "7–8k", "8–9k", "9–10k", "10–12k", "12k+"];
    const hMatch = new Array(11).fill(0), hBelow = new Array(11).fill(0), mids = [];
    U.forEach((e) => {
      if (!e.ok || e.r.sal_max == null) return;
      const mid = (e.r.sal_min + e.r.sal_max) / 2; let b = edges.findIndex((x) => mid < x); if (b < 0) b = 10;
      if (e.pay) { hMatch[b]++; mids.push(mid); } else hBelow[b]++;
    });

    render({ p, U, S, nMcf, nLi, P, total, only, bkeys, order, fams, secs, ags, have, ask, nm, labels, hMatch, hBelow, mids });
  }

  // ------------------------------------------------------------------ rendering
  function table(head, rows, leftCols) {
    const L = new Set(leftCols || [0]);
    return `<table><thead><tr>${head.map((h, i) => `<th scope="col" class="${L.has(i) ? "l" : ""}">${esc(h)}</th>`).join("")}</tr></thead><tbody>` +
      rows.map((r) => `<tr>${r.map((c, i) => `<td class="${L.has(i) ? "l" : ""}">${c}</td>`).join("")}</tr>`).join("") + `</tbody></table>`;
  }
  function chart(id, cfg) {
    if (typeof Chart === "undefined") return;
    if (charts[id]) { charts[id].data = cfg.data; charts[id].options = cfg.options; charts[id].update("none"); return; }
    charts[id] = new Chart($(id).getContext("2d"), cfg);
  }
  const axis = { ticks: { font: { size: 11 } }, grid: { color: "#edebe9" } };
  function hStacked(labels, sets, xTitle) {
    return { type: "bar", data: { labels, datasets: sets },
      options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: { x: { stacked: true, ...axis, title: { display: !!xTitle, text: xTitle, font: { size: 11 } }, beginAtZero: true }, y: { stacked: true, ticks: { font: { size: 11 }, autoSkip: false }, grid: { display: false } } } } };
  }
  function stackSets(groups) {
    return [
      { label: "Matching jobs", data: groups.map((g) => g.s.match), backgroundColor: COL.match },
      { label: "Fit, but pay below your minimum", data: groups.map((g) => g.s.below), backgroundColor: COL.below },
      { label: "Blocked by a requirement", data: groups.map((g) => g.s.blocked), backgroundColor: COL.blocked },
    ];
  }
  const rng = (a, b) => `${money(a)}–${fmt(b)}`;
  const payTxt = (s) => (s.nPay >= 3 ? rng(s.medMin, s.medMax) : "–");
  function groupRows(groups) {
    return groups.map((g) => [esc(g.name) + (g.s.n < 10 ? ' <span class="tag fixed">n&lt;10</span>' : ""), fmt(g.s.n), pct(g.s.fit, g.s.n), fmt(g.s.match), payTxt(g.s), fmt(g.s.nPay)]);
  }
  const GH = ["", "Listings", "Fit rate", "Matching", "Median posted pay (min–max)", "n with pay"];

  function render(x) {
    const { p, S } = x;
    // headline + KPIs
    const blkTop = x.bkeys[0];
    const topLabel = blkTop ? keyInfo(blkTop).label : "None";
    $("headline").textContent = S.n === 0
      ? "No listings match your preferences. Loosen the job type, sector or role filters."
      : `${fmt(S.fit)} of ${fmt(S.n)} listings (${pct(S.fit, S.n)}) are open to you, and ${fmt(S.match)} of those meet your pay minimum.`;
    const noPay = x.U.filter((e) => e.ok && e.pay && e.r.sal_max == null).length;
    const kp = (cls, h, v, note, small) => `<article class="kpi ${cls}"><h3>${h}</h3><p class="val${small ? " small" : ""}">${v}</p><p class="note">${note}</p></article>`;
    $("kpis").innerHTML =
      kp("", "Listings considered", fmt(S.n), `MCF ${fmt(x.nMcf)} · LinkedIn ${fmt(x.nLi)}`) +
      kp("g", "Your fit rate", pct(S.fit, S.n), `${fmt(S.fit)} listings do not require anything you lack`) +
      kp("g", "Matching jobs", fmt(S.match), p.minSal ? `fit + pay ≥ ${money(p.minSal)} (${fmt(noPay)} show no salary)` : `fit; ${fmt(noPay)} show no salary`) +
      kp("", "Median posted pay", S.nPay >= 3 ? rng(S.medMin, S.medMax) : "n/a", `matching jobs with a salary (n=${fmt(S.nPay)})`, true) +
      kp("a", "Biggest single blocker", esc(topLabel), blkTop ? `alone blocks ${fmt(x.only[blkTop] || 0)} listings; named in ${fmt(x.total[blkTop])}` : "nothing blocks you here", true) +
      kp("", "Skill match", x.ask ? pct(x.have, x.ask) : "n/a", x.ask ? `of skill mentions in your ${fmt(x.nm)} matching JDs are skills you ticked` : "tick skills to see this", false);

    // families / sectors
    const fs = sortGroups(x.fams, state.sortFam);
    $("famHint").textContent = `n = ${fmt(fs.reduce((a, g) => a + g.s.n, 0))} listings. Role family comes from job-title keywords. ${p.fams.size ? "Your target families are used for the headline numbers; this chart shows all families." : ""}`;
    chart("cFam", hStacked(fs.map((g) => (p.fams.size && p.fams.has(g.i) ? "★ " : "") + g.name), stackSets(fs), "Listings"));
    $("tFam").innerHTML = table(["Role family"].concat(GH.slice(1)), groupRows(fs));
    const ss = sortGroups(x.secs, state.sortSec);
    $("secHint").textContent = `n = ${fmt(ss.reduce((a, g) => a + g.s.n, 0))} listings. Sector rules reused from the original market scan (title, company and category keywords).`;
    chart("cSec", hStacked(ss.map((g) => g.name), stackSets(ss), "Listings"));
    $("tSec").innerHTML = table(["Sector"].concat(GH.slice(1)), groupRows(ss));

    // blockers
    const top = x.bkeys.slice(0, 10);
    $("blkHint").textContent = x.P.length
      ? `Among the ${fmt(x.P.length)} listings that meet your preferences and pay minimum but are blocked. "Only blocker" = fixing just this one would open the listing.`
      : "No blocked listings in view.";
    chart("cBlk", { type: "bar",
      data: { labels: top.map((k) => keyInfo(k).label), datasets: [
        { label: "Only blocker (fix this one and the job opens)", data: top.map((k) => x.only[k] || 0), backgroundColor: COL.only, stack: "a" },
        { label: "Blocks together with something else", data: top.map((k) => x.total[k] - (x.only[k] || 0)), backgroundColor: COL.multi, stack: "a" }] },
      options: hStacked([], []).options });
    charts.cBlk.options.scales.x.title = { display: true, text: "Listings", font: { size: 11 } };
    charts.cBlk.update("none");
    $("tBlk").innerHTML = table(["Blocker", "Type", "Only blocker", "Blocks in total", "% of blocked"],
      x.bkeys.map((k) => { const i = keyInfo(k); return [esc(i.label), `<span class="tag ${i.type}">${i.type === "fixed" ? "fixed" : i.type}</span>`, fmt(x.only[k] || 0), fmt(x.total[k]), pct(x.total[k], x.P.length)]; }), [0, 1]);

    // learn next
    $("learnHint").textContent = x.order.length
      ? `Learned in this order, each step adds the extra matching jobs shown (greedy; ${fmt(x.P.length)} blocked listings considered).`
      : "Nothing to unlock with skills: remaining blockers are education, experience or other fixed requirements.";
    chart("cLearn", { type: "bar",
      data: { labels: x.order.map((o, i) => `${i + 1}. ${keyInfo(o.k).label}`), datasets: [
        { label: "Extra matching jobs in this order", data: x.order.map((o) => o.gain), backgroundColor: COL.match },
        { label: "On its own (no other new skill)", data: x.order.map((o) => o.alone), backgroundColor: "#9ac79a" }] },
      options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: { x: { ...axis, beginAtZero: true, title: { display: true, text: "Listings unlocked", font: { size: 11 } } }, y: { ticks: { font: { size: 11 }, autoSkip: false }, grid: { display: false } } } } });
    $("tLearn").innerHTML = x.order.length ? table(["#", "Learn", "Type", "Extra jobs (in order)", "Cumulative", "On its own", "In blocked ads"],
      x.order.map((o, i) => { const k = keyInfo(o.k); return [String(i + 1), esc(k.label), `<span class="tag ${k.type}">${k.type}</span>`, "+" + fmt(o.gain), fmt(o.cum), "+" + fmt(o.alone), fmt(o.total)]; }), [0, 1, 2]) : "<p>No skill, certification or language would unlock listings on its own.</p>";

    // pay
    const m = x.mids;
    $("payHint").textContent = m.length
      ? `n = ${fmt(m.length)} matching jobs with a posted monthly salary (midpoint of range). Median midpoint ${money(median(m))}; middle half ${rng(quant(m, 0.25), quant(m, 0.75))}.`
      : "No matching jobs with a posted salary in view (LinkedIn pages carry no salary).";
    chart("cPay", { type: "bar",
      data: { labels: x.labels, datasets: [
        { label: "Matching jobs", data: x.hMatch, backgroundColor: COL.match },
        { label: "Fit, but pay below your minimum", data: x.hBelow, backgroundColor: COL.below }] },
      options: { responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } } },
        scales: { x: { stacked: true, ...axis, title: { display: true, text: "Monthly salary midpoint (S$)", font: { size: 11 } }, grid: { display: false } }, y: { stacked: true, ...axis, beginAtZero: true, title: { display: true, text: "Listings", font: { size: 11 } } } } } });
    $("tPay").innerHTML = table(["Midpoint (S$/month)", "Matching", "Fit, pay below min"], x.labels.map((l, i) => [l, fmt(x.hMatch[i]), fmt(x.hBelow[i])]));

    // agency vs direct
    const ag = x.ags;
    const am = ag[1].s.match, dm = ag[0].s.match;
    $("agHint").textContent = `Matching jobs: ${fmt(am)} from agencies (${pct(am, am + dm)}), ${fmt(dm)} direct (${pct(dm, am + dm)}). Agency status is an estimate from the poster name.`;
    chart("cAg", hStacked(ag.map((g) => g.name), stackSets(ag), "Listings"));
    $("tAg").innerHTML = table(["Posted by"].concat(GH.slice(1)), groupRows(ag));
    $("tPost").innerHTML = table(["Poster", "Type", "Listings"], D.top_posters.map((t) => [esc(t.name), esc(t.type), fmt(t.n)]), [0, 1]);
  }

  // ------------------------------------------------------------------ static text (counts from the data itself)
  function renderStatic() {
    const cnt = (f) => R.reduce((n, r) => n + (f(r) ? 1 : 0), 0);
    const nM = cnt((r) => r.source === 0), nL = R.length - nM;
    const nSal = cnt((r) => r.sal_max != null), nDup = cnt((r) => r.dup);
    $("aboutList").innerHTML = [
      `<strong>Sample.</strong> ${fmt(R.length)} listings: ${fmt(nM)} from MyCareersFuture (posted 2 Nov – 2 Dec 2026) and ${fmt(nL)} public LinkedIn job pages (18 Nov – 2 Dec 2026). ${fmt(nDup)} are repeat postings (same company and title); they are counted once by default.`,
      `<strong>Not the whole market.</strong> The listings came from keyword searches aimed at business-analyst, operations, analyst, coordinator, planning and similar roles (about 40 searches). Roles outside those searches (for example nursing, teaching, construction trades) are mostly missing, so a high fit rate here does not mean the whole market is open to you.`,
      `<strong>Snapshot of about one month.</strong> It says nothing about trends and goes out of date.`,
      `<strong>Keyword-based detection.</strong> Education, skills, languages, certifications, licence and shift work are read from job-ad wording with keyword rules, not by a person. Some jobs will be wrongly blocked or wrongly open. A job ad is also not a hiring rule: employers often interview people who miss a requirement. Treat "blocked" as "the ad asks for it", not "you would be rejected".`,
      `<strong>Salary.</strong> Only MyCareersFuture shows salary: ${fmt(nSal)} of ${fmt(R.length)} listings have a usable monthly range (placeholders such as $1 and hourly or intern pay are removed). LinkedIn listings have none, so they are counted as "no salary" and can only be filtered out by turning off that option.`,
      `<strong>Years of experience</strong> come from the MyCareersFuture "minimum years" field, or are parsed from the LinkedIn text; when an ad states none, no requirement is assumed.`,
      `<strong>Strict mode</strong> additionally counts "preferred / an advantage" items and the employer's declared MCF minimum qualification as requirements.`,
      `<strong>Not advice.</strong> Counts are listings, not people or openings, and one posting can cover several vacancies.`,
    ].map((s) => `<li>${s}</li>`).join("");
    const c = (f) => fmt(cnt(f));
    const rel = [
      ["Education level", "Wording in the JD (degree / diploma / Nitec / master's, with 'or equivalent' and 'preferred' handled); MCF also has an employer-declared minimum, used in strict mode", c((r) => r.edu_req > 0) + " ask for at least Nitec", "Medium-high"],
      ["Years of experience", "MCF 'minimum years' field; LinkedIn parsed from text", c((r) => r.years != null) + " state a number", "High (MCF), medium (LinkedIn)"],
      ["Tools and technical skills (" + D.dims.skills.filter((s) => s.gate).length + ")", "Tool and skill names in the JD; required vs preferred from nearby wording and 'Good to have' headings", c((r) => r.sk_req & GATE) + " name a required tool/skill", "Medium-high; a name can appear in a different sense"],
      ["Core skills (" + D.dims.skills.filter((s) => !s.gate).length + ")", "Competency words such as UAT, requirements, project management, stakeholder, reporting. They often describe duties, and appear in most JDs", c((r) => r.sk_any & ~GATE & 0xffff) + " mention one", "Low as a filter, so used only for the skill-match figure"],
      ["Mandarin", "Mandarin / Chinese-speaking / bilingual wording", c((r) => r.lang_req & 1) + " require it, " + c((r) => (r.lang_any & 1) && !(r.lang_req & 1)) + " prefer it", "High"],
      ["Japanese", "Japanese / JLPT", c((r) => r.lang_req & 2) + " require it", "Medium (small sample)"],
      ["Certifications (7)", "Certificate names (PMP, PRINCE2, ITIL, CPA/ACCA/CA, Six Sigma, CISSP/CISA/CISM, Scrum)", c((r) => r.cert_any) + " mention one, " + c((r) => r.cert_req) + " as required", "High for the name; medium for required vs preferred ('or equivalent' is missed)"],
      ["Driving licence", "Class 3 / driving licence / own transport", c((r) => r.drive === 2) + " require, " + c((r) => r.drive === 1) + " prefer", "High for the mention"],
      ["Shift work", "Shift / rotating shift / shift allowance wording", c((r) => r.shift) + " mention shifts", "Medium-high; 'day shift' lines are also flagged"],
      ["Citizen / PR only", "'Singaporeans only', 'SC/PR only' style wording", c((r) => r.sg_only > 0) + " restrict", "High when found; most restricted ads probably do not say so"],
      ["Role family", "Keywords in the job title (not published)", c((r) => r.family === D.dims.families.length - 1) + " fall in no family", "Medium; one title can fit two families"],
      ["Sector", "Keyword rules on title, company and category from the original market scan; insurance by company name / category", "all listings", "Medium"],
      ["Agency vs direct", "Poster name keywords, LinkedIn industry and a manually reviewed list", c((r) => r.agency) + " agency", "Medium (an estimate)"],
      ["Salary", "Employer-declared monthly range (MCF)", c((r) => r.sal_max != null) + " have one", "High where shown"],
    ];
    $("tRel").innerHTML = table(["Field", "How it is detected", "Listings with the signal", "Reliability"], rel.map((r) => [esc(r[0]), esc(r[1]), esc(r[2]), esc(r[3])]), [0, 1, 2, 3]);
    document.querySelectorAll("#tRel td").forEach((td) => td.classList.add("wrap"));
    if (typeof Chart === "undefined") { $("headline").insertAdjacentHTML("afterend", '<p class="hint">Charts could not load (Chart.js CDN is blocked); tables below still work. Open the "Show as table" sections.</p>'); }
  }
})();
