#!/usr/bin/env node
// Puts the built pages in site/ on a local branch called gh-pages, as one commit with no parents.
//
//   node tools/build.mjs && node tools/publish-pages.mjs
//
// It does not push. The branch is rebuilt from nothing each time, so the rendered files never pile up in history.
// The working tree and the current branch are left alone.
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const site = join(root, "site");
if (!existsSync(join(site, "index.html"))) {
  console.error("site/ is empty. Run: node tools/build.mjs");
  process.exit(1);
}

const tmp = mkdtempSync(join(tmpdir(), "pages-index-"));
const env = { ...process.env, GIT_INDEX_FILE: join(tmp, "index") };
const git = (args, opts = {}) => execFileSync("git", args, { cwd: root, encoding: "utf8", ...opts }).trim();

try {
  const source = git(["rev-parse", "--short", "HEAD"]);
  // --force: site/ is in .gitignore on the main branch.
  git(["--work-tree", site, "add", "--all", "--force", "."], { env });
  const tree = git(["write-tree"], { env });
  const commit = git(["commit-tree", tree, "-m", `Rendered pages, built from ${source}`], { env });
  git(["update-ref", "refs/heads/gh-pages", commit]);
  console.log(`gh-pages is now ${commit.slice(0, 10)} (built from ${source}). Nothing was pushed.`);
} finally {
  rmSync(tmp, { recursive: true, force: true });
}
