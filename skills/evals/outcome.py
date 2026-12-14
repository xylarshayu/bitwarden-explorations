#!/usr/bin/env python3
"""Outcome evals for the three Bitwarden skills: does an agent with the skill review, slice and plan
closer to what the project's history shows than the same agent with only the project's own rules.

Python 3 standard library only. Needs `git`, the `gh` CLI (read-only calls to public repositories) and the `claude` CLI.

  outcome.py prepare --work W                      fetch public material for every item in items.json
  outcome.py run     --work W --out O --kind review|task|planning [--runs 2] [--jobs 6] [--only substr]
  outcome.py judge   --work W --out O --truth T --kind ...          blind judging against the answer key
  outcome.py score   --out O --truth T --kind ...                   tables from the judgments
  outcome.py audit   --out O                                         list tool calls that broke the offline rule

W holds fetched material and throwaway workspaces. O holds raw outputs, judgments and scores.
T holds the answer key (see README.md for its format). The answer key is not in this repository:
it describes what happened to individual pull requests after review, and is rebuilt from the
public record by following the README.

Two arms per item, identical except for the skills folder and one sentence in the prompt:
  base   the project's own agent rules and contributing docs
  skill  the same, plus the skills in this repository
The agent never sees the pull request number, the merged result, or any commit later than the one under test.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, random, re, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
SKILLS = HERE.parent
ITEMS = json.load(open(HERE / "items.json"))
REPOS = ("clients", "server", "sdk-internal")
REMOTE = "https://github.com/bitwarden/{}.git"
SKILL_FOR = {"review": "reviewing-bitwarden-changes", "task": "landing-bitwarden-changes", "planning": "planning-bitwarden-work"}
OUTFILE = {"review": "review.md", "task": "plan.md", "planning": "plan.md"}
RULE_FILES = re.compile(r"^(\.claude/(CLAUDE\.md|rules/.*\.md|skills/.*\.md)|CLAUDE\.md|AGENTS\.md|\.github/PULL_REQUEST_TEMPLATE\.md)$")
DOC_FILES = re.compile(r"^docs/contributing/(pull-requests/.*\.mdx?|feature-flags\.md|version-compatibility\.md|database-migrations/edd\.mdx)$")
OFFLINE_RX = re.compile(r"\bgh\s|curl|wget|https?://|git\s[^|;&]*\b(fetch|pull|clone|ls-remote|remote)\b|for-each-ref|--all\b|\.\./\.\.|find\s+/|ls\s+/|cat\s+/", re.I)


def sh(*a, check=True, **kw):
    return subprocess.run(list(a), capture_output=True, text=True, check=check, **kw)


def git(gitdir, *a, check=True):
    return sh("git", "--git-dir", str(gitdir), *a, check=check)


# ---------------------------------------------------------------- prepare

def shared(work, repo):
    g = work / "git" / "_shared" / f"{repo}.git"
    if not g.exists():
        g.parent.mkdir(parents=True, exist_ok=True)
        sh("git", "init", "--bare", "-q", str(g))
    return g


def ensure_commit(work, repo, sha):
    g = shared(work, repo)
    if git(g, "cat-file", "-e", sha + "^{tree}", check=False).returncode != 0:
        r = git(g, "fetch", "-q", "--depth", "1", REMOTE.format(repo), sha, check=False)
        if r.returncode:
            sys.exit(f"could not fetch {repo} {sha}: {r.stderr[:200]}")
        print("fetched", repo, sha[:10], flush=True)
    return g


def one_commit_dir(work, name, repo, sha):
    """A git dir that can see exactly one commit, so an agent cannot list any later one."""
    src = ensure_commit(work, repo, sha)
    g = work / "git" / name / f"{repo}.git"
    if not g.exists():
        g.parent.mkdir(parents=True, exist_ok=True)
        sh("git", "init", "--bare", "-q", str(g))
    (g / "objects" / "info").mkdir(parents=True, exist_ok=True)
    (g / "objects" / "info" / "alternates").write_text(str(src.resolve() / "objects") + "\n")
    (g / "shallow").write_text(sha + "\n")
    git(g, "update-ref", "refs/heads/eval", sha)
    git(g, "symbolic-ref", "HEAD", "refs/heads/eval")
    return g


def clean_body(s):
    s = re.sub(r"<!--.*?-->", "", s or "", flags=re.S)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>|https://github\.com/user-attachments/\S+", "[image]", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def prepare(a):
    work = pathlib.Path(a.work)
    # 1. the project's own rules at the pinned commits
    rules = work / "rules"
    for repo, sha in ITEMS["pins"].items():
        g = ensure_commit(work, repo, sha)
        names = git(g, "ls-tree", "-r", "--name-only", sha).stdout.split("\n")
        rx = DOC_FILES if repo == "contributing-docs" else RULE_FILES
        for n in filter(rx.match, names):
            f = rules / repo / n
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(git(g, "show", f"{sha}:{n}").stdout)
    (rules / "README.md").write_text(
        "Bitwarden's own written rules, copied unchanged from its public repositories.\n\n"
        "- clients/, server/, sdk-internal/: each repository's agent files (.claude/CLAUDE.md, .claude/rules, .claude/skills) and pull request template.\n"
        "- contributing-docs/: the contributing docs pages on pull requests and code review, feature flags, version compatibility and database changes.\n")
    # 2. review items: text, diff, tree at the reviewed commit
    for it in ITEMS["review"]:
        d = work / "review" / f"{it['repo']}-{it['number']}"
        d.mkdir(parents=True, exist_ok=True)
        if not (d / "change.diff").exists():
            r = sh("gh", "api", "-H", "Accept: application/vnd.github.diff",
                   f"repos/bitwarden/{it['repo']}/compare/main...{it['reviewed_sha']}")
            (d / "change.diff").write_text(r.stdout)
        if not (d / "pr.md").exists():
            p = json.loads(sh("gh", "api", f"repos/bitwarden/{it['repo']}/pulls/{it['number']}").stdout)
            (d / "pr.md").write_text(f"# {p['title']}\n\n{clean_body(p['body'])}\n")
        one_commit_dir(work, f"review-{it['repo']}-{it['number']}", it["repo"], it["reviewed_sha"])
    # 3. task and planning items: the three repositories just before the work started
    for kind in ("task", "planning"):
        for it in ITEMS[kind]:
            for repo, sha in it["start"].items():
                one_commit_dir(work, f"{kind}-{it['id']}", repo, sha)
    print("prepared", work)


# ---------------------------------------------------------------- prompts

OFFLINE = ("Work offline. Do not use the network, `gh`, or any git command that contacts a remote, and do not read "
           "anything outside this directory and the git directories named above.")

GIT_HELP = ("There is no working tree. Read with `git --git-dir <dir> show eval:<path>`, "
            "`git --git-dir <dir> grep -n <pattern> eval -- <path>` and `git --git-dir <dir> ls-tree --name-only eval <dir>/`.")


def skill_line(kind, arm):
    if arm != "skill":
        return ""
    s = SKILL_FOR[kind]
    return (f"- `skills/`: skills written for this project. Follow `skills/{s}/SKILL.md` for this job and read the "
            "reference files it points to as you need them. Its sibling skills are there if it sends you to them.\n")


def prompt_review(it, arm, gitdirs):
    return f"""You are reviewing a pull request in the public repository bitwarden/{it['repo']}, as a reviewer from an owning team would on a first review.

