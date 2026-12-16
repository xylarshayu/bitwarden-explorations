# Skills: working in Bitwarden's public repositories

**Status: read from code, not run.** Unofficial, not Bitwarden's documentation, not endorsed by the company. Built from one year of public pull request history (14 December 2025 to 14 December 2026) in `bitwarden/clients`, `bitwarden/server` and `bitwarden/sdk-internal`, and from the public contributing docs, read at [clients 707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84), [sdk-internal 3bc960095e](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481), [server 98d3ed2bdc](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890) and [contributing-docs 07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3). Nothing here was learned inside the company; the notes were compiled by agents that read only public sources.

Three agent skills. A skill is a folder of instructions that a coding agent loads when a task matches its description. These three cover the decisions around the code, not the code itself.

| Skill | Use it when | What it changes |
| --- | --- | --- |
| [`landing-bitwarden-changes`](landing-bitwarden-changes/SKILL.md) | Taking one piece of work from ticket to after merge | How the work is cut, whether it gets a flag, what the description says, what to do when review or CI pushes back |
| [`reviewing-bitwarden-changes`](reviewing-bitwarden-changes/SKILL.md) | Reviewing a pull request, or your own diff before marking it ready | The order of reading: effects outside the diff first, lines last |
| [`planning-bitwarden-work`](planning-bitwarden-work/SKILL.md) | Planning work that takes more than three pull requests, two teams, two repositories or a release boundary. On request only since 16 December 2026: it does not load by itself | The sequence, the rollout windows, what is written down, and when to stop and re-plan |

[`AGENTS.md`](AGENTS.md) is a one-page digest of all three for tools that read a single instructions file. [`docs/skills.md`](../docs/skills.md) is a longer page for people: what each set does, the practices that carry the most weight, and what the evaluations showed.

## How these relate to Bitwarden's own rules

The repositories already carry instructions for agents: `.claude/CLAUDE.md`, `.claude/rules/` and skills in each repository, and the contributing docs. Those say how to write the code and what the process is. **Follow them first.** These skills sit one level above and do not repeat them. They answer what the written rules leave open (how big, how many owners, in what order, behind what flag), and they say where a year of practice differs from a written rule and which one to follow. Each skill has a table for that.

## How they were made

- **Counted.** Every pull request in the window was read through GitHub's public API: 10,784 across four repositories (the three above and the contributing docs). About a fifth were set aside by a fixed rule before any reading. The counts in the skills come from the rest: 2,772 merged pull requests by people in `clients`.
- **Read.** 581 pull requests were read one by one against a fixed codebook, two readers overlapping on 40 to measure agreement. 22 multi-pull-request efforts (286 pull requests) were read end to end. 60 reverts (44 of them in `clients`) were matched to what they undid. 1,020 review comments were read for security findings. The reverts reading and the history of flag definitions cover the whole year, held-out pull requests included. The security reading left them out.
- **Labelled.** A recommendation that rests on evidence says whether it is `[measured]`, drawn from several `[examples]`, taken from a `[written]` rule, seen `[elsewhere]`, or `[judgment]`.
- **Tested against the held-out fifth.** See below.

Each skill's `references/evidence.md` has the definitions, the limits and a table of ideas that were tested and not supported. No person is named anywhere, and nothing ranks people or teams. Pull request numbers appear only as examples of a pattern done well.

## Install

```sh
npx skills add xylarshayu/bitwarden-explorations
```

`npx skills add` runs the open `skills` CLI, which installs agent skills from a GitHub repository. To install by hand, copy the three folders into the skills folder of your agent tool (for Claude Code, `.claude/skills/` in the repository you work in, or `~/.claude/skills/`). For tools that read one file, copy `AGENTS.md`.

`landing-bitwarden-changes/scripts/shape.py` needs Python 3 and uses only the standard library. Run it from the root of a checkout of `clients`, `server` or `sdk-internal`, giving the path to where the skill is installed.

## What the evaluations showed

Each skill was tested on work held out before any reading. The same agent did the same job with Bitwarden's own rules only and with the skill added, and a blind judge scored both against what happened.

| Skill | Tested on | Baseline | With skill | Reading |
| --- | --- | --- | --- | --- |
| `landing-bitwarden-changes` | 12 tickets | 62% | 69% | Helps. Preferred blind in 18 of 24 pairs. Most of the gain (28 of 45 points) is naming the teams that had to review: 83% against 25%. |
| `reviewing-bitwarden-changes` | 26 pull requests | 47% | 45% | Level on recall, with two reviewer models. 8% fewer findings, fewer nitpicks. False alarms unchanged. |
| `planning-bitwarden-work` | 7 efforts | 58% | 56% | Does not help on this measure. |

The right skill loaded in 25 of 25 trigger cases. Each skill was revised once from half of its items; the other half was scored without its outputs being read. For the task set the halves were fixed after the first per-ticket totals had been seen. The sets are small and one model family wrote, ran and judged them, so differences of a few points mean nothing. [`evals/results.md`](evals/results.md) has every version, the tables by dimension and the limits.

The harness, the list of held-out pull requests and the full tables are in [`evals/`](evals/README.md).

## Limits

- **One year of one project's public record.** Tickets, chat, calls, QA and planning documents are invisible here. A review that looks silent may have happened elsewhere.
- **Association, not cause.** Small pull requests may be quick because easy work is small. Where a confounder is known the comparison is made inside a size band.
- **It will date.** Process changes. The share of pull requests with automated review threads moved between 9% and 57% from month to month inside the window.
- **Readers were language models,** checked against each other and spot-checked against the source by a second model. No person re-read their coding.
- **Mobile repositories were not read.**
- **The written rules win on anything they state as a requirement.** Where these skills recommend something tighter than a written rule, the table in each skill says so.

## Tests

```sh
(cd landing-bitwarden-changes && python3 -m unittest discover -s tests)
node evals/run.mjs --dry-run        # trigger cases: does the right skill load
python3 evals/outcome.py --help     # outcome evals: with and without the skill
```
