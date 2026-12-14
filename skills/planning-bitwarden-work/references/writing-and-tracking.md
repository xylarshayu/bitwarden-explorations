# What to write, for whom, and how to report progress

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

## The plan, in one page

A plan for this kind of work fits on a page. Longer plans were not found to land better, and the parts reviewers used were the ones below. `[judgment]` Fill this in before the second pull request and keep it current; a stale plan is worse than none.

```markdown
# <Outcome, in the words of the person who benefits>

Owner: <one person or team>      Tracking: <ticket>      Last updated: <date>

## Why, and the number
<The problem in two sentences.>
Baseline: <number> measured by `<command>` on <commit, machine or CI job>, <date>.
Target: <number or "the count below reaches zero">. What would make this not worth doing: <...>.

## What moves
Remaining: <count> <files | call sites | packages>, counted by `<command>`.
Owning teams: <team: count>, ...
Clients and versions affected: <...>. Hidden consumers checked: <publish, packaging, translations, caches, ...>.

## Steps
| # | Pull request | Owner | Behaviour change | Undone by | Rides on release | State |
| 1 | Baseline benchmark | ... | none | revert | any | merged #N |
| 2 | Scaffold: <interface>, unused | ... | none | revert | any | open #N |
| 3 | Gate: fail CI on new uses of <old> | ... | none for existing code | revert | any | |
| 4 | Producer: <server or SDK> | ... | none until used | flag off | N | |
| 5..k | <team> adopts | <team> | none, one-for-one | revert | any | |
| k+1 | Turn on | ... | yes | flag off | N | |
| k+2 | Remove old path, <team> | ... | none if step k+1 held | revert | N+? | |

## Proved first
<The assumption that could end this, how it was tested, the result.>

## Not doing
<What is out of scope and where it is tracked.>

## Changes to this plan
<Date: what changed and why.>
```

- **"Undone by" is the column that matters most.** If a row says "cannot be undone", that row needs its own review and its own date.
- **"Rides on release" forces the version question.** Leave it as "any" only for steps with no effect on what is stored or sent.
- **"Changes to this plan" is expected to have entries.** Nine of 15 ticket-based efforts changed plan visibly. `[measured]`

## When it needs a decision record

`[written]` The contributing docs say to write one when the decision is expensive to reverse, has several reasonable options, affects several teams or large parts of the code, or sets a pattern. A proposed record is merged even if it is later rejected, so that the reasoning is kept.

What the history adds:

- **A record does not adopt itself.** `[measured]` Five accepted records are not yet visible on `main` (see `direction.md` in the landing skill). The ones that are visible had a first pull request, a count and, lately, a gate.
- **Fill the Plan section.** `[written]` The template has one for follow-up work, migrations and owners. Put in it: the first three pull requests, the number that will be tracked and the command that produces it, the check that stops new uses of the old way, the owner, and the date the record will be revisited.
- **Bring numbers with a method.** `[judgment]` A claim such as "several times faster" with no measurement in this codebase invites the question and has no answer. Measure here, say how, and give the figure for the worst case as well as the best.
- **List what gets worse.** `[written]` The format asks for negative consequences. Records that name them are easier to accept, and the list is the start of the risk section of the plan.
- **Do not wait for the record to prove the idea.** `[elsewhere]` In comparable migrations the order was: a short spike with numbers, then the proposal, then the work. Here a scaffold pull request can carry the spike's result.
- **When the record and the code disagree later, say so in the record.** `[judgment]` An amendment that states what changed (a tool's defaults, a premise that no longer holds) keeps the record useful.

## What each reader needs

| Reader | Question they are asking | Give them |
| --- | --- | --- |
| A team whose code you will change | What do I have to do, and when? | "Nothing: one pull request will reach you, about N lines, mechanical, review by <date>." Or the real ask, once. |
| A reviewer on step k | Where does this sit, and what am I not seeing? | "Part k of n. Before: #a. After: #b. Not in this pull request: <...>." |
| A reviewer from another team on a shared pull request | Which files are mine? | A list per team, and what can be skipped |
| The security reviewer | Does this change what is trusted, stored or sent? | The data flow before and after, and the flag-off state |
| Someone deciding priorities | Is it working, and what is left? | Baseline, current number, remaining count, next irreversible step |
| A person joining later | Why is it cut this way? | The plan with its change log |

## Wording that worked in series descriptions

Seen across the per-team batches and scaffolds read. `[examples]`

- **"Nothing uses this yet."** On a scaffold.
- **"Behaviour does not change."** On a mechanical step, with the reason it cannot (a one-for-one swap, a move, generated code).
- **"Other teams can ignore this pull request."** On a per-team step.
- **"These can merge in any order."** Or the order, if there is one.
- **"Requires server #N."** On a consumer.
- **"With the flag off, nothing changes for users. With it on, ..."** On every behaviour step.
- **"On for all users since <version>."** On a removal, to show the old path is dead.
- **A before and after table** with the same rows as the baseline pull request.
- **"Part 1 of 3."** Then keep the numbering true when the plan changes.

## Reporting progress

- **Lead with the count.** `[elsewhere]` "214 of 600 remain (was 260 two weeks ago)." A number that can only go down, produced by a command in the plan.
- **Then the measured effect so far**, against the baseline, with the same method.
- **Then what is blocked and on whom**, by pull request number, with the age.
- **Then the next step that cannot be undone**, and its date.
- **Say when nothing moved, and why.** A flat line is information.
- **Where it goes.** `[judgment]` The tracking ticket and the description of the tracking pull request or issue, at a steady interval. Not scattered across review threads.

## Asking other teams for review

- **Ask once, with everything.** The series outline, their pull request, what is mechanical, how to verify it locally, and the date that matters.
- **Make their part small and theirs alone.** `[measured]` One owning team per pull request is the strongest lever in the data (see the landing skill).
- **Expect one team to be slow, and do not block the rest on it.** `[measured]` Within a batch, merge times differed more than twenty times between teams.
- **Offer the script.** `[elsewhere]` For generated changes, the command that reproduces the diff lets a reviewer check the generator instead of every line.
