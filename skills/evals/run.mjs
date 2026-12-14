// Trigger evals: does each of the three skills fire on the requests it is for, and stay quiet on near misses.
// Adapted from the trigger eval in https://github.com/xylarshayu/engineering-judgement (MIT). Zero dependencies; needs the `claude` CLI.
// usage: node evals/run.mjs [--model sonnet] [--runs 2] [--max-turns 3] [--cases substr] [--split s] [--keep] [--dry-run]
import { readFileSync, mkdtempSync, rmSync, cpSync, readdirSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";
import { spawnSync } from "node:child_process";

const HERE = dirname(fileURLToPath(import.meta.url));
const SKILLS_DIR = join(HERE, "..");
const SKILLS = readdirSync(SKILLS_DIR).filter((d) => existsSync(join(SKILLS_DIR, d, "SKILL.md")));
const CASES = join(HERE, "cases", "triggers.json");

const opts = { model: "sonnet", runs: 2, maxTurns: 3, cases: null, split: null, keep: false, dryRun: false };
const flags = { "--model": "model", "--runs": "runs", "--max-turns": "maxTurns", "--cases": "cases", "--split": "split" };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === "--keep") opts.keep = true;
  else if (argv[i] === "--dry-run") opts.dryRun = true;
  else if (flags[argv[i]] && argv[i + 1] !== undefined) opts[flags[argv[i]]] = argv[++i];
  else die(`unknown or incomplete option: ${argv[i]}`);
}
opts.runs = Number(opts.runs);
opts.maxTurns = Number(opts.maxTurns);

function die(msg) {
  console.error(`error: ${msg}`);
  process.exit(1);
}

let cases = JSON.parse(readFileSync(CASES, "utf8")).triggers;
cases.forEach((c, i) => {
  const ok = typeof c.id === "string" && typeof c.query === "string" && (c.expect_skill === null || SKILLS.includes(c.expect_skill));
  if (!ok) die(`triggers[${i}] needs id, query and expect_skill of one of ${SKILLS.join(", ")} or null`);
});
if (opts.cases) cases = cases.filter((c) => c.id.includes(opts.cases));
if (opts.split) cases = cases.filter((c) => c.split === opts.split);
if (!cases.length) die("no cases selected");

if (opts.dryRun) {
  for (const c of cases) console.log(`${c.id}  expect=${c.expect_skill ?? "null"}  split=${c.split ?? "-"}  ${JSON.stringify(c.query)}`);
  console.log(`\n${cases.length} cases x ${opts.runs} runs on ${opts.model}. Dry run: nothing executed.`);
  process.exit(0);
}

if (spawnSync("claude", ["--version"]).error) die("the `claude` CLI is not on PATH");

let cost = 0;

// Which of the three skills the model invoked for this query. Project settings only, so skills installed for the user do not compete.
function fired(query) {
  const ws = mkdtempSync(join(tmpdir(), "bw-skill-eval-"));
  for (const s of SKILLS) cpSync(join(SKILLS_DIR, s), join(ws, ".claude", "skills", s), { recursive: true });
  const r = spawnSync("claude", [
    "-p", query, "--model", opts.model, "--setting-sources", "project", "--strict-mcp-config",
    "--output-format", "stream-json", "--verbose", "--max-turns", String(opts.maxTurns), "--dangerously-skip-permissions",
  ], { cwd: ws, encoding: "utf8", maxBuffer: 256 * 1024 * 1024, env: { ...process.env, BROWSER: "true" } });
  if (!opts.keep) rmSync(ws, { recursive: true, force: true });
  const events = (r.stdout || "").split("\n").flatMap((l) => { try { return [JSON.parse(l)]; } catch { return []; } });
  const result = events.find((e) => e.type === "result");
  if (!result) die(`no result event from claude (exit ${r.status}): ${(r.stderr || r.stdout || "").slice(0, 400)}`);
  if (result.is_error && result.subtype !== "error_max_turns") die(`claude failed: ${String(result.result).slice(0, 400)}`);
  cost += result.total_cost_usd || 0;
  const used = new Set();
  for (const e of events) {
    if (e.type !== "assistant") continue;
    for (const b of e.message?.content ?? []) {
      if (b.type === "tool_use" && b.name === "Skill" && SKILLS.includes(b.input?.skill)) used.add(b.input.skill);
    }
  }
  return used;
}

let failed = 0;
console.log(`model: ${opts.model}  runs/case: ${opts.runs}  cases: ${cases.length}  skills: ${SKILLS.join(", ")}`);
for (const c of cases) {
  let right = 0;
  let wrong = 0;
  for (let i = 0; i < opts.runs; i++) {
    const used = fired(c.query);
    if (c.expect_skill === null) wrong += used.size ? 1 : 0;
    else {
      right += used.has(c.expect_skill) ? 1 : 0;
      wrong += [...used].some((s) => s !== c.expect_skill) ? 1 : 0;
    }
  }
  const ok = c.expect_skill === null ? wrong === 0 : right >= opts.runs * 2 / 3;
  if (!ok) failed++;
  const what = c.expect_skill === null ? `must not fire; fired ${wrong}/${opts.runs}` : `${c.expect_skill}: fired ${right}/${opts.runs}, another skill too ${wrong}/${opts.runs}`;
  console.log(`${ok ? "PASS" : "FAIL"}  ${c.id}  [${what}]`);
}
console.log(`\n${cases.length - failed} passed, ${failed} failed, spend $${cost.toFixed(4)}`);
process.exit(failed ? 1 : 0);
