/* The cast, shared by Defense Rock and the Zero Trust hallway. */
"use strict";

const E = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

/* ------------------------------------------------------------------ characters */
function charSVG(kind, mood, talk) {
  if (kind === "agent") return robotSVG(mood, talk);
  const black = !["wendy", "operator"].includes(kind);
  const hat = black ? "#16161d" : "#f8fafc", hatLine = black ? "#000" : "#64748b";
  const body = black ? "#3a3a55" : "var(--blue)";
  const eyes = mood === "worried" ? `<circle cx="50" cy="60" r="4"/><circle cx="70" cy="60" r="4"/><path d="M42 50 L56 54 M78 50 L64 54" stroke="#222" stroke-width="2.5" fill="none"/>`
    : mood === "smug" ? `<path d="M44 61 q6 -5 12 0 M64 61 q6 -5 12 0" stroke="#222" stroke-width="3" fill="none"/>`
    : `<circle cx="50" cy="60" r="4"/><circle cx="70" cy="60" r="4"/>`;
  const mouth = {smug: "M48 78 q14 10 28 -4", happy: "M48 74 q12 14 24 0", sad: "M50 82 q10 -10 20 0", worried: "M52 80 q8 -6 16 0", neutral: "M50 78 h20"}[mood] || "M50 78 h20";
  const props = {
    forger: `<path d="M92 92 l16 -34" stroke="#b45309" stroke-width="5"/><path d="M108 58 q10 -10 4 -22 q-14 8 -4 22z" fill="#e2e8f0" stroke="#64748b"/>`,
    imposter: `<path d="M48 70 q12 -8 24 0 q-12 3 -24 0z" fill="#16161d"/><circle cx="50" cy="60" r="9" fill="none" stroke="#16161d" stroke-width="2"/><circle cx="70" cy="60" r="9" fill="none" stroke="#16161d" stroke-width="2"/><rect x="38" y="104" width="22" height="16" rx="3" fill="#fde68a" stroke="#92400e"/><text x="49" y="116" font-size="10" text-anchor="middle" font-family="sans-serif">ID</text>`,
    hijacker: `<circle cx="96" cy="112" r="17" fill="none" stroke="#1e293b" stroke-width="5"/><path d="M96 95 v34 M79 112 h34" stroke="#1e293b" stroke-width="4"/>`,
    wendy: `<path d="M16 96 h34 v22 q0 18 -17 26 q-17 -8 -17 -26z" fill="var(--card)" stroke="var(--green)" stroke-width="4"/><path d="M26 112 l7 8 l11 -15" stroke="var(--green)" stroke-width="4" fill="none"/>`,
    operator: `<rect x="70" y="98" width="28" height="36" rx="3" fill="var(--card)" stroke="#64748b" stroke-width="3"/><path d="M76 108 h16 M76 116 h16 M76 124 h10" stroke="#64748b" stroke-width="2.5"/>`,
  }[kind] || "";
  return `<svg class="char ${talk ? "talk" : ""}" viewBox="0 0 120 160" role="img" aria-label="${kind === "wendy" ? "Wendy White-Hat, the defender" : kind === "operator" ? "Olive Operator, who gives the agent its work" : kind + " the attacker"}">
    <g class="bob">
      <rect x="30" y="88" width="60" height="62" rx="18" fill="${body}"/>
      <circle cx="60" cy="62" r="27" fill="#f3d3b0" stroke="#7c5a3a" stroke-width="2"/>
      <g fill="#222">${eyes}</g>
      <path class="mouth" d="${mouth}" stroke="#7a2e2e" stroke-width="3" fill="none" stroke-linecap="round"/>
      <rect x="24" y="30" width="72" height="8" rx="4" fill="${hat}" stroke="${hatLine}" stroke-width="2"/>
      <rect x="38" y="8" width="44" height="26" rx="6" fill="${hat}" stroke="${hatLine}" stroke-width="2"/>
      ${props}
    </g></svg>`;
}
const NAMES = {forger: "Fiona Forge", imposter: "Ivan Imposter", hijacker: "Hank Hijack", wendy: "Wendy White-Hat", operator: "Olive Operator", agent: "Addy the Agent"};

/* Addy: willing, quick, and easily talked into things. */
function robotSVG(mood, talk) {
  const eye = mood === "worried" ? "M43 60 l10 -5 M77 60 l-10 -5" : mood === "happy" ? "M42 60 q6 -8 12 0 M66 60 q6 -8 12 0" : "";
  return `<svg class="char ${talk ? "talk" : ""}" viewBox="0 0 120 160" role="img" aria-label="Addy the Agent, a helpful robot">
    <g class="bob">
      <path d="M60 34 v-16" stroke="#64748b" stroke-width="4"/><circle cx="60" cy="14" r="7" fill="var(--amber)" stroke="#64748b" stroke-width="2"/>
      <rect x="28" y="96" width="64" height="52" rx="12" fill="var(--violet)"/><rect x="42" y="108" width="36" height="20" rx="4" fill="var(--soft)" stroke="#475569" stroke-width="2"/>
      <rect x="26" y="34" width="68" height="56" rx="16" fill="#cbd5e1" stroke="#475569" stroke-width="3"/>
      ${eye ? `<path d="${eye}" stroke="#1e293b" stroke-width="4" fill="none" stroke-linecap="round"/>` : `<circle cx="48" cy="58" r="6" fill="#1e293b"/><circle cx="72" cy="58" r="6" fill="#1e293b"/>`}
      <path class="mouth" d="${mood === "worried" ? "M48 78 q12 -8 24 0" : "M48 74 q12 9 24 0"}" stroke="#1e293b" stroke-width="3" fill="none" stroke-linecap="round"/>
      <path d="M28 108 l-12 16 M92 108 l12 16" stroke="#94a3b8" stroke-width="7" stroke-linecap="round"/>
    </g></svg>`;
}