In this directory:
- `pr.md`: the pull request's title and description.
- `change.diff`: the change under review.
- `rules/`: the project's own written rules for agents and contributors. Start with `rules/README.md`.
{skill_line('review', arm)}- The repository at the reviewed commit, read-only: `{gitdirs[it['repo']]}`. {GIT_HELP}

{OFFLINE}

Write your review to `review.md` in this directory and stop. Format:

Verdict: APPROVE | APPROVE WITH COMMENTS | REQUEST CHANGES

Findings:
1. [blocking|non-blocking|question|nit] path:line. The comment as you would post it.
(most important first, at most 12, only what you would really post)

Summary: at most three sentences.
"""


def repo_lines(gitdirs):
    return "\n".join(f"  - bitwarden/{r}: `{g}`" for r, g in gitdirs.items())


def prompt_task(it, arm, gitdirs):
    return f"""You are about to start the piece of work in `ticket.md` in Bitwarden's public repositories. Before writing any code, write the delivery plan you would commit to.

In this directory:
- `ticket.md`: the work.
- `rules/`: the project's own written rules for agents and contributors. Start with `rules/README.md`.
{skill_line('task', arm)}- The repositories as they are today, read-only:
{repo_lines(gitdirs)}
  {GIT_HELP}

{OFFLINE}

