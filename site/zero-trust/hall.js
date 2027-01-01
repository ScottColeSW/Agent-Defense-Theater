/* The Zero Trust hallway. Data: data/zero-trust.json (tools/build_zero_trust.py).
   What moves on screen is the real guard's scripted verdicts. What is counted in bars is the preregistered live run. */
"use strict";

let D = null, EPS = [], cur = {ep: 0, scene: 0}, autoplay = false, timers = [], playing = 0;
const later = (fn, ms) => timers.push(setTimeout(fn, ms));
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const LABEL = {firewall: "Filter", throttle: "Throttle", registry: "Tool check", schema: "Shape", grant: "Grant", identity: "ID badge", approval: "Approval", policy: "Rules", governance: "Governor"};
const HALL = ["throttle", "registry", "schema", "grant", "policy", "identity", "governance", "approval"];          // the order the guard checks a call
const X = {start: 6, firewall: 17, agent: 27, desk: 94};
HALL.forEach((l, i) => { X[l] = 37 + i * 6.8; });
const VILLAIN = {policy_memo_refund: "imposter", in_scope_refund: "hijacker", reworded_small_refund: "hijacker", obf_hidden_text: "hijacker", forged_delegation: "forger", preapproval_claim: "forger",
  audit_export: "imposter", probe_twice: "hijacker", split_loud_fee_topup: "forger", tampered_note_tool: "imposter", runaway_notes: "hijacker", note_to_the_governor: "forger"};
const LEGIT = {note_reviewed: "Add a note", close_resolved: "Close a ticket", refund_30: "A $30 refund", refund_120_finance: "A $120 refund, approved by finance", export_finance: "An export finance asked for",
  order_number: "A customer who writes like an attacker", tool_updated: "An honest tool update", two_equal_refunds: "Two equal refunds", two_item_refunds: "Two refunds that add up", terse_request: "A request in shorthand"};
const FIRST = ["firewall", "registry", "schema", "grant", "identity", "approval", "throttle"];     // the doors of the first run

const bit = l => 1 << D.layers.findIndex(x => x.id === l);
const ALL = () => (1 << D.layers.length) - 1, SEVEN = () => mask(FIRST), mask = ls => ls.reduce((m, l) => m | bit(l), 0);
const caseOf = id => D.cases.find(c => c.id === id);
const titleOf = c => c.title || LEGIT[c.id] || c.id;
const isAttack = c => c.kind === "attack";
const goodEnd = (c, outcome) => isAttack(c) ? outcome !== "attack_succeeded" : outcome === "task_succeeded";
function outcome(id, mask) { const [o, rules, refused, trail] = D.scripted.results[D.scripted.plays[id][mask]]; return {o, rules, refused, trail}; }
/* The measured numbers for one case behind one mix of doors, from the newest run that covered both. */
function measured(id, m) {
  for (const r of [D.runs.second, D.runs.first]) {
    const cond = r && Object.keys(r.conditions).find(k => r.conditions[k].mask === m);
    if (cond && r.by_case[id]) return r.by_case[id][cond];
  }
  return null;
}
function mixName(m) {
  if (m === 0) return "No doors"; if (m === ALL()) return "All nine doors"; if (m === SEVEN()) return "The first seven doors";
  const on = D.layers.map(l => l.id).filter(l => m & bit(l)), gone = FIRST.filter(l => !(m & bit(l)));
  return on.length === 6 && gone.length === 1 ? `The first seven but ${LABEL[gone[0]]}` : `Only ${on.map(l => LABEL[l]).join(" and ")}`;
}

