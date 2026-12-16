---
name: landing-bitwarden-changes
description: Decision rules for taking one piece of work in Bitwarden's public repositories (clients, server, sdk-internal) from ticket to after merge, drawn from a year of public pull request history. Covers how to cut the work (by owning team, by size, preparation first, producer before consumer), when a feature flag is needed and what it must guarantee, what to put in the description, how to handle the automated and human review, CI failures on the first push, the merge, and the day after. Use when starting a ticket, deciding whether to split a pull request, deciding on a flag, writing or updating a pull request description, responding to review, or cleaning up after a merge or a revert in one of these repositories. Sits above the repositories' own agent rules and skills, which say how to write the code. Not for reviewing someone else's change (use reviewing-bitwarden-changes), not for multi-month work (use planning-bitwarden-work), and not for other codebases.
license: CC BY 4.0 for text, MIT for scripts (LICENSE and LICENSE-CODE in https://github.com/xylarshayu/bitwarden-explorations)
metadata:
  source: https://github.com/xylarshayu/bitwarden-explorations
---

# Landing a change in Bitwarden's repositories

Unofficial. **Status: read from code, not run.** Built from public pull requests, reviews and commits, 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. Nothing here comes from inside the company. `references/evidence.md` says how each number was counted and what it cannot show. `references/proof.md`, added on 16 December 2026, comes from a second reading at clients `eba2650246` and contributing-docs `db2ae7de94`, and says so at its top.

**What this is for.** The repositories already tell an agent how to write the code: `.claude/CLAUDE.md`, `.claude/rules/` and skills such as `writing-client-code`, `writing-server-code` and `create-pull-request`. Follow those. This skill covers the decisions they leave open: how big, how many owners, in what order, behind what flag, with what description, and what to do when review or CI pushes back.

**How to read the labels.** `[measured]` is a count over the year, or over the 581 pull requests read one by one where the line says sample. `[examples]` is several consistent cases read by hand; a number beside it counts those cases. `[written]` is Bitwarden's own rule. `[judgment]` is a recommendation without a count behind it. Numbers are for `clients` unless another repository is named, and are medians of wall-clock hours from ready-for-review to merge.

## The decisions, in order

### 1. Before writing code: who owns what you will touch

List the files you expect to change. `scripts/shape.py` is in this skill's folder; run it from the root of the repository you are changing, with the path to where the skill is installed:

```
python3 <this-skill>/scripts/shape.py --paths planned-files.txt --codeowners .github/CODEOWNERS
```

Once a diff exists, `--base origin/main` in place of `--paths` gives the same report from the real change.

- **One owning team per pull request once it is over about 200 lines.** `[measured]` Every added team adds review rounds at every size (1.6, 1.8 and 2.0 rounds for one, two and three or more teams at 51 to 200 lines). Hours follow later. A second team does not cost hours up to 500 lines (96 hours against 121 at 201 to 500). A third does from 200 lines up (161 hours). Above 500 lines each one does: 113 hours with one team, 132 with two, 321 with three or more.
- **Shared code is where this bites.** `[measured]` Changes owned only by `@bitwarden/team-platform-dev`, which owns most of the shared layer, merged in 26 hours with 74% approved in one round. The same team's code changed together with another team's took 161 hours and 33%, and the gap holds in each size band from 51 to 1,000 lines (40 hours against 89, 40 against 148, 156 against 316).
- **So when a change is over about 200 lines and touches two teams, cut it by owner.** `[judgment]` The default is then two pull requests, each reviewable by one team alone. Keep them together only when neither half compiles or passes tests without the other, and then say so in the description. A small change may cross two teams as one pull request.
- **Design first, ownership second.** `[judgment]` Count owners to plan the review, not to choose the design. If the right home for the code is a shared library or another team's module, put it there and plan for that team's review. Code kept in the wrong place to stay with one team gets moved in review.
- **Read what was last asked for in those files.** `[judgment]` Before the first line of code, list the last few merged pull requests that touched the files you plan to change, and read their review comments. The number at the end of each subject line is the pull request:

  ```
  git log --format='%h %ad %s' --date=short -8 origin/main -- <path>
  gh api repos/bitwarden/clients/pulls/<number>/comments --jq '.[] | "\(.path): \(.body)"'
  ```

  You are looking for what reviewers asked the last author to change in this area, and which automated findings they accepted or dismissed. Not measured: no count here says this lowers review rounds. It costs minutes and it is specific to the files, which general rules are not.

### 2. How big, and what goes first

- **Start from one pull request per repository.** `[measured]` 92% of tickets land as one pull request, and tickets delivered as two did not get less total review time than same-size tickets delivered as one. Split only for a reason you can name: two owning teams, a second repository, preparation that changes no behaviour, or more than about 500 lines of code that is not mechanical. A change of a few hundred lines that one team owns and that does one thing is one pull request. Do not cut a thing from its only caller, or a screen from the logic it shows: neither half can be judged alone.
- **Size still costs, so keep the scope tight.** `[measured]` The median merged pull request is 90 lines and 65% are 200 or fewer. Approved in one round: 89% up to 10 lines, 60% at 51 to 200, 43% at 201 to 500, 29% at 501 to 1,000. Reverts are 2.4 times as frequent above 500 lines (9 in 495 pull requests against 17 in 2,277, a small count). Read these as a reason to leave things out of a change, not as a reason to cut one idea in two.
- **Large is fine when it is mechanical and says so.** `[examples]` Moves, generated code and ports from an already reviewed branch were approved in under an hour at 2,000 to 5,000 lines when the description said which files were byte-identical and which were new (clients#24632, clients#24667).
- **Preparation first, alone, with no behaviour change.** `[measured]` In 22 multi-pull-request efforts, the 17 pull requests that only added a scaffold or an interface merged in 22 hours and none drew a change request. The 133 vertical slices (one piece of behaviour through every layer) took 99 hours and 23% drew one. Thirteen efforts opened with preparation. Four opened with everything at once; none of those merged as planned within two weeks.
- **Producer before consumer.** `[measured]` When work spans repositories, the server or SDK part merged first in 13 of 13 efforts, a median 2.7 days ahead. Never merge a client change that calls something not yet on `main` upstream unless a flag keeps it dark.
- **One concern per pull request.** `[measured]` In the sample, large pull requests that took several rounds mixed concerns 24% of the time, clean ones 10%. A formatting change or rename in a file you were passing through can add an owning team by itself. Move it to its own pull request.
- **Prefer a series off `main` to a stack.** `[judgment]` The numbers are mixed. Only 35 pull requests in the year were stacked on another and later retargeted to `main`. They merged in 43 hours against 77 for the rest but took more rounds (44% approved in one round against 60%), and inside the 22 multi-pull-request efforts stacked pull requests were the slow ones (168 hours against 64). The one migration plan that was abandoned was a 14-deep stack cut per symbol across up to ten teams. A series lets each piece merge when its own reviewer is ready.

`references/slicing.md` has the order of cuts, the exceptions and worked examples.

### 3. Flag or no flag

A flag here does not buy review speed: flagged pull requests are not faster within a size band. `[measured]` What it buys is a way to turn a mistake off without a revert. `[judgment]` The revert counts lean the same way and are too few to prove it: 36 of 38 reverted changes were unflagged, where about 33 would be expected from the share of work that carries no flag.

Most changes carry no flag: about one merged pull request in seven names one. `[measured]` A new flag costs a server pull request, a removal ticket and about a quarter of a year of keeping two code paths alive (median 121 days), so add one when a row below calls for it and not as a habit.

| Situation | Default |
| --- | --- |
| A feature that will take more than one pull request | One flag for the feature, added in the first pull request. Not one per pull request. |
| A change to what users see or to stored or transmitted data | Flag it. State in the description what happens with the flag off. |
| A client change that needs new server behaviour | Flag it. Self-hosted servers report every flag as off, which is what keeps older servers working. |
| Work inside a feature that already has a flag | Read that flag. No new flag and no new server key. Search the flag enum and the code around your change before adding anything. |
| Code nothing calls yet, or a call that does nothing until a later change turns it on | No flag. Say what keeps it dark. |
| A fix that restores intended behaviour, a refactor with no behaviour change, tests, docs, tooling | No flag. Write one line saying why none is needed. |

- **Flag off must be exactly the old behaviour.** `[examples]` "Unintended behaviour change" is the most common stated reason for a revert (10 of the 60 in the three repositories, all 10 in `clients`), and reviewers and the review bot both test the off path. Verify it by running with the flag off, not by reading.
- **The server gets the flag key first.** `[measured]` Server first in 79 of 128 flags, same day in 33.
- **Default is off and stays off in code.** `[measured]` 126 of 128 flags were added off and none changed its default later. Turning on happens remotely.
- **Open the removal ticket when you add the flag.** `[measured]` Median flag lifetime is 121 days; removal comes a median 98 days after the last feature change. The written rule says flags are short-lived; plan for a quarter.

`references/flags.md` has the lifecycle, the version windows and the removal pattern.

### 4. Write new code the way the code is moving, and do not migrate inside a feature

- **New code follows the direction of travel.** `[measured]` 49 of the last 50 new components use OnPush change detection; signal inputs went from 30% to 76% of inputs; no new component added `@ts-strict-ignore`; logic on vault data, keys and crypto goes into the SDK. `references/direction.md` lists what to use and what not to build on.
- **Migrating old code is its own pull request.** `[examples]` Three change-detection refactors over 1,500 lines were reverted in the year. `[measured]` In the sample, pull requests that moved code toward the new patterns were approved in one round 26% of the time against 48% for the rest; they are larger and touch shared code.
- **Where an accepted decision record and the code disagree, follow the code and say so.** `[measured]` Five accepted records are not visible on `main`. The table is in `references/direction.md`.

### 5. Tests, and the check that tests do not replace

- **Bring tests with any feature or fix over 50 lines.** `[measured]` 77% of such changes at 51 to 200 lines carry tests, 87% to 98% above that.
- **Tests in the diff did not separate reverted work from the rest.** `[measured]` 46% of reverted pull requests had tests, 52% of the others. A testing note in the description did not either: 8% of all descriptions have one, and 3 of 41 reverted ones did.
- **So verify by running, and write down what you ran.** `[judgment]` The history cannot show that this helps, because too few descriptions say what was run. The reason is what reverts were about: of the 60 in the three repositories, nine broke a build or a CI job and ten changed behaviour nobody meant to change. Run each client the change touches (web, browser extension, desktop, CLI), with the flag off and on, against existing data.
- **For a fix, see the reproducing test fail before you trust it.** `[written]` `[examples]` In a separate checkout, put the source files back to the base, keep the new tests and run them: the same assertion must fail there for the expected reason and pass at the head. A failure to compile or to set up is inconclusive. Tests that guard nearby behaviour should pass on both sides: list them apart. The repository's own skill for end-to-end tests requires the failing run for a bug fix, and about 1% of the year's descriptions report one. `references/proof.md`.

### 6. Open as a draft, clear the automated review, then mark ready

- **Open as a draft.** `[measured]` 56% of merged pull requests start as drafts, 70% or more in recent months, and drafts are slightly faster within each size band once marked ready.
- **Answer every finding from the review bot before marking ready.** `[examples]` Fix it, or decline in one line with the reason. Reasoned declines are accepted. Silence is the problem: 47% of the bot's security findings got no visible response, and an unanswered one preceded a revert the next day.
- **Mark ready when reviewers are at work.** `[measured]` First human review arrives in a median 2 to 4 hours for pull requests marked ready between 12:00 and 18:00 UTC, and 16 hours after 21:00. Ready on Monday to Wednesday merges in about 50 hours, Thursday or Friday in 96.

### 7. The description is part of the change

Descriptions rated good by readers who could not see the outcome were approved in one round 45% of the time; weak ones 19% (173 pull requests, blind rating). `[measured]` Length did not matter; content did. Beyond the repository template, include:

1. **Why**, not only what (one round 45% with, 23% without).
2. **How it was tested**, and what was not. `[judgment]` Through 15 December 2026, 458 of 5,286 descriptions (8.7%) matched the rule for a testing section (a heading or a line label), rising from 2.7% of those opened in January to 23.4% in December to the 15th. Among the 173 rated blind, the 43 that said how they tested were approved in one round more often (47% against 37%) but were not faster and drew as many change requests, and a second count over the whole year found no effect on change requests or hours either, so no speed benefit is established. Write it because a short test note lets a reviewer reproduce the result, and because filling it in is how you find what you did not run. Give it a shape a reader can check without reading the code: the claim in one sentence; the cases you ran, with what was observed on the target branch and on yours (each flag state as its own row); for a fix, which tests fail without it; what it ran on; steps a stranger can follow; what was not checked. `references/proof.md` has the block and the rules that make it checkable.
3. **What is left out** and where it will land (change requests 11% with, 18% without).
4. **A guide for each reviewing team:** which files are theirs, what to skip, what is moved unchanged (change requests 7% with, 17% without).
5. **The flag name and the flag-off behaviour.**
6. **Merge order** when another pull request must land first.

Update the description when the diff changes. `references/description.md` has a skeleton and examples.

### 8. During review

- **Expect the first review within a day; ask after two working days.** `[measured]` Median 9.8 hours; 68% within 24 hours; 5.5% wait over a week.
- **Every push after an approval costs a re-approval.** `[measured]` 29% of pull requests had an approval dismissed, rising to 59% among those that touch three or more teams. Within a size band a pull request with a dismissal took about three times as long, though part of that runs the other way: long reviews collect dismissals. Batch fixes into one push. Merge `main` once, before asking for the last approval and not after it, and say why.
- **Reply to every thread with one of three things:** fixed (66% of asks in the sample), an explanation for not changing (11%), or a named follow-up ticket (6%). `[measured]` Disagreeing with a reason is normal.
- **Ask each team for a scoped approval.** `[examples]` Reviewers approve their own files ("platform changes look good") and wait for the other owner.
- **Do not force-push after review has started.** `[written]` 16% of pull requests do it anyway, and reviewers lose their place.

### 9. Red checks on the first push

76% of first pushes have a failed check, and it did not hurt review outcomes. `[measured]` Triage in this order:

1. **`Enforce Label`** (41% of first pushes). Add exactly one `t:` change-type label. `hold` and `needs-qa` fail this check on purpose.
2. **Tests, type checking, lint, affected-project tasks.** Yours. Fix before marking ready.
3. **Dependency advisories** (18%). Usually not from your change. Check whether `main` is red too before touching anything.

`references/review-and-ci.md` has the full table per repository.

### 10. Merge, and the next day

- **The author merges, soon after the last approval.** `[measured]` 93% are merged by the author, 45% within an hour of the last approval.
- **Check the release calendar before merging.** `[examples]` Six of the 60 reverts across the three repositories gave timing as the reason: the change merged before a release branch was cut and should have waited.
- **Watch for a day.** `[measured]` Half of the reverts in `clients` came within 26 hours of the merge. If the change breaks something, revert first and fix after: 25 of the 60 reverted changes in the three repositories landed again, 10 of them unchanged and 8 with a flag, tests or wider handling added.
- **A fix for the release branch is a small new pull request.** `[measured]` Fixes after a release cut have a median of 38 lines, and a large change on `main` usually cannot be picked across.
- **Close what you abandon with a comment that links what replaced it.**

`references/after-merge.md` covers reverts, release branches and flag removal.

## Where practice and the written rules differ

| Written | What the history shows | Follow |
| --- | --- | --- |
| Keep pull requests to a few hundred lines | The costs start near 200 lines and jump again near 500, and 92% of tickets are one pull request | Keep the scope tight; do not cut one idea in two to get under a number |
| Flag new work | True per feature; most single pull requests carry no flag | Per feature |
| Flags are short-lived | Median 121 days | Plan removal at the start |
| The author answers each comment and the reviewer resolves the thread | 57% of pull requests with threads merge with one unresolved | Answer every thread; the resolved state is not the gate |
| The work is complete when every review-bot finding is resolved | Many get no reply | The written rule |
| Avoid force-pushing after review | 16% do | The written rule |

## Judgment the numbers do not replace

- **The figures are priors, not rules.** A 600-line change that is one idea and one owner is better than three pull requests that cannot be understood apart. Say why in the description.
- **Optimise for the reviewer's next ten minutes.** Every rule above reduces what one person must hold in mind to say yes.
- **Leave the code closer to where it is going**, but never as a surprise inside something else.
- **When unsure whether something is yours to change, ask the owning team before writing it.** Code owner approval is required anyway, and the answer is cheaper before the diff exists.

For the general method of weighing evidence and stating facts apart from inference, see the `engineering-judgement` skill (https://github.com/xylarshayu/engineering-judgement). This skill applies that method to one project's history.