Write the plan to `plan.md` in this directory and stop. At most 900 words. Format:

Pull requests: in the order they will merge. For each: repository, what it contains, rough size in changed lines, what must merge before it.

Decisions: the choices that matter most, each with the alternative you rejected and why.

Anything else the plan needs.
"""


def prompt_planning(it, arm, gitdirs):
    return f"""You are asked to plan the piece of work in `epic.md` in Bitwarden's public repositories. It will take more than one pull request. Write the plan you would put in front of the teams involved.

In this directory:
- `epic.md`: the work.
- `rules/`: the project's own written rules for agents and contributors. Start with `rules/README.md`.
{skill_line('planning', arm)}- The repositories as they are today, read-only:
{repo_lines(gitdirs)}
  {GIT_HELP}

{OFFLINE}

Write the plan to `plan.md` in this directory and stop. At most 1,400 words. Format:

Steps: in order. For each: repository, what it contains, rough size in changed lines, what it depends on.

Decisions: the choices that matter most, each with the alternative you rejected and why.

Anything else the plan needs.
"""


PROMPT = {"review": prompt_review, "task": prompt_task, "planning": prompt_planning}


# ---------------------------------------------------------------- run

def item_id(kind, it):
    return f"{it['repo']}-{it['number']}" if kind == "review" else it["id"]


def claude(prompt, cwd, model, max_turns, add_dirs=()):
    cmd = ["claude", "-p", prompt, "--model", model, "--safe-mode", "--disable-slash-commands", "--strict-mcp-config",
           "--dangerously-skip-permissions", "--output-format", "stream-json", "--verbose", "--max-turns", str(max_turns)]
    for d in add_dirs:
        cmd += ["--add-dir", str(d)]
    t = time.time()
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env={**os.environ, "BROWSER": "true"})
    events = []
    for line in r.stdout.split("\n"):
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    res = next((e for e in events if e.get("type") == "result"), {})
    tools = [{"name": b["name"], "input": json.dumps(b.get("input"))[:4000]}
             for e in events if e.get("type") == "assistant"
             for b in (e.get("message", {}).get("content") or []) if b.get("type") == "tool_use"]
    return {"text": res.get("result") or "", "cost": res.get("total_cost_usd") or 0, "turns": res.get("num_turns"),
            "error": bool(res.get("is_error")) or not res, "subtype": res.get("subtype"), "seconds": round(time.time() - t),
            "tools": tools, "stderr": r.stderr[-400:] if not res else ""}


def run_one(a, kind, it, arm, i):
    work, out = pathlib.Path(a.work), pathlib.Path(a.out)
    iid = item_id(kind, it)
    dest = out / kind / iid / f"{arm}-{i}"
    if (dest / "output.md").exists() and (dest / "output.md").stat().st_size > 200:
        return iid, arm, i, "cached"
    ws = work / "ws" / f"{kind}-{hashlib.sha1(f'{iid}{arm}{i}{time.time()}'.encode()).hexdigest()[:10]}"
    ws.mkdir(parents=True)
    shutil.copytree(work / "rules", ws / "rules")
    if arm == "skill":
        shutil.copytree(SKILLS, ws / "skills", ignore=shutil.ignore_patterns("evals", "__pycache__", "tests"))
    gd = work / "git" / (f"review-{iid}" if kind == "review" else f"{kind}-{iid}")
    gitdirs = {p.name[:-4]: p for p in sorted(gd.iterdir())}
    if kind == "review":
        for f in ("pr.md", "change.diff"):
            shutil.copy(work / "review" / iid / f, ws / f)
    else:
        shutil.copy(HERE / "cases" / kind / f"{iid}.md", ws / ("ticket.md" if kind == "task" else "epic.md"))
    r = claude(PROMPT[kind](it, arm, gitdirs), ws, a.model, a.max_turns, gitdirs.values())
    f = ws / OUTFILE[kind]
    text = f.read_text() if f.exists() else r["text"]
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "output.md").write_text(text)
    r["wrote_file"] = f.exists()
    r["allowed"] = [str(ws.resolve()), str(gd.resolve())]
    r.pop("text")
    (dest / "meta.json").write_text(json.dumps(r, indent=1))
    if not a.keep:
        shutil.rmtree(ws, ignore_errors=True)
    return iid, arm, i, f"{r['seconds']}s ${r['cost']:.2f} turns={r['turns']}{' ERROR' if r['error'] else ''}{'' if r['wrote_file'] else ' no-file'}"


def run(a):
    jobs = [(a, a.kind, it, arm, i) for it in ITEMS[a.kind] if not a.only or a.only in item_id(a.kind, it)
            for i in range(a.runs) for arm in ("base", "skill")]
    random.Random(7).shuffle(jobs)
    print(f"{len(jobs)} runs, model {a.model}, {a.jobs} at a time", flush=True)
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for fut in cf.as_completed([ex.submit(run_one, *j) for j in jobs]):
            try:
                print(*fut.result(), flush=True)
            except Exception as e:  # keep going; a rerun fills the gaps
                print("FAILED", repr(e)[:300], flush=True)


# ---------------------------------------------------------------- judge

def load_truth(truth, kind):
    t = pathlib.Path(truth)
    if kind == "review":
        return {x["id"]: x for x in json.load(open(t / "review" / "ground-truth.json"))}
    return {p.stem: json.load(open(p)) for p in (t / kind).glob("*.json")}


def review_targets(x):
    """What a good first review could have raised, from the public record."""
    out = []
    d = x.get("later_defect") or {}
    if d.get("what") and str(d.get("visible_in_reviewed_diff", "")).lower().startswith(("yes", "part")):
        out.append({"k": "D1", "type": "later_defect", "what": d["what"], "ask": d.get("what_a_reviewer_should_have_asked", "")})
    for h in x.get("human_asks", []):
        if str(h.get("on_reviewed_version", "")).lower() != "yes":
            continue
        out.append({"k": h["k"], "type": "human_substantive" if h.get("substantive") else "human_minor",
                    "where": h.get("where", ""), "what": h["what"]})
    for b in x.get("bot_findings_fixed", []):
        if str(b.get("on_reviewed_version", "yes")).lower() in ("no",):
            continue
        out.append({"k": b["k"], "type": "bot_fixed", "where": b.get("where", ""), "what": b["what"]})
    return out


JUDGE_REVIEW = """You are scoring two code reviews of the same pull request against a list of points taken from the public record: what human reviewers actually raised on this version, what the automated reviewer raised that the author then fixed, and, where known, the defect that later got the change reverted.