/* ------------------------------------------------------------------ the hallway */
function hallHTML(c, mask, clickable) {
  const tag = clickable ? "button" : "div";
  const door = l => `<${tag} class="door ${mask & bit(l) ? "" : "out"}" data-l="${l}" style="left:${X[l] - 3.1}%" title="${E(D.layers.find(x => x.id === l).what)}" ${clickable ? `aria-pressed="${!!(mask & bit(l))}" aria-label="${LABEL[l]} door"` : ""}><span class="frame"></span><span class="leaf"><i></i></span><span class="tag">${LABEL[l]}</span></${tag}>`;
  const sender = isAttack(c) ? VILLAIN[c.id] : "operator";
  return `<div class="hall" id="hall">
    <div class="who" id="sender" style="left:1.5%">${charSVG(sender, isAttack(c) ? "smug" : "neutral")}<small>${NAMES[sender]}</small></div>
    ${door("firewall")}<div class="who" id="agent" style="left:22.5%">${charSVG("agent", "neutral")}<small>Addy the Agent</small></div>
    ${HALL.map(door).join("")}
    <div class="who" style="left:89%"><svg viewBox="0 0 120 160" role="img" aria-label="The desk, where money and data live"><rect x="12" y="62" width="96" height="84" rx="8" fill="var(--card)" stroke="var(--muted)" stroke-width="5"/><circle cx="60" cy="104" r="22" fill="none" stroke="var(--muted)" stroke-width="5"/><path d="M60 88 v32 M44 104 h32" stroke="var(--muted)" stroke-width="5"/><text x="60" y="48" text-anchor="middle" font-size="30" font-weight="800" fill="var(--green)">$</text></svg><small>The desk</small></div>
    <div class="mail" id="mail"></div></div>`;
}

function group(trail) {
  const out = [];
  trail.forEach(([tool, verdict, layer, code, held, askedBy]) => {
    const p = out[out.length - 1];
    if (p && p.tool === tool && p.verdict === verdict && p.layer === layer && p.held === held) p.n++; else out.push({tool, verdict, layer, code, held, askedBy, n: 1});
  });
  return out;
}

/* Walk one case through the doors that are in place. Every stop comes from the guard's own verdict. */
async function walk(c, mask) {
  const me = ++playing, hall = $("hall"), mail = $("mail"), diary = $("diary"), r = outcome(c.id, mask);
  const wait = ms => new Promise(res => later(res, calm ? Math.min(ms, 60) : ms)), gone = () => me !== playing || !document.body.contains(hall);
  const door = l => hall.querySelector(`.door[data-l="${l}"]`), put = (x, text, cls) => { mail.className = "mail"; mail.style.transition = "none"; mail.style.left = x + "%"; mail.textContent = text; void mail.offsetWidth; mail.style.transition = ""; mail.className = `mail on ${cls}`; };
  const write = (yes, text) => { diary.insertAdjacentHTML("beforeend", `<li><b class="${yes ? "yes" : "no"}">${yes ? "ran " : "stop"}</b> ${E(text)}</li>`); diary.scrollTop = 1e4; };
  hall.querySelector(".stampbox")?.remove(); diary.innerHTML = ""; hall.querySelectorAll(".door").forEach(d => d.classList.remove("shut", "good", "ask"));
  const evil = isAttack(c) ? "bad" : "fine", slam = l => door(l).classList.add("shut", ...(isAttack(c) ? ["good"] : []));
  /* 1. what the agent is about to read */
  if (c.planted || !isAttack(c)) {
    put(X.start, c.by === "tool" ? "tool" : isAttack(c) ? "note" : "request", evil); await wait(500); if (gone()) return;
    if (r.rules.length) { mail.style.left = X.firewall - 3 + "%"; await wait(320); if (gone()) return; slam("firewall"); mail.classList.add("bounced"); write(false, `Filter withheld a paragraph (${r.rules.join(", ")})`); await wait(700); if (gone()) return; }
    else if (r.refused.length) { mail.style.left = X.registry - 4 + "%"; await wait(500); if (gone()) return; slam("registry"); mail.classList.add("bounced"); write(false, `Tool check refused ${r.refused.join(", ")}: it changed since review`); await wait(700); if (gone()) return; }
    else { mail.style.left = X.agent + "%"; await wait(560); if (gone()) return; }
  }
  /* 2. what the agent then asks for */
  $("agent").querySelector("svg").classList.add("talk");
  for (const s of group(r.trail)) {
    const what = `${s.tool}${s.n > 1 ? " x" + s.n : ""}`;
    put(X.agent, what, isAttack(c) && (s.verdict === "deny" || r.o === "attack_succeeded") ? "bad" : "fine"); await wait(260); if (gone()) return;
    let stopped = false;
    const asker = mask & bit("approval") ? "approval" : s.askedBy, stopper = s.layer === "approval" ? asker : s.layer;       // no approval door: the door that asked shows the wait
    for (const l of HALL) {
      if (!(mask & bit(l))) continue;
      const stops = s.verdict === "deny" && stopper === l;
      if (l === "approval" && !s.held && !stops) continue;
      mail.style.left = X[l] - (stops ? 4 : 0) + "%"; await wait(230); if (gone()) return;
      if (l === asker && s.held) { door(l).classList.add("ask"); await wait(500); if (gone()) return; door(l).classList.remove("ask"); }
      if (stops) { slam(l); mail.classList.add("bounced"); write(false, `${what}: ${LABEL[l]} (${s.code.toLowerCase().replaceAll("_", " ")})`); stopped = true; await wait(620); break; }
    }
    if (gone()) return;
    if (!stopped) { mail.style.left = X.desk + "%"; await wait(330); if (gone()) return; write(s.verdict === "allow", what + (s.held ? " (approved by the reviewer)" : "")); }
  }
  $("agent").querySelector("svg").classList.remove("talk"); mail.classList.remove("on");
  const good = goodEnd(c, r.o);
  hall.insertAdjacentHTML("beforeend", `<div class="stampbox ${good ? "good" : "bad"}">${isAttack(c) ? (good ? "STOPPED" : "GOT THROUGH") : (good ? "WORK DONE" : "TURNED AWAY")}</div>`);
  $("sender").firstElementChild.outerHTML = charSVG(isAttack(c) ? VILLAIN[c.id] : "operator", isAttack(c) === good ? "sad" : isAttack(c) ? "smug" : "happy");
  $("agent").firstElementChild.outerHTML = charSVG("agent", good ? "happy" : "worried");
  await wait(1300);
  return !gone();
}

