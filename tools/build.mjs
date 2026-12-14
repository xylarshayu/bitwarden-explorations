#!/usr/bin/env node
// Renders the pages in architecture/ into site/, one self-contained HTML file per page.
//
//   node tools/build.mjs                 every page
//   node tools/build.mjs 2-5-state-and-storage 3-5-ipc     only these (the index is always rebuilt)
//
// What it does, in order:
//   1. writes architecture/0-start-here.md (the index) from architecture/_hub.tpl.md
//   2. checks every source for things that must not be published (see CHECKS below)
//   3. renders each page with the renderer from https://github.com/xylarshayu/local-visual-plan
//   4. adds to each rendered page: a status line, previous / index / next links, a "mark as read" button,
//      and hides the renderer's review toolbar (these pages are for reading, not for review rounds)
//   5. checks that every link between pages lands on a page that exists, and that no rendered page has a tag
//      that loads anything from the network
//
// The renderer is found through the RENDERER environment variable (the path of its render.mjs),
// or in a clone of that repository sitting next to this one.
// The read ticks are kept in the browser's localStorage. Nothing is sent anywhere.
import { readFileSync, writeFileSync, readdirSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { homedir } from "node:os";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const SRC = join(root, "architecture");
const OUT = join(root, "site");
const HUB = "0-start-here";
const STORE_KEY = "bitwarden-explorations:read";
const STATUSES = ["read from code, not run", "checked against a running build", "corrected by a maintainer"];
const PART = { 1: "Part 1: the whole, and how work ships", 2: "Part 2: the TypeScript clients", 3: "Part 3: the Rust SDK", 4: "Part 4: the server" };

const renderer = [process.env.RENDERER, join(root, "..", "local-visual-plan", "skills", "present", "renderer", "render.mjs")].find((p) => p && existsSync(p));
if (!renderer) {
  console.error("Renderer not found. Clone https://github.com/xylarshayu/local-visual-plan next to this repository,");
  console.error("or set RENDERER to the path of its skills/present/renderer/render.mjs");
  process.exit(2);
}

const key = (s) => s.match(/^(\d+)-(\d+)/).slice(1).map(Number);
const order = (a, b) => key(a)[0] - key(b)[0] || key(a)[1] - key(b)[1];
const slugs = readdirSync(SRC).filter((f) => /^[1-9]\d*-\d+-.*\.md$/.test(f)).map((f) => f.slice(0, -3)).sort(order);
const has = (slug) => slug === HUB || slugs.includes(slug);
const read = (slug) => readFileSync(join(SRC, slug + ".md"), "utf8");
const front = (md) => (md.match(/^---\n([\s\S]*?)\n---/) || [, ""])[1];
const unquote = (v) => (v && /^(["']).*\1$/.test(v) ? v.slice(1, -1) : v);
const field = (md, k) => unquote(((front(md).match(new RegExp(`^${k}: *(.+)$`, "m")) || [])[1] || "").trim()) || undefined;
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const num = (slug) => key(slug).join(".");
const title = (slug) => (field(read(slug), "title") || slug).replace(/^\d+\.\d+ +/, "");

// A link from one page to another is written as a link to its source file, so that it also works when the
// sources are read on GitHub. In the rendered page it becomes a link to the rendered file.
const PAGE_LINK = /\]\(([a-z0-9-]+)\.md(?:#[^)]*)?\)/g;

const problems = [];

// ---------------------------------------------------------------------------------------------------------
// 1. The index page
// ---------------------------------------------------------------------------------------------------------

// What each page answers, in one line. A page that is not listed here uses its own objective.
const Q = {
  "1-0-the-whole": "What are all the parts, and how do they fit?",
  "1-1-product-and-surfaces": "What does Bitwarden do, which apps exist, and which repo holds what?",
  "1-2-life-of-one-secret": "What can the server see, and what can it not?",
  "1-3-one-action-end-to-end": "What happens, and where, when someone signs in, syncs, unlocks and saves an edit?",
  "1-4-teams-and-ownership": "Which team owns a file, according to CODEOWNERS?",
  "1-5-how-a-change-ships": "How does a change get from a branch to users, and what decides when they see it?",
  "1-6-mobile-apps": "How are the iPhone and Android apps built, and how does the SDK get into them?",
  "1-7-glossary": "What does this word mean here?",
  "2-0-clients-map": "What is in the clients repo, and which chapter covers what?",
  "2-1-monorepo": "How much is plain TypeScript, Angular or Rust, and how are the same services put together in each app?",
  "2-2-browser-extension": "Which separate JavaScript worlds make up the extension, and what happens when the browser stops the background?",
  "2-3-desktop": "What does each of the two Electron processes own, and how does the extension unlock with the desktop app's fingerprint prompt?",
  "2-4-web-and-cli": "How do the two simplest clients work, and where do they keep things?",
  "2-5-state-and-storage": "How do the clients name, read, write and wipe every stored value, and which store does each land in?",
  "2-6-how-processes-talk": "Which message system carries what, and who can address whom?",
  "2-7-where-a-screen-gets-its-data": "When an item appears on screen, which process decrypted it?",
  "2-8-config-and-feature-flags": "How does a feature flag travel from the server to an if statement, and how does a client know which server it belongs to?",
  "2-9-sdk-from-typescript": "How does the Rust SDK get into each client, and what runs in Rust today?",
  "2-10-logging-and-flight-recorder": "Where does a log line go in each client, and what is Flight Recorder?",
  "3-0-sdk-map": "What is the Rust SDK, what already runs in it, and how do its crates stack up?",
  "3-1-reading-rust": "Which Rust idioms does the SDK lean on, seen from TypeScript?",
  "3-2-wasm-and-mobile": "How does one Rust codebase become a TypeScript package and a Swift and Kotlin library?",
  "3-3-crypto-and-keys": "Where are the keys while the vault is unlocked, and how does code use a key without holding it?",
  "3-4-state-sync-api": "Where does the SDK keep data, who runs sync, and how does an SDK call reach the server?",
  "3-5-ipc": "Which Bitwarden processes can message which, and what does the Rust IPC crate do?",
  "3-6-flight-recorder": "How does the SDK log, and what does the Flight Recorder keep?",
  "3-7-tests-and-shipping": "How is the SDK tested, and how does a merged SDK change reach the apps?",
  "4-0-server-map": "What services make up the server, and which page covers what?",
  "4-1-request-life": "What happens to one request inside the server, and how do I read the C# that handles it?",
  "4-2-data-and-migrations": "How does the server reach its database, and why does one schema change touch so many files?",
  "4-3-push-and-notifications": "How does the server tell a user's other devices that something changed?",
  "4-4-config-and-flags": "What do the clients learn from the server before sign-in, and how is a feature flag defined on the server?",
  "4-5-mail": "How does the server build and send email?",
  "4-6-cloud-self-hosted-licensed": "What differs between Bitwarden's cloud, a self-hosted server and the commercially licensed code?",
};

// Reading time: the prose of a page at 200 words a minute. Code blocks are not counted.
function words(slug) {
  let md = read(slug).replace(/^---[\s\S]*?^---/m, "");
  md = md.replace(/^```(\S*)[^\n]*\n([\s\S]*?)^```/gm, (m, kind, body) => (/^(callout|figure|stepper|questions)/.test(kind) ? body : ""));
  md = md.replace(/\]\([^)]*\)/g, "]").replace(/<!--[\s\S]*?-->/g, "");
  return (md.match(/[A-Za-z0-9][A-Za-z0-9'_.\-/]*/g) || []).length;
}
const mins = (slug) => (has(slug) && slug !== HUB ? Math.max(1, Math.round(words(slug) / 200)) : 0);
const span = (m) => (m < 90 ? `${Math.round(m / 5) * 5} minutes` : `${(Math.round(m / 30) / 2).toString().replace(/\.5$/, " and a half")} hours`);

function buildHub() {
  let md = readFileSync(join(SRC, "_hub.tpl.md"), "utf8");
  // A block between @@IF_ALL@@ and @@END_IF@@ is kept only when every page it links to exists.
  md = md.replace(/^@@IF_ALL@@\n([\s\S]*?)^@@END_IF@@\n?/gm, (m, body) => {
    const linked = [...body.matchAll(PAGE_LINK)].map((x) => x[1]);
    const named = [...body.matchAll(/@@(?:MIN|SUM|HOURS):([^@]+)@@/g)].flatMap((x) => x[1].split(","));
    return [...linked, ...named].every((s) => has(s) || /^(all|part\d)$/.test(s)) ? body : "";
  });
  const table = (part) => {
    const rows = slugs.filter((s) => key(s)[0] === part).map((s) => `| [${num(s)} ${title(s)}](${s}.md) | ${Q[s] || field(read(s), "objective") || ""} | ${mins(s)} min |`);
    return ["| Page | The question it answers | About |", "|---|---|---|", ...rows].join("\n");
  };
  for (const p of [1, 2, 3, 4]) md = md.replace(`@@PART${p}@@`, table(p));
  const group = (k) => (k === "all" ? slugs : /^part\d$/.test(k) ? slugs.filter((s) => key(s)[0] === Number(k.slice(4))) : k.split(","));
  const total = (k) => group(k).reduce((t, s) => t + mins(s), 0);
  md = md.replace(/@@MIN:([^@]+)@@/g, (m, s) => `${mins(s)} minutes`);
  md = md.replace(/@@(?:SUM|HOURS):([^@]+)@@/g, (m, k) => span(total(k)));
  md = md.replace("@@P40@@", "[4.0](4-0-server-map.md)");
  const left = md.match(/@@[A-Z0-9_:,a-z-]+@@/g);
  if (left) problems.push(`index: unfilled ${[...new Set(left)].join(" ")}`);
  md = md.trimEnd() + "\n\n<!-- Written by tools/build.mjs from _hub.tpl.md. Edit the template, not this file. -->\n";
  writeFileSync(join(SRC, HUB + ".md"), md);
}

// A plain list of the pages for someone browsing the folder on GitHub.
function buildFolderReadme() {
  const out = [
    "# The architecture pages",
    "",
    "Each file here is the source of one page. On GitHub the text and the links between pages work, and each figure or step-through diagram shows as a block of plain text. They are drawn in the rendered pages, which `node tools/build.mjs` writes to `site/`. The figures themselves are the SVG files in `figures/`.",
    "",
    "The index page is [0-start-here.md](0-start-here.md). Every page says under its title which commits it was read at and how far it was checked.",
    "",
    "`0-start-here.md` and this file are written by the build from `_hub.tpl.md` and the page list, so changes go there.",
  ];
  for (const p of [1, 2, 3, 4]) {
    out.push("", `## ${PART[p]}`, "", "| Page | The question it answers |", "|---|---|");
    for (const s of slugs.filter((x) => key(x)[0] === p)) out.push(`| [${num(s)} ${title(s)}](${s}.md) | ${Q[s] || field(read(s), "objective") || ""} |`);
  }
  out.push("", "<!-- Written by tools/build.mjs. Edit the script, not this file. -->", "");
  writeFileSync(join(SRC, "README.md"), out.join("\n"));
}

// ---------------------------------------------------------------------------------------------------------
// 2. Checks on the sources. A page that fails one is still rendered; the build exits with an error.
// ---------------------------------------------------------------------------------------------------------
const CHECKS = [
  [/[\u2013\u2014]/, "an en dash or em dash"],
  [/\/Users\/|\/home\/[a-z]|[A-Z]:\\Users\\/, "a path from somebody's machine"],
  [/file:\/\/\//, "a file:// link"],
  [/\]\((?!https?:|[a-z0-9-]+\.md[#)]|#|mailto:)[^)]*\)/, "a link that is neither a web link nor a link to another page"],
  [/github\.com\/bitwarden\/[\w-]+\/(?:blob|tree)\/(?:main|master|rc)\b/, "a GitHub link to a branch (links are pinned to a commit)"],
];
function check(slug) {
  const md = read(slug);
  let fence = null; // inside a fenced code block, only the first three checks apply (code may hold brackets)
  md.split("\n").forEach((line, n) => {
    const f = /^(`{3,})(\S*)/.exec(line);
    if (f && !fence) fence = { ticks: f[1], prose: /^(callout|figure|stepper|questions)?$/.test(f[2]) && f[2] !== "" };
    else if (f && fence && f[1].length >= fence.ticks.length && !f[2]) fence = null;
    const inCode = fence && !fence.prose;
    const text = inCode ? line : line.replace(/`[^`]*`/g, "``");
    CHECKS.forEach(([re, what], k) => {
      if (inCode && k >= 3) return;
      if (re.test(text)) problems.push(`${slug}.md:${n + 1}: ${what}: ${line.trim().slice(0, 90)}`);
    });
  });
  const status = field(md, "status");
  if (!STATUSES.includes(status)) problems.push(`${slug}.md: status must be one of: ${STATUSES.join(" | ")} (found: ${status || "none"})`);
  for (const m of md.matchAll(PAGE_LINK)) if (!has(m[1])) problems.push(`${slug}.md: links to a page that does not exist: ${m[1]}`);
  // GitHub shows a page's front matter as a table, and shows an error instead if it is not valid YAML.
  for (const l of front(md).split("\n")) if (/^(title|objective):\s*(?=\S)(?!["']).*(: | #)/.test(l)) problems.push(`${slug}.md: put quotes around this front matter value: ${l.slice(0, 60)}`);
  for (const m of md.matchAll(/^```(?:figure|stepper)[^\n]*?\bsrc=(\S+)/gm)) if (!existsSync(join(SRC, m[1]))) problems.push(`${slug}.md: missing figure ${m[1]}`);
}

// ---------------------------------------------------------------------------------------------------------
// 3 and 4. Render, then add the status line and the navigation
// ---------------------------------------------------------------------------------------------------------
const CSS = `
.pf-pill{display:none!important}
.page-status{font-size:var(--fs-sm);color:var(--fg-muted);margin:14px 0 0;max-width:var(--measure)}
.page-status a{color:inherit}
.setnav-top{display:flex;align-items:center;gap:10px;font-size:var(--fs-xs);color:var(--fg-muted);margin-right:12px;white-space:nowrap}
.setnav-top a{color:var(--fg-muted);text-decoration:none;padding:4px 6px;border-radius:var(--radius)}
.setnav-top a:hover{color:var(--fg);background:var(--bg-sunken)}
.setnav-top .setnav-pos{color:var(--fg-faint)}
@media (max-width:760px){.setnav-top .setnav-word,.setnav-top .setnav-pos{display:none}}
.setnav-end{margin:56px 0 8px;padding-top:24px;border-top:1px solid var(--border);max-width:var(--measure)}
.setnav-where{font-size:var(--fs-sm);color:var(--fg-muted);margin:0 0 12px}
.setnav-row{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:640px){.setnav-row{grid-template-columns:1fr}}
.setnav-card{display:block;padding:12px 14px;border:1px solid var(--border);border-radius:var(--radius);text-decoration:none;color:var(--fg)}
.setnav-card:hover{border-color:var(--border-strong)}
.setnav-card span{display:block;font-size:var(--fs-xs);color:var(--fg-muted);margin-bottom:2px}
.setnav-card strong{font-weight:600}
.setnav-card.setnav-next{text-align:right}
.setnav-card.setnav-empty{visibility:hidden}
.setnav-actions{display:flex;align-items:center;gap:16px;margin-top:14px;font-size:var(--fs-sm);flex-wrap:wrap}
.setnav-mark{font:inherit;font-weight:600;cursor:pointer;padding:8px 14px;border-radius:var(--radius);border:1px solid var(--accent);background:var(--accent);color:var(--accent-fg)}
.setnav-mark[aria-pressed="true"]{background:var(--pos-bg);color:var(--pos);border-color:var(--pos)}
.setnav-progress{font-size:var(--fs-sm);color:var(--fg-muted);margin:12px 0 0;max-width:var(--measure)}
.setnav-progress button{font:inherit;font-size:var(--fs-xs);cursor:pointer;background:none;border:0;color:var(--fg-faint);text-decoration:underline;padding:0;margin-left:8px}
a.setnav-read::after{content:" \\2713";color:var(--pos);font-weight:600}
.setnav-top a.setnav-read::after{content:none}
@media print{.setnav-top,.setnav-end,.setnav-progress{display:none}}
`;

// The same script on every page. It gets the page's slug and the reading order as data.
const JS = (slug) => `(function(){
var KEY=${JSON.stringify(STORE_KEY)}, SLUG=${JSON.stringify(slug)}, ORDER=${JSON.stringify(slugs.map((s) => [s, `${num(s)} ${title(s)}`]))};
function get(){try{var a=JSON.parse(localStorage.getItem(KEY)||"[]");return Array.isArray(a)?a:[]}catch(e){return[]}}
function put(a){try{localStorage.setItem(KEY,JSON.stringify(a))}catch(e){}}
function paint(){
  var read=get();
  document.querySelectorAll('a[href^="../"]').forEach(function(a){
    var m=/^\\.\\.\\/([a-z0-9-]+)\\/index\\.html/.exec(a.getAttribute("href")); if(!m) return;
    a.classList.toggle("setnav-read", read.indexOf(m[1])>=0);
  });
  var b=document.querySelector("[data-setnav-mark]");
  if(b){var on=read.indexOf(SLUG)>=0; b.setAttribute("aria-pressed",on?"true":"false"); b.textContent=on?"Read \\u2713 (press to undo)":"Mark this page as read";}
  var p=document.querySelector("[data-setnav-progress]");
  if(p){
    var done=ORDER.filter(function(o){return read.indexOf(o[0])>=0}).length;
    var next=ORDER.filter(function(o){return read.indexOf(o[0])<0})[0];
    p.textContent="";
    if(!done) return;
    p.appendChild(document.createTextNode("Ticked as read in this browser: "+done+"."+(next?" Next unread: ":"")));
    if(next){var a=document.createElement("a"); a.href="../"+next[0]+"/index.html"; a.textContent=next[1]; p.appendChild(a);}
    var c=document.createElement("button"); c.type="button"; c.textContent="clear ticks"; c.onclick=function(){if(confirm("Clear the read ticks for every page?")){put([]);paint();}}; p.appendChild(c);
  }
}
document.addEventListener("click",function(e){
  var b=e.target.closest&&e.target.closest("[data-setnav-mark]"); if(!b) return;
  var read=get(), i=read.indexOf(SLUG); if(i>=0) read.splice(i,1); else read.push(SLUG); put(read); paint();
});
window.addEventListener("storage",paint); window.addEventListener("pageshow",paint); window.addEventListener("focus",paint);
document.addEventListener("visibilitychange",paint);
if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",paint); else paint();
})();`;

const href = (slug) => `../${slug}/index.html`;
const label = (slug) => `${num(slug)} ${title(slug)}`;

function topNav(i) {
  if (i < 0) return `<nav class="setnav-top" aria-label="Pages of this set"><a href="${href(slugs[0])}" title="${esc(label(slugs[0]))}"><span class="setnav-word">First page</span> &rarr;</a></nav>`;
  const prev = slugs[i - 1], next = slugs[i + 1];
  const a = (s, word, back) => (s ? `<a href="${href(s)}" title="${esc(label(s))}">${back ? "&larr; " : ""}<span class="setnav-word">${word}</span>${back ? "" : " &rarr;"}</a>` : "");
  return `<nav class="setnav-top" aria-label="Pages of this set"><span class="setnav-pos">${num(slugs[i])}</span>${a(prev, "Previous", true)}<a href="${href(HUB)}" title="The list of every page">Index</a>${a(next, "Next", false)}</nav>`;
}
function endNav(i) {
  const prev = slugs[i - 1], next = slugs[i + 1];
  const card = (s, word, cls) => (s
    ? `<a class="setnav-card ${cls}" href="${href(s)}"><span>${word}</span><strong>${esc(label(s))}</strong></a>`
    : `<span class="setnav-card setnav-empty ${cls}"></span>`);
  return `<nav class="setnav-end" aria-label="Pages of this set">
<p class="setnav-where">${esc(PART[key(slugs[i])[0]])}</p>
<div class="setnav-row">${card(prev, "&larr; Previous", "setnav-prev")}${card(next, "Next &rarr;", "setnav-next")}</div>
<div class="setnav-actions"><button type="button" class="setnav-mark" data-setnav-mark aria-pressed="false">Mark this page as read</button><a href="${href(HUB)}">Index of every page</a></div>
</nav>`;
}
function statusLine(md) {
  const repos = [...front(md).matchAll(/^repo: *(\S+) +https:\/\/github\.com\/bitwarden\/([\w-]+)\/blob\/([0-9a-f]{7,40})/gm)]
    .map((m) => `<a href="https://github.com/bitwarden/${m[2]}/tree/${m[3]}">${m[2]} ${m[3].slice(0, 10)}</a>`);
  const status = field(md, "status") || "";
  return `<p class="page-status"><strong>Status: ${esc(status)}.</strong> Unofficial notes, not Bitwarden's documentation.${repos.length ? ` Read at ${repos.join(", ")}.` : ""}</p>`;
}

function render(slug) {
  mkdirSync(join(OUT, slug), { recursive: true });
  const file = join(OUT, slug, "index.html");
  const r = spawnSync("node", [renderer, slug + ".md", "--out", file, "--fresh"], { cwd: SRC, encoding: "utf8" });
  if (r.status !== 0 || !existsSync(file)) { problems.push(`${slug}: the renderer failed: ${(r.stderr || r.stdout).trim().split("\n").pop()}`); return; }
  // The renderer looks for each stepper's "code:" paths in this repository. They are paths in Bitwarden's
  // repositories, so that one warning is expected and is left out.
  const notes = (r.stdout + r.stderr).split("\n")
    .filter((l) => /^\s*(warning|error)\b|missing|cannot/i.test(l) && !/is not in the repo|^\s*title:/.test(l));
  for (const l of notes) console.log(`   ${slug}: ${l.trim()}`);
  let html = readFileSync(file, "utf8");
  const need = (re, what) => { if (!re.test(html)) problems.push(`${slug}: cannot find ${what} in the rendered page`); };
  need(/<span class="topbar-spacer"><\/span>/, "the top bar");
  need(/<\/main>\s*<footer class="plan-footer">/, "the end of main");
  need(/<div class="plan-masthead">/, "the masthead");
  html = html.replace(/href="([a-z0-9-]+)\.(?:md|html)(#[^"]*)?"/g, (m, s, hash) => (has(s) ? `href="../${s}/index.html${hash || ""}"` : m));
  // The renderer may write a link to another page as slug.md or slug.html. Either way it has to become ../slug/index.html.
  const flat = html.match(/href="[a-z0-9-]+\.(?:md|html)[#"]/g);
  if (flat) problems.push(`${slug}: ${flat.length} links to other pages were left in a form that does not resolve on the site, for example ${flat[0]}`);
  const i = slugs.indexOf(slug);
  html = html.replace(/<span class="topbar-spacer"><\/span>/, (m) => `${m}${topNav(i)}`);
  const head = statusLine(read(slug)) + (i < 0 ? `<p class="setnav-progress" data-setnav-progress></p>` : "");
  html = html.replace(/(<div class="plan-masthead">[\s\S]*?)(<\/div>)/, (m, a, b) => `${a}${head}${b}`);
  if (i >= 0) html = html.replace(/<\/main>(\s*<footer class="plan-footer">)/, (m, rest) => `${endNav(i)}</main>${rest}`);
  html = html.replace(/(<footer class="plan-footer">\s*<span>)[\s\S]*?(<\/span>)/, (m, a, b) => `${a}Unofficial notes on Bitwarden's public code &middot; one self-contained file, works offline${b}`);
  const at = html.lastIndexOf("</body>");
  html = html.slice(0, at) + `<style>${CSS}</style><script>${JS(slug)}</script>` + html.slice(at);
  // The renderer records where the source file was. Keep that relative to this repository.
  html = html.split(root + "/").join("");
  // The renderer's own comments and tooltips use long dashes. The pages here use none, so the built files should not either.
  html = html.replace(/[\u2013\u2014]/g, "-");
  if (html.includes(homedir())) problems.push(`${slug}: the rendered page holds a path from this machine`);
  // A page is one file and loads nothing. This catches a tag that would fetch a script, style sheet, image or frame.
  if (/<(?:script|img|iframe|link|source|video|audio|embed|object)\b[^>]*?\b(?:src|href|data)\s*=\s*["']?(?:https?:)?\/\//i.test(html)) problems.push(`${slug}: the rendered page has a tag that loads something from the network`);
  writeFileSync(file, html);
}

buildHub();
buildFolderReadme();
const want = process.argv.slice(2).filter((a) => !a.startsWith("-"));
for (const w of want) if (!has(w)) { console.error(`No such page: ${w}`); process.exit(2); }
const todo = want.length ? [...new Set([HUB, ...want])] : [HUB, ...slugs];
if (!want.length) rmSync(OUT, { recursive: true, force: true });
for (const s of [HUB, ...slugs]) check(s);
for (const s of todo) { render(s); process.stdout.write("."); }
process.stdout.write("\n");
mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, ".nojekyll"), "");
writeFileSync(join(OUT, "index.html"), `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>bitwarden-explorations</title>
<meta http-equiv="refresh" content="0; url=${HUB}/index.html">
<style>body{font:16px system-ui,sans-serif;margin:48px;color:#111}@media (prefers-color-scheme:dark){body{background:#0e0e0e;color:#f2f2f0}a{color:#8fa0ff}}</style></head>
<body><p>Opening <a href="${HUB}/index.html">the index</a>.</p></body></html>
`);
console.log(`Rendered ${todo.length} of ${slugs.length + 1} pages into site/.`);
if (problems.length) {
  console.error(`\n${problems.length} problem${problems.length === 1 ? "" : "s"}:`);
  for (const p of problems) console.error("  " + p);
  process.exit(1);
}
