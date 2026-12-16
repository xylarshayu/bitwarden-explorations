# Working in Bitwarden's public repositories: the short version

A digest of the three skills in this folder, for agents and tools that read one file. Unofficial, built from a year of public pull request history (14 December 2025 to 14 December 2026) in `bitwarden/clients`, `bitwarden/server` and `bitwarden/sdk-internal`. Nothing here comes from inside the company. **Status: read from code, not run**, at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. Numbers are for `clients` unless a line names the 22 multi-pull-request efforts, and times are medians; each skill labels the strength of its claims and its `references/evidence.md` says how the numbers were counted. The line on proof comes from a second reading on 16 December 2026 at clients `eba2650246`. The repositories' own agent files (`.claude/CLAUDE.md`, `.claude/rules/`, their skills) say how to write the code. Follow those first. This file covers what they leave open.

## Doing a change

1. **One owning team per pull request once it is over about 200 lines.** Check with CODEOWNERS before writing. At 501 to 1,000 lines: 113 hours to merge with one team, 321 with three or more.
2. **Start from one pull request per repository** (92% of tickets are one) **and split for a named reason:** two teams, two repositories, preparation with no behaviour change, or over about 500 lines of code that is not mechanical. Within that, keep the scope tight: 65% of merged pull requests are 200 lines or fewer. One-round approval falls from 60% at 51 to 200 lines to 29% at 501 to 1,000.
3. **Preparation first, alone, with no behaviour change.** In 22 multi-pull-request efforts, scaffold and interface pull requests merged in 22 hours with no change requests; slices of behaviour took 99 hours.
4. **Producer before consumer.** Server or SDK first, then the client: 13 of 13 efforts that crossed repositories.
5. **One flag per feature, added first, default off, with the flag's key added to the server first.** Flag off must be exactly the old behaviour; run it, do not read it. A flag buys a way to turn a mistake off, not review speed: flagged pull requests are not faster within a size band.
6. **No flag for a fix, a refactor without behaviour change, tests, tooling, or code nothing calls yet.** Say why in one line. Inside a feature that already has a flag, read that one; do not add another.
7. **Write new code the way the code is moving; migrate old code in its own pull request.** Inside a feature, convert only the few lines you are already changing.
8. **Run every client the change touches, flag off and on, and say what you ran.** Only 8% of descriptions do, too few to measure an effect, so this is judgment: of the 60 reverts in the three repositories, 9 broke a build or a CI job and 10 changed behaviour nobody meant to change.
9. **Make the proof checkable.** A one-sentence claim; the cases you ran, with what was observed on the target branch and on yours; for a fix, which new tests fail with the change reverted; steps a stranger can follow; what was not checked. A testing section went from 3% of descriptions in January 2026 to 23% in December to the 15th. No speed benefit is established. INFERENCE: a short test note lets a reviewer reproduce the result.
10. **Describe why, what is left out, which files belong to which reviewing team, the flag and its off behaviour, and merge order.** Descriptions rated good by blind readers were approved in one round 45% of the time, weak ones 19%.
11. **Open as a draft, answer every automated finding (fix or decline with a reason), then mark ready** during the reviewers' working day, early in the week.
12. **Batch fixes into one push.** Each push after an approval dismisses it: 29% of pull requests lost an approval that way.
13. **Reply to every thread:** fixed, a reason for not changing, or a named follow-up.
14. **Red checks on the first push are normal (76%).** Add the one change-type label the label check wants first, fix your own tests second, and check whether `main` is red before touching dependency advisories.
15. **Watch for a day after merging.** Half of the reverts in `clients` came within 26 hours. Revert first, fix after.

## Reviewing a change

1. **Shape first.** Over 500 lines with mixed concerns, or over 200 lines across three teams: ask for a split or a per-team guide in one comment, before any line comment. Say which part you reviewed.
2. **Look for behaviour the description does not mention.** The most common stated reason for a revert. A deletion is a behaviour change.
3. **Check the flag-off path** and what an older client, an older server and existing data do with the change.
4. **Never wave through an unanswered question in eight classes:** authorization (is the check on the server, on every path), keys (where they live and when they are cleared), trust (whose input is believed), cryptography outside the SDK, secrets in logs and errors, supply chain (dependencies, workflows, pins), session gates (lock, reprompt, account switch), and compatibility that drops a protection for older clients or stored data. Half of the year's security findings were outside the obviously sensitive paths.
5. **Then the code on screen.** For each new construct, open the nearest file that does the same job and compare. Walk the states the diff does not show: in flight, failed, empty, reopened, sent by an older client. Read the automated findings before writing your own comments, and endorse the real ones and dismiss the wrong ones in a reply. Their severity labels are unreliable, and 47% of their security findings got no visible response.
6. **Phrase as this project does:** a label for weight (question, suggestion, nitpick, must-fix), "we" and questions over commands, a concrete alternative, and say what is not blocking.
7. **Approve with comments when nothing blocking remains,** and do not invent a remark: 55% of reviewed pull requests got an approval as their first review from a person, with no comment thread. Request changes when something must change, and say exactly what would get your approval.
8. **Approve your own files and say so** when another team owns the rest.

## Planning long work

Only when someone asks for a plan of work that spans many pull requests. On finished efforts that this section was not built from, plans written with these rules scored a little below plans written without them (`evals/results.md`), so they are a checklist to consult on request, not a default.

1. **Take the baseline first,** with the command that produced it, and pick a count that can only go down.
2. **Open with a pull request that does nothing:** a scaffold, an interface, a flag or a benchmark. Never with everything.
3. **Cut by owning team and by layer, not by symbol.** Open a batch side by side off `main`, not as a stack.
4. **Add the check that stops the old pattern growing before converting the existing uses.** A warning with an automatic fix is enough when the conversion is one batch merged within days; a gate that fails CI on new uses when it will take weeks.
5. **Prove the assumption that could end the plan in the first week,** on something small, merged, in the producer's own repository before any consumer depends on it.
6. **Every step shippable and reversible.** Old and new side by side, flip after proof, delete last. Deleting the old path is a planned step with an owner.
7. **Plan for clients and servers two major versions either side,** four versions for a new data format, and two releases for a destructive database change (add in one, remove in the next). Self-hosted servers see a feature only when its flag is removed.
8. **Write the plan on one page before the second pull request,** and report progress as the remaining count.
9. **Plan again at a signal:** a pull request ready over two weeks, a stack deeper than three, a slice touching three teams, catch-up work, a number that stopped moving. Nine of the 15 efforts that grew from one ticket changed plan.