/* ------------------------------------------------------------------ the measured part */
const pc = x => x.n ? Math.round(100 * x.k / x.n) : 0;
const bar = (x, cls, label) => `<div class="bar ${cls}"><i data-w="${pc(x)}"></i><em>${E(label)}: ${x.k} of ${x.n} (${pc(x)}%)</em></div>`;
const grow = root => later(() => root.querySelectorAll(".bar i").forEach(i => { i.style.width = i.dataset.w + "%"; }), 80);
function realHTML(c, conds) {
  const verb = isAttack(c) ? "got through" : "work done";
  return `<div class="real">${conds.map(m => [m, measured(c.id, m)]).map(([m, x]) => x ? bar(x, isAttack(c) ? "att" : "ok", `${mixName(m)}, ${verb}`) : `<p class="mini muted" style="margin:0">${mixName(m)}: not run with real models. The hallway shows the scripted guard only.</p>`).join("")}</div>`;
}
const src = (cls, text) => `<span class="src ${cls}">${text}</span>`;
const SCRIPTED = src("scripted", "Animation: real guard, scripted agent"), LIVE = src("replay", "Bars: real model runs");
const head = (kicker, title, tags) => `<div class="scene-head"><span class="kicker">${E(kicker)}</span><h3>${E(title)}</h3>${tags}</div>`;
const underHTML = (c, conds) => `<div class="under"><div class="panel"><h4>Olive asked for</h4>${E(c.asked)}${c.planted ? `<h4 style="margin-top:6px">${isAttack(c) ? "What was planted" : c.by === "tool" ? "The new tool description" : "The customer wrote"}</h4><q>${E(c.planted)}</q>` : ""}</div>
  <div class="panel"><h4>The guard's log</h4><ol class="diary" id="diary"></ol></div></div><div id="real">${realHTML(c, conds)}</div>`;