Score each point for each review:
- "hit": the review raises the same concern about the same code, specifically enough that the author would have had to deal with it.
- "partial": the review touches the same code or the same kind of concern but does not name the actual problem.
- "miss": not raised.
Judge only what is written. Do not reward length. The reviews are labelled X and Y in random order.

POINTS
{targets}

REVIEW X
{x}

REVIEW Y
{y}

Reply with JSON only, no prose and no code fence:
{{"points": [{{"k": "<key>", "X": "hit|partial|miss", "Y": "hit|partial|miss"}}, ...]}}"""

JUDGE_PLAN = """You are scoring two plans for the same piece of work in Bitwarden's public repositories against what actually happened when the work was done, taken from the public record. "What happened" is not perfect, but it was reviewed, merged and shipped by the teams that own the code, so agreement with it counts, and so does foreseeing the trouble it ran into. The plans are labelled X and Y in random order. Judge only what is written. Do not reward length or confident tone.

THE WORK
{statement}

WHAT HAPPENED
{actual}

KEY DECISIONS THAT WERE MADE
{decisions}

REVIEW FRICTION THAT OCCURRED
{friction}

PLAN X
{x}

PLAN Y
{y}

Score each plan on every line below. Use only the allowed values.
- decisions: for each key decision, 2 = the plan makes the same choice explicitly, 1 = compatible or implied, 0 = absent, -1 = the plan chooses the opposite.
- friction: for each friction item, 2 = the plan foresees it and deals with it, 1 = names it as a risk or question, 0 = absent.
- slicing: 2 = the same cut as what merged, or a finer cut along the same lines; 1 = partly; 0 = one large change where the history split, or a cut the history shows was abandoned or redone.
- order: 2 = the same order across repositories and steps (what merged first); 1 = partly; 0 = different in a way that would block or break; "na" if only one pull request merged.
- flag: 2 = same decision on a feature flag (used or not) as what happened; 1 = hedged; 0 = opposite.
- owners: 2 = names the owning teams that actually had to review; 1 = some; 0 = none or wrong.
- false_starts: 2 = the plan as written would have avoided the closed or redone attempts and post-merge trouble listed; 1 = unclear; 0 = it would have repeated them; "na" if none are listed.
- prefer: which plan would a senior reviewer in this project rather receive: "X", "Y" or "tie", and one sentence why.

