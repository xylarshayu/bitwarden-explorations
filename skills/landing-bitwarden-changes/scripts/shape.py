#!/usr/bin/env python3
"""Reports the shape of a change: effective size, owning teams, and a few signals reviewers act on.

    python3 shape.py --base origin/main                  the current branch against a base, in a git checkout
    python3 shape.py --paths planned-files.txt           a plan: one path per line, no sizes yet
    python3 shape.py --numstat diff.numstat              output of `git diff --numstat` saved to a file
    python3 shape.py --base origin/main --json           the same report as JSON
    python3 shape.py --base origin/main --strict         exit 1 when there is a warning

It needs Python 3 and nothing else. With --base it runs `git diff` and reads nothing but the diff.

"Effective lines" are added plus deleted lines without lock files, non-English locale files, snapshots,
images and generated API code: the files a reviewer does not read line by line.

Owning teams come from the CODEOWNERS file (default .github/CODEOWNERS). The matching follows GitHub's
documented rules: the last matching line wins, a pattern with a slash is anchored to the repository root,
matching is case-sensitive, and a line with a pattern and no owner removes the owner. It is a reading of
those rules, not GitHub's own code, so treat the result as close, not exact.

The history figures printed next to the size band are for merged pull requests in bitwarden/clients,
14 December 2025 to 14 December 2026. See ../references/evidence.md for how they were counted.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys

LOCK = re.compile(r"(package-lock\.json|Cargo\.lock|pnpm-lock\.yaml|packages\.lock\.json|yarn\.lock)$")
GENERATED = re.compile(
    r"(\.snap$|\.openapi-generator/|bitwarden-api-(api|identity)/src/|Migrations/.*\.Designer\.cs$"
    r"|DatabaseContextModelSnapshot\.cs$|\.svg$|\.png$|\.jpg$|\.lock$)"
)
LOCALE = re.compile(r"(_locales|locales)/([A-Za-z_\-]+)/messages\.json$")
TEST = re.compile(r"(\.spec\.tsx?$|\.test\.tsx?$|(^|/)tests?/|Tests?/|\.Test/|_test\.rs$|(^|/)e2e/)")
CODE = re.compile(r"\.(ts|tsx|html|rs|cs|sql|scss|css|js|mjs)$")

# (upper bound of the band, label, share approved in one round, share with changes requested, median hours)
BANDS = [
    (10, "1 to 10", 89, 2, 22),
    (50, "11 to 50", 73, 6, 62),
    (200, "51 to 200", 60, 9, 90),
    (500, "201 to 500", 43, 17, 117),
    (1000, "501 to 1,000", 29, 24, 127),
    (2000, "1,001 to 2,000", 28, 35, 192),
    (None, "over 2,000", 32, 26, 98),
]

# Patterns on added lines that reviewers in these repositories ask about. (file pattern, line pattern, message)
SIGNALS = [
    (r"\.ts$", r"@ts-strict-ignore", "adds @ts-strict-ignore: new files are expected to be strict"),
    (r"\.ts$", r"^\s*(export\s+)?(declare\s+)?(const\s+)?enum\s+\w+", "adds a TypeScript enum: use a const object and a type"),
    (r"\.html$", r"\*ngIf|\*ngFor|\[ngSwitch\]", "adds *ngIf / *ngFor: new templates use @if / @for"),
    (r"\.ts$", r"ChangeDetectionStrategy\.Default", "adds a component with default change detection: new components use OnPush"),
    (r"\.(ts|html)$", r"(?<![\w-])(?:class|ngClass|\[class\])\s*=\s*\"[^\"]*(?<![\w-])(?:d-flex|mt-\d|mb-\d|p-\d|col-\d|text-muted)(?![\w-])", "looks like a Bootstrap class: styles use Tailwind with the tw- prefix"),
    (r"\.(ts|rs|cs)$", r"console\.log\(|println!\(|Console\.WriteLine\(", "adds a print statement: check that nothing sensitive is logged, and that it should stay"),
    (r"\.cs$", r"#nullable disable", "adds #nullable disable: new server files are expected to be nullable-aware"),
    (r"\.ts$", r"\bstateService\.", "adds a call to the legacy state service: use the state provider"),
]


def to_regex(pattern):
    anchored = "/" in pattern.rstrip("/")
    p = pattern.lstrip("/")
    dir_only = p.endswith("/")
    p = p.rstrip("/")
    out, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            out += ".*"
            i += 2
        elif p[i] == "*":
            out += "[^/]*"
            i += 1
        elif p[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(p[i])
            i += 1
    pre = "" if anchored else "(?:.*/)?"
    if dir_only:
        return re.compile("^" + pre + out + "/.*$")
    if p.endswith("/*") and not p.endswith("**"):
        return re.compile("^" + pre + out + "$")
    return re.compile("^" + pre + out + "(?:/.*)?$")


def parse_codeowners(text):
    rules = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = line.split(" #")[0]
        parts = line.split()
        rules.append((to_regex(parts[0]), tuple(parts[1:])))
    return rules


def owners_of(rules, path, ignore):
    found = ()
    for regex, owners in rules:
        if regex.match(path):
            found = owners
    return tuple(o for o in found if not any(word in o for word in ignore))


def parse_numstat(text):
    """Returns [(path, added, deleted)]. Binary files, shown as '-', count as zero lines."""
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        added = int(parts[0]) if parts[0].isdigit() else 0
        deleted = int(parts[1]) if parts[1].isdigit() else 0
        path = parts[2]
        # a rename is shown as "old => new" or "dir/{old => new}/file"; keep the new path
        brace = re.search(r"\{([^{}]*) => ([^{}]*)\}", path)
        if brace:
            path = (path[: brace.start()] + brace.group(2) + path[brace.end():]).replace("//", "/")
        elif " => " in path:
            path = path.split(" => ")[1]
        rows.append((path, added, deleted))
    return rows


def classify(path):
    if LOCK.search(path):
        return "lock"
    locale = LOCALE.search(path)
    if locale and locale.group(2) != "en":
        return "locale"
    if GENERATED.search(path):
        return "generated"
    if TEST.search(path):
        return "test"
    if CODE.search(path):
        return "code"
    return "other"


def band_for(lines):
    for upper, label, one_round, changes_requested, hours in BANDS:
        if upper is None or lines <= upper:
            return {"band": label, "one_round_pct": one_round, "changes_requested_pct": changes_requested, "median_hours": hours}


def scan_added(diff_text):
    """Returns [(path, line number, message)] for added lines matching a signal."""
    hits, path, number = [], None, 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            continue
        hunk = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
        if hunk:
            number = int(hunk.group(1))
            continue
        if path is None or line.startswith("---"):
            continue
        if line.startswith("+"):
            if classify(path) in ("code", "test"):
                for file_rx, line_rx, message in SIGNALS:
                    if re.search(file_rx, path) and re.search(line_rx, line[1:]):
                        hits.append((path, number, message))
            number += 1
        elif not line.startswith("-"):
            number += 1
    return hits


def build_report(rows, rules, ignore, signals=()):
    kinds = collections.Counter()
    effective = 0
    teams = collections.defaultdict(lambda: {"files": 0, "lines": 0})
    unowned, locale_files, lock_files = [], [], []
    for path, added, deleted in rows:
        kind = classify(path)
        kinds[kind] += 1
        if kind == "locale":
            locale_files.append(path)
        if kind == "lock":
            lock_files.append(path)
        if kind in ("lock", "locale", "generated"):
            continue
        effective += added + deleted
        owners = owners_of(rules, path, ignore)
        if not owners:
            unowned.append(path)
        for owner in owners:
            teams[owner]["files"] += 1
            teams[owner]["lines"] += added + deleted
    sized = any(a or d for _, a, d in rows)
    report = {
        "files": len(rows),
        "effective_lines": effective if sized else None,
        "history_for_band": band_for(effective) if sized else None,
        "teams": {name: teams[name] for name in sorted(teams, key=lambda n: (-teams[n]["files"], n))},
        "unowned_files": unowned,
        "kinds": dict(kinds),
        "signals": [{"path": p, "line": n, "message": m} for p, n, m in signals],
        "warnings": [],
    }
    warn = report["warnings"].append
    count = len(teams)
    if sized and effective > 500:
        warn("Over 500 effective lines. Split it, or say in the description what is mechanical or moved unchanged.")
    if count >= 3 and (not sized or effective > 200):
        warn(f"{count} owning teams. Cut by owner: over 200 lines, three or more teams is the slowest shape in the history.")
    elif count == 2 and sized and effective > 200:
        warn("Two owning teams and over 200 lines. Consider one pull request per team, or add a per-team guide to the description.")
    if locale_files:
        warn(f"{len(locale_files)} non-English locale file(s) changed. Only the English file is edited by hand.")
    if lock_files and kinds["code"] + kinds["test"] > 0:
        warn("A lock file changes together with code. A dependency change is usually its own pull request.")
    if sized and effective > 50 and kinds["code"] > 0 and kinds["test"] == 0:
        warn("Code changes over 50 lines with no test file. Most features and fixes of this size carry tests.")
    return report


def print_report(report, out=sys.stdout):
    w = lambda s="": print(s, file=out)
    w(f"Files: {report['files']}")
    if report["effective_lines"] is not None:
        h = report["history_for_band"]
        w(f"Effective lines: {report['effective_lines']}  (band {h['band']})")
        w(f"  In this band, historically: {h['one_round_pct']}% approved in one round, "
          f"{h['changes_requested_pct']}% drew a change request, median {h['median_hours']} hours from ready to merge.")
    else:
        w("Effective lines: not known yet (a list of paths has no sizes)")
    w(f"Owning teams: {len(report['teams'])}")
    for name, t in report["teams"].items():
        lines = f", {t['lines']} lines" if report["effective_lines"] is not None else ""
        w(f"  {name}: {t['files']} file(s){lines}")
    if report["unowned_files"]:
        w(f"Files no CODEOWNERS rule matches: {len(report['unowned_files'])}")
    w("Kinds: " + ", ".join(f"{k} {v}" for k, v in sorted(report["kinds"].items())))
    if report["signals"]:
        w("Added lines a reviewer is likely to ask about:")
        for s in report["signals"]:
            w(f"  {s['path']}:{s['line']}  {s['message']}")
    if report["warnings"]:
        w("Warnings:")
        for text in report["warnings"]:
            w(f"  - {text}")
    else:
        w("Warnings: none")


def git(args):
    return subprocess.run(["git"] + args, check=True, capture_output=True, text=True).stdout


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report the size, owners and review signals of a change.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--base", help="git ref to compare the current branch against, for example origin/main")
    src.add_argument("--paths", help="file with one planned path per line")
    src.add_argument("--numstat", help="file holding `git diff --numstat` output")
    ap.add_argument("--codeowners", default=os.path.join(".github", "CODEOWNERS"))
    ap.add_argument("--ignore-owner", action="append", default=["tech-leads"],
                    help="leave out owners whose handle contains this text (default: tech-leads)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 when there is a warning")
    args = ap.parse_args(argv)

    try:
        with open(args.codeowners, encoding="utf8") as fh:
            rules = parse_codeowners(fh.read())
    except OSError:
        print(f"No CODEOWNERS file at {args.codeowners}; owners will be empty.", file=sys.stderr)
        rules = []

    signals = []
    if args.base:
        rows = parse_numstat(git(["diff", "--numstat", f"{args.base}...HEAD"]))
        signals = scan_added(git(["diff", "-U0", f"{args.base}...HEAD"]))
    elif args.numstat:
        with open(args.numstat, encoding="utf8") as fh:
            rows = parse_numstat(fh.read())
    else:
        with open(args.paths, encoding="utf8") as fh:
            rows = [(line.strip(), 0, 0) for line in fh if line.strip() and not line.startswith("#")]

    report = build_report(rows, rules, args.ignore_owner, signals)
    if args.json:
        json.dump(report, sys.stdout, indent=2)
        print()
    else:
        print_report(report)
    return 1 if args.strict and report["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