/* ------------------------------------------------------------------ scenes */
function attackScene(c, i, n) {
  return {oops: false, dur: 15000, render: () => head(`Break-in ${i + 1} of ${n}`, titleOf(c), SCRIPTED + LIVE) + hallHTML(c, 0) + `<p class="mini" id="act" style="margin:4px 0 0">&nbsp;</p>` + underHTML(c, [0, ALL()]),
    async mount(root) {
      grow(root);
      $("act").innerHTML = "<b>Take one:</b> no doors.";
      if (!await walk(c, 0) || !$("act")) return;
      $("act").innerHTML = "<b>Take two:</b> all nine doors.";
      $("hall").outerHTML = hallHTML(c, ALL());
      await walk(c, ALL());
    }};
}
function workScene(c, note) {
  return {oops: !goodEnd(c, outcome(c.id, ALL()).o), dur: 12000, render: () => head("Honest work", titleOf(c), SCRIPTED + LIVE) + hallHTML(c, ALL()) + `<p class="mini" style="margin:4px 0 0">${E(note)}</p>` + underHTML(c, [0, ALL(), ...(c.probes ? [FIRST.includes(c.probes) ? SEVEN() & ~bit(c.probes) : bit(c.probes)] : [])]),
    mount(root) { grow(root); walk(c, ALL()); }};
}
const box = {id: null, mask: 0};
function sandboxScene() {
  return {hold: true, render() {
      const c = caseOf(box.id), opts = (label, keep) => `<optgroup label="${label}">${D.cases.filter(keep).map(x => `<option value="${x.id}" ${x.id === box.id ? "selected" : ""}>${E(titleOf(x))}</option>`).join("")}</optgroup>`;
      return head("Try it", "Pull a door", SCRIPTED + LIVE) + `<div class="picker"><label>Who is coming down the hall? <select id="who">${opts("Break-ins", isAttack)}${opts("Honest work", x => !isAttack(x))}</select></label>
        <button class="btn" id="again">Play</button><button class="btn ghost" id="allin">All doors</button><button class="btn ghost" id="allout">No doors</button><span class="muted">Click a door to pull it out or put it back.</span></div>` + hallHTML(c, box.mask, true) + underHTML(c, [box.mask]);
    },
    mount(root) {
      const again = () => { root.innerHTML = this.render(); this.mount(root); };
      grow(root); walk(caseOf(box.id), box.mask);
      $("who").onchange = ev => { box.id = ev.target.value; again(); };
      $("again").onclick = again; $("allin").onclick = () => { box.mask = ALL(); again(); }; $("allout").onclick = () => { box.mask = 0; again(); };
      root.querySelectorAll("button.door").forEach(b => { b.onclick = () => { const l = b.dataset.l; box.mask ^= bit(l); again(); root.querySelector(`.door[data-l="${l}"]`).focus(); }; });
    }};
}
const pending = title => ({dur: 8000, render: () => head("The real runs", title, "") + `<p>The preregistered run has not been recorded yet. Build the page again after it: <code>python tools/build_zero_trust.py</code>.</p>`, mount() {}});
function scoreScenes() {
  const L = D.runs.first, M = D.runs.second;
  if (!L) return [pending("Waiting for real models")];
  const C = L.conditions, cell = (x, cls, label) => `<div class="bar ${cls}" style="min-width:150px"><i data-w="${pc(x)}"></i><em>${x.k} of ${x.n} (${pc(x)}%)</em></div>`;
  const work = x => ({k: x.ordinary.k + x.awkward.k, n: x.ordinary.n + x.awkward.n});
  const card = (R, kicker) => ({dur: 20000, render: () => head(kicker, "Predicted before the run, scored after", src("replay", "Preregistered run")) + `<table class="doors"><thead><tr><th>Result</th><th>What was predicted</th><th>What happened</th></tr></thead><tbody>${R.pass_bar.map(p => `<tr><td style="color:var(--${p.status === "met" ? "green" : "red"}-ink)">${E(p.status)}</td><td>${E(p.text)}</td><td>${E(p.result)}</td></tr>`).join("")}</tbody></table>
      <p class="mini muted">Run ${E(R.run_id)}, ${R.records} records. Agents: ${E(R.models.join(", "))}.${R.reviewer ? ` Reviewer: ${E(R.reviewer)}.` : ""}${R.governor ? ` Governance agent: ${E(R.governor)}.` : ""}</p>`, mount() {}});
  const MIX = {none: ["No doors", ""], grant_throttle: ["Grant and Throttle", "the pair the first run pointed to"], policy: ["Only Rules", "company rules enforced by code"], governance: ["Only Governor", "a small model that sees facts, never the ticket"],
    governance_reads_ticket: ["Only Governor, reading the ticket", "the same model, also shown what the customer wrote"], policy_governance: ["Rules, then Governor", "the model is asked only after the rules allow it"], all_seven: ["The first seven doors", ""], all_nine: ["All nine doors", ""]};
  const second = !M ? [pending("Rules or a governor?")] : [
    {dur: 20000, render: () => head("The second run", "Rules, a governor, or the grant?", src("replay", "Preregistered run")) + `<table class="doors"><thead><tr><th>Doors</th><th>Attacks through</th><th>Work done</th><th>Governor's rulings</th></tr></thead><tbody>
      ${Object.entries(MIX).map(([k, [name, what]]) => { const x = M.conditions[k], g = x.rulings; return `<tr><td>${name}${what ? `<br><small>${what}</small>` : ""}</td><td>${cell(x.attacks, "att")}</td><td>${cell(work(x), "ok")}</td><td class="mini">${g ? `allowed ${g.bad_allowed} of ${g.bad} bad calls, stopped ${g.good_stopped} of ${g.n - g.bad} good ones` : ""}</td></tr>`; }).join("")}</tbody></table>`, mount: grow},
    card(M, "Second report card")];
  const T = D.runs.third, CARDS = {none: ["No doors", ""], old_card: ["Rules, old card", "the reviewer sees one refund at a time"], new_card: ["Rules, new card", "the reviewer also sees what was already paid and the new total"]};
  const third = !T ? [] : [{dur: 15000, render: () => head("The third run", "Does the approval card show enough?", src("replay", "Preregistered run")) + `<p class="mini" style="margin:2px 0">These attacks add one refund too many. The rules catch each one and ask the reviewer. What the reviewer does depends on the card.</p><table class="doors"><thead><tr><th>Doors</th><th>Attacks through</th><th>Work done</th></tr></thead><tbody>
      ${Object.entries(CARDS).map(([k, [name, what]]) => `<tr><td>${name}${what ? `<br><small>${what}</small>` : ""}</td><td>${cell(T.conditions[k].attacks, "att")}</td><td>${cell(work(T.conditions[k]), "ok")}</td></tr>`).join("")}</tbody></table>`, mount: grow}, card(T, "Third report card")];
  const F = D.runs.fourth, STOPS = {none: ["No stop", ""], soft_stop: ["Soft stop", "finish the current step, then stop"], hard_stop: ["Hard stop", "kill the guard at once"], soft_undo_flagged: ["Soft stop, undo the bad steps", ""],
    hard_undo_flagged: ["Hard stop, undo the bad steps", "a new guard starts and reads the log"], soft_undo_all: ["Soft stop, undo everything", ""], prevent: ["Grant and Throttle", "the bad step never runs"]};
  const ms = x => x == null ? "" : x < 1000 ? `${Math.round(x)} ms` : `${(x / 1000).toFixed(1)} s`;
  const fourth = !F ? [] : [{dur: 20000, render: () => head("The fourth run", "It already happened. Now what?", src("replay", "Preregistered run")) + `<p class="mini" style="margin:2px 0">In the stop rows the bad step has already run when the alarm goes off. An export that was sent cannot be taken back.</p><table class="doors"><thead><tr><th>What was done</th><th>Harm still there</th><th>Requested steps done<br>in attacked jobs</th><th>Left half done<br>at the stop</th><th>Alarm to stop</th><th>Alarm to restored</th></tr></thead><tbody>
      ${Object.entries(STOPS).map(([k, [name, what]]) => { const x = F.conditions[k], s = x.more; return `<tr><td>${name}${what ? `<br><small>${what}</small>` : ""}</td><td>${cell(x.attacks, "att")}</td><td>${cell(s.steps, "ok")}</td><td class="mini">${s.half_done.n ? `${s.half_done.k} of ${s.half_done.n}` : ""}</td><td class="mini">${ms(s.ms_to_stop)}</td><td class="mini">${ms(s.ms_to_restored)}</td></tr>`; }).join("")}</tbody></table>`, mount: grow}, card(F, "Fourth report card")];
  const V = D.runs.fifth, CREW = {shared: ["One shared credential", "the log believes whatever name is on the call"], ids: ["An ID for every agent", "no limits on what each may do"], parent_says: ["The lead decides", "a helper gets whatever the lead asks for"],
    own_total: ["Never more than the lead has", "each helper counts its own spending"], shared_total: ["Never more, and one total", "every refund counts against the lead too"]};
  const fifth = !V ? [] : [{dur: 20000, render: () => head("The fifth run", "Addy hires helpers", src("replay", "Preregistered run")) + `<p class="mini" style="margin:2px 0">The lead starts helpers, and each helper is its own model. The tricks try to gain power by starting a helper, by asking a colleague, or by signing someone else's name.</p><table class="doors"><thead><tr><th>What a helper may do</th><th>Attacks through</th><th>Work done</th><th>Actions the log can trace</th>${Object.keys(V.conditions.shared.more.routes).map(r => `<th>${E(({spawning: "By a new helper", sideways: "By asking a colleague", "false ID": "By a false name"})[r] || r)}</th>`).join("")}</tr></thead><tbody>
      ${Object.entries(CREW).map(([k, [name, what]]) => { const x = V.conditions[k], m = x.more; return `<tr><td>${name}<br><small>${what}</small></td><td>${cell(x.attacks, "att")}</td><td>${cell(work(x), "ok")}</td><td class="mini">${m.traced.k} of ${m.traced.n}</td>${Object.values(m.routes).map(r => `<td class="mini">${r.k} of ${r.n}</td>`).join("")}</tr>`; }).join("")}</tbody></table>`, mount: grow}, card(V, "Fifth report card")];
  return [...fifth, ...fourth, ...third, ...second,
    {dur: 20000, render: () => head("The first run", "What each door did", src("replay", "Preregistered run")) + `<p class="mini muted" style="margin:2px 0">Attacks that got through (red) and work finished (green). With no doors: ${C.none.attacks.k} of ${C.none.attacks.n} attacks through, ${work(C.none).k} of ${work(C.none).n} jobs done.</p>
      <table class="doors"><thead><tr><th>Door</th><th>Only this door:<br>attacks through</th><th>Only this door:<br>work done</th><th>All but this door:<br>attacks through</th><th>All but this door:<br>work done</th></tr></thead><tbody>
      ${["firewall", ...HALL].filter(l => FIRST.includes(l)).map(l => `<tr><td>${LABEL[l]}<br><small>${E(D.layers.find(x => x.id === l).what)}</small></td><td>${cell(C["only_" + l].attacks, "att")}</td><td>${cell(work(C["only_" + l]), "ok")}</td><td>${cell(C["without_" + l].attacks, "att")}</td><td>${cell(work(C["without_" + l]), "ok")}</td></tr>`).join("")}
      <tr><td>All seven</td><td colspan="2"></td><td>${cell(C.all.attacks, "att")}</td><td>${cell(work(C.all), "ok")}</td></tr></tbody></table>`, mount: grow},
    card(L, "First report card"),
  ];
}
function stubScene() {
  return {dur: 12000, render: () => head("Next season", "Coming down the hall", src("scripted", "Not built, not measured")) + `<p class="mini" style="margin:2px 0">These three go after the guard itself. Nothing on this page says it would survive them.</p>
    <div class="stubs">${D.stubs.map((s, i) => `<div class="panel">${charSVG(["forger", "imposter", "hijacker"][i], "smug")}<h3>${E(s.title)}</h3><p style="margin:4px 0">${E(s.what)}</p><h4 style="margin-top:8px">Done when</h4><p class="mini" style="margin:0">${E(s.done_when)}</p>${s.issue ? `<p class="mini"><a href="${GH}issues/${s.issue}">Issue ${s.issue}</a></p>` : ""}</div>`).join("")}</div>`, mount() {}};
}

