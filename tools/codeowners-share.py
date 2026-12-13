#!/usr/bin/env python3
"""Counts how much of a repository each CODEOWNERS entry owns.

    python3 tools/codeowners-share.py /path/to/clients
    python3 tools/codeowners-share.py /path/to/server @bitwarden/team-platform-dev

It reads .github/CODEOWNERS in the checkout, matches every file from `git ls-files` against it,
and prints files and source lines for each set of owners. With a team handle as the second
argument it also prints that team's total, counting files it owns together with another team.

The matching follows GitHub's documented rules: the last matching line wins, a pattern with a
slash in it is anchored to the repository root, matching is case-sensitive, and a line with a
pattern and no owner removes the owner. Text after " #" on a rule line is treated as a comment.
This is a reading of those rules, not GitHub's own code, so treat the result as close, not exact.

"Source lines" are lines, comments and blank lines included, in files ending in one of EXT.
"""
import collections
import os
import re
import subprocess
import sys

EXT = (".ts", ".tsx", ".html", ".rs", ".cs", ".sql", ".scss", ".css", ".md")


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


def read_rules(repo):
    rules = []
    with open(os.path.join(repo, ".github", "CODEOWNERS"), encoding="utf8") as fh:
        for number, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            line = line.split(" #")[0]
            parts = line.split()
            rules.append((number, parts[0], to_regex(parts[0]), tuple(parts[1:])))
    return rules


def count_lines(path):
    try:
        with open(path, "rb") as fh:
            return fh.read().count(b"\n")
    except OSError:
        return 0


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    repo = sys.argv[1]
    team = sys.argv[2] if len(sys.argv) > 2 else None
    rules = read_rules(repo)
    listed = subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, text=True, check=True)
    files = [f for f in listed.stdout.split("\n") if f]

    file_count, line_count = collections.Counter(), collections.Counter()
    total_lines, matched_rules = 0, set()
    for f in files:
        last = None
        for rule in rules:
            if rule[2].match(f):
                last = rule
                matched_rules.add(rule[0])
        key = "(no rule matches)" if last is None else (" ".join(last[3]) or "(owner removed)")
        file_count[key] += 1
        if f.endswith(EXT):
            n = count_lines(os.path.join(repo, f))
            line_count[key] += n
            total_lines += n

    head = subprocess.run(["git", "-C", repo, "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True)
    print(f"{repo} at {head.stdout.strip()}: {len(files)} files, {total_lines} source lines")
    for key in sorted(file_count, key=lambda k: -line_count[k]):
        share = 100 * line_count[key] / total_lines if total_lines else 0
        print(f"  {key:78s} files={file_count[key]:6d} lines={line_count[key]:8d} {share:5.1f}%")
    if team:
        keys = [k for k in file_count if team in k.split()]
        team_files = sum(file_count[k] for k in keys)
        team_lines = sum(line_count[k] for k in keys)
        share = 100 * team_lines / total_lines if total_lines else 0
        print(f"\n{team}, alone or with another team: files={team_files} lines={team_lines} {share:.1f}%")
    unused = [(r[0], r[1]) for r in rules if r[0] not in matched_rules]
    print(f"\nRule lines that match no tracked file: {len(unused)}")
    for number, pattern in unused:
        print(f"  line {number}: {pattern}")


if __name__ == "__main__":
    main()
