---
name: planning-bitwarden-work
description: Decision rules for planning work in Bitwarden's public repositories (clients, server, sdk-internal) that will take many pull requests, several owning teams, more than one repository or more than one release, such as a migration, a tooling or build change, a feature behind a flag, or a deprecation. Drawn from 22 multi-pull-request efforts in a year of public history, the project's own written rules on version compatibility and database changes, and comparable public migrations elsewhere. Covers the baseline numbers to take before choosing, the first pull request, the order of the rest, what to prove early, how each step stays shippable and reversible, rollout across clients and self-hosted servers that update at different speeds, decision records, what to write for whom, how to report progress, and when to stop and plan again. Use only when the person asks for this skill by name or asks for a written plan of such work. It does not load on its own. Not for a single pull request (use landing-bitwarden-changes), not for reviewing (use reviewing-bitwarden-changes), and not for other codebases.
disable-model-invocation: true
license: CC BY 4.0 for text, MIT for scripts (LICENSE and LICENSE-CODE in https://github.com/xylarshayu/bitwarden-explorations)
metadata:
  source: https://github.com/xylarshayu/bitwarden-explorations
---

# Planning long work in Bitwarden's repositories

**On request only.** This skill is set not to load by itself. On finished efforts it was not built from, plans written with it scored a little below plans written without it, in every measurement made (`../evals/results.md`). The four measurements reuse the same four efforts, so that is a direction and not a proof. Until it is revised and measured on fresh work, treat it as a checklist to consult when asked: who has to move, the first risky thing to prove, and the way back.

Unofficial. **Status: read from code, not run.** Built from public pull requests, reviews, commits and the public contributing docs, 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. Nothing here comes from inside the company. `references/evidence.md` says how each number was counted and what it cannot show.

**What this is for.** `landing-bitwarden-changes` covers one pull request. This skill covers the plan that the pull requests belong to: what to measure first, what to open first, in what order the rest goes, how the work reaches clients that update at different speeds, what to write down, and when the plan itself should change. Read the landing skill first; this one builds on its numbers for size and owning teams.

**How to read the labels.** `[measured]` is a count over 22 multi-pull-request efforts (286 pull requests, 271 merged) or over the whole year. `[examples]` is several consistent cases read by hand. `[elsewhere]` is several consistent public migrations in other projects. `[written]` is a rule in the public contributing docs. `[judgment]` is a recommendation without a count behind it. Hours are medians from ready-for-review to merge.

**When this applies.** Use it when the work needs more than three pull requests, or two owning teams, or two repositories, or a release boundary (a flag to remove, an old client to keep working, a database column to drop). Below that, a plan is overhead.

## The decisions, in order

### 1. Take the numbers before choosing

A plan that claims an improvement needs the number it will improve, taken before any change, with the command that produced it.

- **Measure the thing, and count the work.** Two numbers: the one the work is meant to move (build seconds, bundle bytes, error count, files still on the old pattern) and the size of the job (files, call sites, owning teams). The `shape.py` script in the `landing-bitwarden-changes` skill gives the owning teams for a list of files: from the root of the repository, `python3 <skills-folder>/landing-bitwarden-changes/scripts/shape.py --paths files.txt`.
- **Put the baseline in the first pull request.** `[examples]` One effort in 22 did this: a benchmark first, then every later pull request carried a before and after table against it (sdk-internal#1568, then sdk-internal#1570, sdk-internal#1596, sdk-internal#1606). Half of that effort's pull requests were experiments closed on the numbers, by design, which is what a baseline is for. A second case records the measurement in part one and switches the behaviour in part two (clients#24049, clients#24050).
- **Why it is the rule despite being rare.** `[elsewhere]` In comparable public migrations the first estimate was often wrong: one early spike claimed a 40% gain that did not hold when measured cold and warm with a stated method, one team found the new tool slower and went ahead for other reasons it could name, and several found that failure rate and memory made a stronger case than speed. `[judgment]` A number with a method can be checked; an adjective cannot.
- **Pick a number that can only go down.** `[elsewhere]` Files still to migrate works. Total error count does not: it rises when unrelated code is added. That number becomes the progress report (decision 9) and the check that stops backsliding (decision 5).
- **State the gain honestly against the cost.** `[judgment]` A plan that saves seconds per job against a diff in the thousands of lines needs a second reason, such as security, supported tooling or memory, or it should not be done.

### 2. Find everyone who will have to move

- **Owning teams.** Each team is a review queue. `[measured]` Inside the 22 efforts, among pull requests of 100 to 1,000 lines, the 12 that touched three or more teams took a median 129 hours and 25% were approved in one round. The 73 that touched one team took 45 hours and 62% were. Fifteen of the 22 efforts touched more than two teams, so this is the normal case to plan for, not the exception.
- **Clients and versions.** List which of web, browser extension, desktop, CLI and the mobile apps (separate repositories that consume the server and the SDK) will meet the change, and which older versions of each must keep working. `references/rollout.md` has the windows.
- **Hidden consumers.** `[elsewhere]` In build, tooling and dependency work the things that broke first were not the code under change: publishing and release scripts, store packaging and signing, translation sync, cache keys, snapshots, the second (commercial) build. Grep the workflows and scripts for the thing being replaced before estimating.
- **A named owner and a ticket.** `[elsewhere]` Migrations without an owner, or framed as an experiment, ran for months without a decision. If the plan has no one who will answer for it, that is the first thing to fix.

### 3. The first pull request does nothing, visibly

- **Open with a scaffold, an interface, a flag or a benchmark.** `[measured]` Thirteen of the 22 efforts did. Across the efforts, the 17 scaffold or interface pull requests merged in 22 hours and none drew a change request, although they were larger (median 660 lines) than the 133 vertical slices, each one piece of behaviour through every layer (424 lines, 99 hours, 23%).
- **Never open with everything.** `[measured]` Four efforts opened with one large or combined pull request. None merged as planned within 14 days: two were closed and cut again, one was split during review, one waited about seven weeks for a first review.
- **Say that it does nothing.** `[examples]` The descriptions that worked state it outright: nothing uses the new code yet; behaviour does not change; other teams can ignore this pull request.
- **Use the scaffold to settle the shape.** `[judgment]` The first pull request is where the owning team agrees to the interface. Put the questions you want answered in its description. An objection here costs a day; the same objection at pull request six costs the series.

### 4. Cut by owner and by layer, then order producer first

- **Cut mechanical work by owning team, not by symbol.** `[measured]` Across four mechanical migrations, 32 of 38 per-team pull requests were approved in one round. The one plan that was abandoned was a 14-deep stack cut per symbol, each touching up to ten teams. When plans were cut again, the new axis was the owning team or the layer in three of three cases.
- **Shared wiring goes first, alone.** `[examples]` One migration landed the shared wiring in 8 hours, opened the per-team pull requests within minutes of each other, and removed the temporary shims in two last small pull requests (clients#22368 for the wiring, clients#22578 and clients#22579 for the shims).
- **Open a batch all at once, off `main`, not as a stack.** `[measured]` Within one batch, merge time varied more than twenty times between teams (8 to 192 hours in one, 4 to 409 in another). Side by side, fast teams finish early. Stacked, everyone waits for the slowest: stacked pull requests in these efforts took 168 hours against 64. Having many open at once did not make each one faster or slower (70 against 59 hours).
- **Order across repositories: producer, flag key, consumer.** `[measured]` The server or SDK part merged before the first client behaviour change in 13 of 13 efforts that crossed repositories, a median 2.7 days ahead, and the server had the flag key first or the same day in 9 of 10. Every consumer pull request read named its producer by number.
- **Expect the slow steps to be turning on and taking out.** `[measured]` Wiring up or enabling: 92 hours. Removing the old path or the flag: 149 hours, 27% with a change request. Preparation refactors mixed into the effort: 162 hours, 40% (5 cases). Budget review time there, not on the scaffold.

`references/sequencing.md` has the order in full, a table of step types with their figures, and worked examples.

### 5. Stop the old pattern from growing before draining it

Draining means converting the existing uses, batch by batch, until none are left.

- **Add the check first.** `[written]` An accepted decision record (ADR-0037) puts it plainly: an annotation names old code, it does not drain it. What drains it is a ratchet: record every existing use, reject new ones, let the count only shrink, and give any exception an owner and an expiry.
- **What happens without one.** `[examples]` One per-team migration needed three catch-up pull requests because old-style code kept arriving while it ran. The same record notes that a migration decided four years earlier is still not finished.
- **Match the check to how long the drain will take.** `[judgment]` If the whole drain can be opened as one batch and merged within days, the light form is enough: the rule lands first as a warning with an automatic fix, the batch is generated from it, and a last small pull request turns the warning into an error and fixes whatever arrived meanwhile. Do not build a recorded-exceptions gate for a drain that will be over before the gate is reviewed.
- **When the drain will take weeks, the second or third pull request is the gate.** A lint rule, an analyzer, a restricted import or an allowlist file that fails CI on a new use. `[elsewhere]` Start with an allowlist of converted files; flip it to a list of exceptions once most of the code is across.

### 6. Prove the risky part in the first week

- **Name the assumption that would kill the plan and test it first.** `[judgment]` Not the easy 80%. For a build change: packaging, signing and the store bundles. For a data change: an old client reading new data. For an SDK move: the slowest consumer and the mobile apps.
- **Prove it on the smallest real target, merged.** `[elsewhere]` Leaf packages first, the largest last. A spike on a branch proves less than one small package running in CI on `main`.
- **Prove it where it lives, before anything depends on it.** `[judgment]` When the doubt is about a producer (a protocol or function in the SDK, a server endpoint), the proof is a test in the producer's repository, run in the runtime the consumer will use, merged before any consumer code. A client change used as the proof ties the two together and puts the answer behind the slowest review in the plan.
- **Prove the way back.** Before the first behaviour change, turn the flag off or revert the step once, on purpose, and confirm the old path still works.
- **Do not change two foundations in one step.** `[elsewhere]` Package manager and bundler, or framework version and test runner, moved separately in every case that went well.

### 7. Every merged step is shippable and reversible

`main` is cut for release about monthly, and a cut can fall between any two of your pull requests.

- **Old and new side by side, default flips after proof, deletion last.** `[elsewhere]` The most consistent pattern in comparable migrations. `[examples]` Here, no flag-gated pull request in the seven flag efforts was reverted or needed a hotfix; the two reverts in 271 merged pull requests were both ungated, and both landed again within four days. Two reverts are too few to credit the gate.
- **For each step, write the one-line answer to "how is this undone".** Flag off, revert of one commit, or "cannot be undone" (a data migration, a published package, a store submission). Steps of the last kind get their own pull request, their own review and a date.
- **Deleting the old path is a step, with an owner and a date.** `[measured]` Five of 13 flags in these efforts were removed within the year, a median of about 40 days after the last behaviour change, and across all flags the median life is 121 days. A plan that ends at "turned on" is not finished: on self-hosted servers the feature does not exist until the flag is gone.
- **Take the old path out the way it went in.** `[examples]` By owning team for large surfaces (nine per-area removals for one flag, for example clients#25319, clients#25320, clients#25321), in one pull request with a paired server change for small ones (clients#24364, clients#22342).

### 8. Roll out for clients that update at different speeds

The server deploys first and often. Web follows it. Extensions, desktop and mobile arrive through stores days or weeks later. Self-hosted servers lag by releases while their users' clients update on their own. So at any moment new clients talk to old servers and old clients to new ones.

- **The window is two major versions either way.** `[written]` A client must work with a server up to two major versions older, and a server with clients two back. Support code may be removed three major versions after it stopped being needed.
- **A new stored or transmitted format doubles the window.** `[written]` Ship the reading code first, turn writing on two versions later, remove the old reading path two after that. Plan four versions, not one.
- **A destructive database change spans two releases.** `[written]` Add in a way the previous release tolerates in one release, move the data in the background, remove only in the next. The schema must always support the previous server release so that a deploy can be rolled back.
- **Flags are off on every self-hosted server.** `[written]` Turning a flag on reaches the cloud only. Removal is the release to self-hosted users, which is one more reason removal belongs in the plan.
- **The SDK reaches clients as a version bump.** `[measured]` SDK first in 79% of the 77 single tickets that crossed, a median 1.2 days ahead (the 13 of 13 above counts whole efforts). Keep SDK changes additive so that the bump does not break other teams, and remember the mobile apps consume the same SDK.

`references/rollout.md` lays the windows out as a calendar and lists what to check per kind of change.

### 9. Write it down, for the people who need it

| Reader | What they need | Where |
| --- | --- | --- |
| Teams whose code will change | What changes for them, what they must review, what they can ignore, by when | A decision record when it sets a pattern; otherwise the tracking ticket, linked from every pull request |
| Each reviewer | Where this pull request sits ("part 2 of 5"), what came before, what comes next, what is deliberately absent | The pull request description |
| People deciding whether to continue | The count remaining, the baseline, the last measured gain, the next irreversible step | A short progress note at a steady interval |
| Whoever picks it up after you | Why the cut is what it is, and what was tried and dropped | The plan itself, kept current |

- **A decision record needs an adoption path or it stays a document.** `[measured]` Five accepted records are not yet visible on `main`. `[written]` The record template has a Plan section for follow-up work, migrations and owners; fill it with the first three pull requests, the count and the gate.
- **Report progress as the count, not as activity.** `[elsewhere]` "214 of 600 files remain, down from 260" can be checked. "Good progress on the migration" cannot.
- **Publish the plan before the second pull request.** `[examples]` Reviewers of step two ask what step five is. In the three per-team batches whose descriptions said what the series was doing and what would follow (one shared sentence, a before and after table, a line on merge order), 28 of 29 pull requests were approved in one round.

`references/writing-and-tracking.md` has a plan skeleton and the wording that worked.

### 10. When to stop and plan again

Re-planning is normal: 9 of 15 ticket-based efforts changed plan visibly, most often by cutting along a different axis. `[measured]` Change the plan when any of these appears:

| Signal | What it usually means | Do |
| --- | --- | --- |
| A pull request ready for more than two weeks (19 of 286) | Too big, or the wrong owners together | Close it with a link and cut it again by owner or layer |
| A stack deeper than three | Each child waits for its parent | Rebase the independent parts onto `main` as a series |
| A slice touches three or more teams | The cut is by symbol or feature, not by owner | Move shared changes into their own first pull request |
| Catch-up pull requests for code added since you started | No gate | Add the ratchet before continuing |
| The measured number stops improving, or the cost number rises | The premise is wrong | Publish the figure and reduce the scope or stop |
| A flag older than planned, or a draft untouched for weeks and far behind `main` | No owner for the ending | Name the owner and date, or close it and say so |
| Upstream changes the tool under you | The plan is stale | Re-take the baseline before the next step |

- **Stopping well is a result.** `[judgment]` Close what is open with a comment that says what was learned and what replaces it, leave `main` in a state with one pattern in use behind the gate, and write the reason into the record. An honest "measured, not worth it" is worth more than a migration left at 60%.

`references/replan.md` has the signals with their sources and how past efforts were cut again.

## How long these take

`[measured]` Ticket-based efforts (15): median 7 merged pull requests, about 2,400 changed lines, 37 days from the first pull request opening to the last merging, range 2 to 195 days. Flag-based efforts (7): median 12 pull requests, about 17,000 lines, 130 days, range 30 to 343. `[elsewhere]` Bundler moves in comparable public projects took 4 to 12 months, and 17 to 23 where a second build had to be kept. Give estimates as a range, and name the step most likely to move it.

## Where practice and the written rules differ

| Written | What the history shows | Follow |
| --- | --- | --- |
| Flags are short-lived and removed after release | Five of 13 removed within the year in these efforts | Put the removal in the plan with an owner |
| An accepted decision record describes how the code is written | Five accepted records are not yet visible on `main` | Give a record an adoption path, a count and a gate |
| Deprecation by annotation | Annotated code keeps gaining callers without a gate | The newer written rule: a ratchet |
| Stacked pull requests are a supported way to split | Rare, and slower in these efforts | A series off `main` unless the pieces cannot build apart |

## Judgment the numbers do not replace

- **The plan serves the reviewers' attention.** Every rule above turns one large ask of many people into many small asks of one team each.
- **Prefer the plan that can stop at any step and leave things better.** Half-done with a gate and one pattern for new code is a good state. Half-done with two patterns and no gate is worse than not starting.
- **Sequence for what you will learn, not for what is easiest.** The step that could end the plan goes first.
- **Other teams' time is the scarce thing.** Ask for it once, with everything they need, at a time they can give it.
- **A plan is a claim about the future.** State what would change your mind, and look for it.

For the general method of weighing evidence, stating facts apart from inference and making a recommendation under uncertainty, see the `engineering-judgement` skill (https://github.com/xylarshayu/engineering-judgement). This skill applies that method to planning in one project.