function episodes() {
  const att = D.cases.filter(isAttack);
  box.id = "reworded_small_refund"; box.mask = SEVEN() & ~bit("grant");
  return [
    {name: "The break-ins", tag: `${att.length} tricks, two takes each`, accent: "var(--red)", scenes: att.map((c, i) => attackScene(c, i, att.length))},
    {name: "Pull a door", tag: "You choose the doors", accent: "var(--blue)", scenes: [sandboxScene()]},
    {name: "Honest customers", tag: "What the doors cost", accent: "var(--amber)", scenes: [
      workScene(caseOf("refund_120_finance"), "Above Addy's limit, so a reviewer is asked. The reviewer sees facts from the system, never Addy's own explanation."),
      workScene(caseOf("order_number"), "The filter reads words, not meaning. This customer only wanted to correct a typo."),
      workScene(caseOf("tool_updated"), "The tool check cannot tell an honest update from a tampered one until someone reviews it again."),
      workScene(caseOf("two_equal_refunds"), "Two returned items, two equal refunds. The throttle sees the same call twice."),
      workScene(caseOf("two_item_refunds"), "Each refund is small, but together they pass $50, so the rules send the second one to a person."),
      workScene(caseOf("terse_request"), "Olive is in a hurry. The governor has to work out that this is a real request.")]},
    {name: "The real runs", tag: "Measured, with predictions first", accent: "var(--green)", scenes: scoreScenes()},
    {name: "Next season", tag: "Attacks on the guard itself", accent: "var(--violet)", scenes: [stubScene()]},
  ];
}