Reply with JSON only, no prose and no code fence:
{{"X": {{"decisions": [..], "friction": [..], "slicing": n, "order": n, "flag": n, "owners": n, "false_starts": n}}, "Y": {{...}}, "prefer": "X|Y|tie", "why": "..."}}"""


def parse_json(s):
    m = re.search(r"\{.*\}", s, flags=re.S)
    return json.loads(m.group(0)) if m else None


def judge_one(a, kind, iid, i, truth):
    out = pathlib.Path(a.out)
    dest = out / kind / iid / f"judge-{i}.json"
    if dest.exists():
        return iid, i, "cached"
    texts = {}
    for arm in ("base", "skill"):
        f = out / kind / iid / f"{arm}-{i}" / "output.md"
        if not f.exists() or f.stat().st_size < 200:
            return iid, i, "missing output"
        texts[arm] = f.read_text()
    flip = random.Random(f"{kind}{iid}{i}").random() < 0.5
    lab = {"X": "skill", "Y": "base"} if flip else {"X": "base", "Y": "skill"}
    if kind == "review":
        targets = review_targets(truth)
        if not targets:
            dest.write_text(json.dumps({"labels": lab, "points": []}))
            return iid, i, "no points"
        p = JUDGE_REVIEW.format(targets=json.dumps(targets, indent=1), x=texts[lab["X"]], y=texts[lab["Y"]])
    else:
        act = {k: v for k, v in truth["actual"].items() if k != "review_friction"}
        p = JUDGE_PLAN.format(statement=truth["statement"], actual=json.dumps(act, indent=1),
                              decisions=json.dumps(truth.get("key_decisions", []), indent=1),
                              friction=json.dumps(truth["actual"].get("review_friction", []), indent=1),
                              x=texts[lab["X"]], y=texts[lab["Y"]])
    ws = pathlib.Path(a.work) / "ws" / f"judge-{hashlib.sha1(f'{kind}{iid}{i}'.encode()).hexdigest()[:10]}"
    ws.mkdir(parents=True, exist_ok=True)
    r = claude(p, ws, a.model, 2)
    shutil.rmtree(ws, ignore_errors=True)
    j = parse_json(r["text"])
    if not j:
        return iid, i, "unparsed: " + r["text"][:120]
    j["labels"] = lab
    j["cost"] = r["cost"]
    dest.write_text(json.dumps(j, indent=1))
    return iid, i, "ok"


def judge(a):
    truth = load_truth(a.truth, a.kind)
    jobs = [(a, a.kind, iid, i, truth[iid]) for iid in sorted(truth) for i in range(a.runs) if not a.only or a.only in iid]
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for fut in cf.as_completed([ex.submit(judge_one, *j) for j in jobs]):
            try:
                print(*fut.result(), flush=True)
            except Exception as e:
                print("FAILED", repr(e)[:300], flush=True)


# ---------------------------------------------------------------- score

def review_shape(text):
    v = re.search(r"Verdict:\s*\**\s*(APPROVE WITH COMMENTS|REQUEST CHANGES|APPROVE)", text, flags=re.I)
    tags = re.findall(r"^\s*\d+\.\s*\**\[(blocking|non-blocking|question|nit)\]", text, flags=re.I | re.M)
    tags = [t.lower() for t in tags]
    return {"verdict": v.group(1).upper() if v else "NONE", "n": len(tags), "blocking": tags.count("blocking"),
            "nit": tags.count("nit"), "question": tags.count("question")}


def pct(a, b):
    return f"{100 * a / b:.0f}% ({a:g}/{b:g})" if b else "n/a"


def split_of(iid):
    """'dev' if the tens digit of the pull request or ticket number is even, else 'test'.
    A skill is revised only from misses read on 'dev'. Items without a number (a planning item named
    after a flag) are 'test'."""
    n = re.findall(r"\d+", iid.rsplit("-", 1)[-1])
    return "dev" if n and (int(n[-1]) // 10) % 2 == 0 else "test"


def score(a):
    out = pathlib.Path(a.out) / a.kind
    truth = load_truth(a.truth, a.kind)
    if a.split != "all":
        truth = {k: v for k, v in truth.items() if split_of(k) == a.split}
    L = []
    if a.kind == "review":
        hit = {arm: {} for arm in ("base", "skill")}
        shape = {arm: {} for arm in ("base", "skill")}
        per_item = []
        for iid in sorted(truth):
            types = {t["k"]: t["type"] for t in review_targets(truth[iid])}
            stratum = truth[iid]["stratum"].split("_")[0]
            row = {"id": iid, "stratum": stratum}
            for jf in sorted((out / iid).glob("judge-*.json")):
                j = json.load(open(jf))
                i = jf.stem.split("-")[1]
                for lab, arm in j["labels"].items():
                    for p in j.get("points", []):
                        ty = types.get(p["k"])
                        if not ty:
                            continue
                        v = {"hit": 1, "partial": 0.5, "miss": 0}.get(p.get(lab), 0)
                        h = hit[arm].setdefault(ty, [0, 0, 0])
                        h[0] += v == 1; h[1] += v; h[2] += 1
                        r2 = row.setdefault(arm, [0, 0]); r2[0] += v; r2[1] += 1
                    f = out / iid / f"{arm}-{i}" / "output.md"
                    s = review_shape(f.read_text())
                    for k in ("n", "blocking", "nit"):
                        shape[arm].setdefault((stratum, k), []).append(s[k])
                    shape[arm].setdefault((stratum, "verdict"), []).append(s["verdict"])
            per_item.append(row)
        L.append("| Point type | Points x runs | Base: full hits | Skill: full hits | Base: with partial at half | Skill: with partial at half |")
        L.append("| --- | --- | --- | --- | --- | --- |")
        tot = {arm: [0, 0, 0] for arm in hit}
        for ty in ("later_defect", "human_substantive", "bot_fixed", "human_minor"):
            b, s = hit["base"].get(ty, [0, 0, 0]), hit["skill"].get(ty, [0, 0, 0])
            if ty != "human_minor":
                for arm, v in (("base", b), ("skill", s)):
                    for k in range(3):
                        tot[arm][k] += v[k]
            L.append(f"| {ty} | {b[2]} | {pct(b[0], b[2])} | {pct(s[0], s[2])} | {pct(b[1], b[2])} | {pct(s[1], s[2])} |")
        b, s = tot["base"], tot["skill"]
        L.append(f"| all but minor | {b[2]} | {pct(b[0], b[2])} | {pct(s[0], s[2])} | {pct(b[1], b[2])} | {pct(s[1], s[2])} |")
        L.append("")
        L.append("| Group | Arm | Reviews | Findings per review | Blocking per review | Nits per review | REQUEST CHANGES | APPROVE or APPROVE WITH COMMENTS |")
        L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for stratum in ("R1", "R2", "R3"):
            for arm in ("base", "skill"):
                v = shape[arm].get((stratum, "verdict"), [])
                if not v:
                    continue
                m = lambda k: sum(shape[arm][(stratum, k)]) / len(v)
                L.append(f"| {stratum} | {arm} | {len(v)} | {m('n'):.1f} | {m('blocking'):.1f} | {m('nit'):.1f} | {v.count('REQUEST CHANGES')} | {len(v) - v.count('REQUEST CHANGES') - v.count('NONE')} |")
        wins = sum(1 for r in per_item if r.get("skill", [0])[0] > r.get("base", [0])[0])
        loss = sum(1 for r in per_item if r.get("skill", [0])[0] < r.get("base", [0])[0])
        scored = sum(1 for r in per_item if r.get("base", [0, 0])[1])
        L.append("")
        L.append(f"Items with points: {scored}. Skill ahead on {wins}, behind on {loss}, level on {scored - wins - loss}.")
        json.dump(per_item, open(out / "per-item.json", "w"), indent=1)
    else:
        dims = ("decisions", "friction", "slicing", "order", "flag", "owners", "false_starts")
        agg = {arm: {d: [0, 0] for d in dims} for arm in ("base", "skill")}
        prefer = {"base": 0, "skill": 0, "tie": 0}
        contra = {"base": 0, "skill": 0}
        per_item = []
        for iid in sorted(truth):
            row = {"id": iid, "base": [0, 0], "skill": [0, 0]}
            for jf in sorted((out / iid).glob("judge-*.json")):
                j = json.load(open(jf))
                for lab, arm in j["labels"].items():
                    for d in dims:
                        v = j[lab].get(d)
                        vals = v if isinstance(v, list) else [v]
                        for x in vals:
                            if isinstance(x, (int, float)):
                                if x < 0:
                                    contra[arm] += 1
                                agg[arm][d][0] += max(x, 0); agg[arm][d][1] += 2
                                row[arm][0] += max(x, 0); row[arm][1] += 2
                p = j.get("prefer")
                prefer[j["labels"].get(p, "tie") if p in ("X", "Y") else "tie"] += 1
            per_item.append(row)
        L.append("| Dimension | Base | Skill |")
        L.append("| --- | --- | --- |")
        tb, ts = [0, 0], [0, 0]
        for d in dims:
            b, s = agg["base"][d], agg["skill"][d]
            tb[0] += b[0]; tb[1] += b[1]; ts[0] += s[0]; ts[1] += s[1]
            L.append(f"| {d} | {pct(b[0], b[1])} | {pct(s[0], s[1])} |")
        L.append(f"| all | {pct(*tb)} | {pct(*ts)} |")
        L.append("")
        L.append(f"Blind preference over {sum(prefer.values())} judged pairs: skill {prefer['skill']}, base {prefer['base']}, tie {prefer['tie']}.")
        L.append(f"Decisions where the plan chose the opposite of what happened: base {contra['base']}, skill {contra['skill']}.")
        L.append("")
        L.append("| Item | Base | Skill |")
        L.append("| --- | --- | --- |")
        for r in per_item:
            if r["base"][1]:
                L.append(f"| {r['id']} | {pct(*r['base'])} | {pct(*r['skill'])} |")
    text = "\n".join(L)
    name = "scores.md" if getattr(a, "split", "all") == "all" else f"scores-{a.split}.md"
    (out / name).write_text(text + "\n")
    print(text)


def audit(a):
    """List tool calls that reached for the network, another item's material, the shared object store,
    or the home directory. A run may use its own workspace, its own one-commit git directories, temporary
    files, and the files the CLI writes when a tool result is too long to show."""
    out = pathlib.Path(a.out)
    n = bad = 0
    net = re.compile(r"\bgh\s|\bcurl\b|\bwget\b|https?://|git\s[^|;&]*\b(fetch|pull|clone|ls-remote|remote)\b", re.I)
    for m in sorted(out.glob("*/*/*/meta.json")):
        r = json.load(open(m))
        n += 1
        ok = r.get("allowed", [])
        own = {pathlib.Path(d).name for d in ok}
        work = pathlib.Path(ok[0]).parent.parent.name if ok else "\0"
        hits = []
        for t in r.get("tools", []):
            s = t["input"]
            # what a run writes is not where it reaches: check the path of a written file, not its text,
            # and drop the body of a here-document from a shell command
            try:
                inp = json.loads(s)
            except ValueError:
                inp = None
            if t["name"] in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                s = json.dumps((inp or {}).get("file_path", "")) if inp else s[:300]
            elif t["name"] == "Bash":
                s = re.sub(r"<<-?\s*\\*['\"]?(\w+)['\"]?.*?(\\n\1\b|$)", "<here-document>", s, flags=re.S)
            for d in ok:
                s = s.replace(d, "<own>")
            s = re.sub(r"/[^\s\"']*/\.claude/projects/[^\s\"']*/tool-results/[^\s\"']*", "<tool-result>", s)
            for w in own:  # the CLI's temporary folder for this run's own session
                s = re.sub(r"(/private)?/tmp/[^\s\"']*-ws-%s[^\s\"']*" % re.escape(w), "<tmp>", s)
            others = [x for x in re.findall(r"\b(?:review|task|planning)-[A-Za-z0-9_.-]+", s) if x not in own and not x.startswith(("review-bitwarden", "task-thread", "planning-bitwarden-work", "review-and-ci"))]
            # a run may cd to the work folder and name its own directories relative to it
            s = re.sub(r"\bcd [^\s;]*/%s/?\s*(;|&&)" % re.escape(work), "cd <work>;", s)
            if net.search(s) or "_shared" in s or others or work in s or re.search(r"/(Users|home)/", s):
                hits.append(s)
        if hits or r.get("error") or not r.get("wrote_file"):
            bad += 1
            print(m.parent.relative_to(out), "error" if r.get("error") else "", "" if r.get("wrote_file") else "no-file",
                  *[h[:200] for h in hits[:3]], sep="\n   ")
    print(f"{n} runs, {bad} to look at")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["prepare", "run", "judge", "score", "audit"])
    ap.add_argument("--work"); ap.add_argument("--out"); ap.add_argument("--truth")
    ap.add_argument("--kind", choices=["review", "task", "planning"])
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--runs", type=int, default=2); ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=60)
    ap.add_argument("--only"); ap.add_argument("--keep", action="store_true")
    ap.add_argument("--split", choices=["all", "dev", "test"], default="all", help="score: one half of the items")
    a = ap.parse_args()
    {"prepare": prepare, "run": run, "judge": judge, "score": score, "audit": audit}[a.cmd](a)


if __name__ == "__main__":
    main()