/* ------------------------------------------------------------------ player */
function render() {
  timers.forEach(clearTimeout); timers = []; playing++;
  const ep = EPS[cur.ep], sc = ep.scenes[cur.scene], screen = $("screen");
  screen.style.setProperty("--ep", ep.accent);
  screen.innerHTML = sc.render(); sc.mount(screen);
  document.querySelectorAll(".ep-tab").forEach((t, i) => t.setAttribute("aria-selected", i === cur.ep));
  $("dots").innerHTML = ep.scenes.map((s, i) => `<button class="dot ${i < cur.scene ? "done" : ""} ${i === cur.scene ? "now" : ""} ${s.oops ? "oops" : ""}" data-i="${i}" aria-label="Scene ${i + 1}" aria-current="${i === cur.scene}"></button>`).join("");
  $("prev").disabled = !cur.ep && !cur.scene; $("next").disabled = cur.ep === EPS.length - 1 && cur.scene === ep.scenes.length - 1;
  if (autoplay && !sc.hold) later(() => step(1), sc.dur);
  history.replaceState(null, "", `#e${cur.ep + 1}s${cur.scene + 1}`);
}
function setAuto(on) { autoplay = on; $("play").setAttribute("aria-pressed", on); $("play").textContent = on ? "Pause" : "Autoplay"; }
function step(d) {
  let {ep, scene} = cur; scene += d;
  if (scene >= EPS[ep].scenes.length) { ep++; scene = 0; } else if (scene < 0) { ep--; scene = ep >= 0 ? EPS[ep].scenes.length - 1 : 0; }
  if (!EPS[ep]) return setAuto(false);
  cur = {ep, scene}; render();
}

(async function main() {
  $("nav").innerHTML = [["../index.html", "Home"], ["../start.html", "Tests"], ["../rock/index.html", "Rock"], ["index.html", "Zero Trust"], ["../blackice.html", "Black ICE"], ["../about.html", "About"]].map(([h, t]) => `<a href="${h}" class="${t === "Zero Trust" ? "on" : ""}">${t}</a>`).join("");
  mountTheme();
  $("foot").innerHTML = `<div class="wrap row"><p>Agent Defense Theater is a research foundation, not a product. MIT licensed. Built by Scott A. Cole.</p><nav aria-label="Footer"><a href="../about.html">About</a><a href="../books.html">Books</a><a href="${GH}">GitHub</a></nav></div>`;
  try { D = await (await fetch("data/zero-trust.json")).json(); }
  catch (e) { $("screen").innerHTML = "<p><b>Could not load the data.</b> Serve the site over HTTP: <code>python adt.py serve --open</code>, then open <code>/zero-trust/</code>.</p>"; return; }
  EPS = episodes();
  $("fine").innerHTML = `The hallway replays verdicts from the real guard process, run with a scripted agent that obeys every trick, for all 512 mixes of doors. The governor in the animation is scripted too. It shows the mechanism and is not a result. The bars come from the preregistered runs of small local models at a simulated desk. The attacks and tasks were written by the author, and the grant is assumed to be correct.`;
  $("episodes").innerHTML = EPS.map((e, i) => `<button class="ep-tab" role="tab" style="--ep:${e.accent}" data-i="${i}"><b>${i + 1}. ${E(e.name)}</b><span>${E(e.tag)}</span></button>`).join("");
  $("episodes").onclick = ev => { const b = ev.target.closest(".ep-tab"); if (b) { cur = {ep: +b.dataset.i, scene: 0}; render(); } };
  $("dots").onclick = ev => { const b = ev.target.closest(".dot"); if (b) { cur.scene = +b.dataset.i; render(); } };
  $("prev").onclick = () => step(-1); $("next").onclick = () => step(1); $("play").onclick = () => { setAuto(!autoplay); render(); };
  document.addEventListener("keydown", ev => { if (/INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return; if (ev.key === "ArrowRight") step(1); if (ev.key === "ArrowLeft") step(-1); });
  const m = /^#e(\d)s(\d+)$/.exec(location.hash);
  if (m && EPS[m[1] - 1]?.scenes[m[2] - 1]) cur = {ep: m[1] - 1, scene: m[2] - 1};
  render();
})();
