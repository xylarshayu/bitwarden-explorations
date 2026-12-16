# The description

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. The Testing block in the skeleton and the last three examples come from a second reading on 16 December 2026 at clients `eba2650246`. `evidence.md` has the links and the method for both.

Each repository has a pull request template (`.github/PULL_REQUEST_TEMPLATE.md`) with a tracking link, an objective and a place for screenshots. 95% of merged pull requests keep its sections. This page is about what goes in beyond the template, because that is what separated easy reviews from long ones.

## The evidence

Two raters who could not see review outcomes scored 173 descriptions from 1 (weak) to 4 (strong). A second pair who could see outcomes agreed with them within one point every time, and the blind scores did not differ by outcome in a way that would suggest the outcome-aware scores were inflated.

| Blind score | n | One round | Changes requested | Median hours | Human review threads |
| --- | --- | --- | --- | --- | --- |
| 3 or 4 | 137 | 45% | 14% | 99 | 1.3 |
| 1 or 2 | 36 | 19% | 22% | 168 | 3.3 |

The better-described pull requests were also smaller on average (213 lines against 342), so part of this gap is size. Among those over 200 lines the gap remains: 32% against 20% one round, 104 against 206 hours.

By element, over the same 173:

| The description... | One round with / without | Other difference |
| --- | --- | --- |
| says why | 45% / 23% | 94 h / 151 h |
| says what is out of scope | 47% / 36% | changes requested 11% / 18% |
| guides the reviewer | | changes requested 7% / 17%, 81 h / 118 h |
| says how it was tested | 47% / 37% | |
| notes a risk | no difference | |

Length did not predict anything: within a size band, objectives over 1,000 characters did no better than those of 40 to 300. Only 8% of descriptions in the full year mention testing at all. The testing row is 43 descriptions against 130. They were not faster (120 hours against 101) and drew as many change requests (16% against 15%), so the skill treats a testing note as judgment and not as a measured effect.

## A skeleton

Keep the template's headings. Add these under the objective. Leave out any that do not apply. The Testing block is explained in `proof.md`, with the rules that make it checkable; a small change gives the result, the command that produced it and the one gap that matters.

```
## Objective
<What changes for the user or the code, and why now. One short paragraph.>

**Part of:** <series or epic, which part this is, what merged before, what comes next>
**Flag:** <name>. With the flag off: <what happens, and how that was checked>.
**Needs first:** <server or SDK pull request that must be on main before this merges, or "nothing">

## For reviewers
- <owning team handle>: <which files, what to look at>
- <second team, if any>: <only these files; the rest is the first team's>
- Unchanged moves: <files that are moved or copied without edits>
- Skip: <generated files, snapshots>

## Testing
**Claim:** <one sentence: what is true after this change that was not true before. Or: "No behaviour change.">

| # | Case | Before (the target branch at <sha>, usually `main`) | After (this branch at <sha>; with a flag, one row for off and one for on) | How checked |
|---|---|---|---|---|
| 1 | <the change, on which client> | <what was observed> | <what was observed> | unit / e2e / manual / command |
| 2 | <the nearest case that must still work> | <what was observed> | <the same> | |

- **Fails without the change:** <for a fix: which tests fail, for the expected reason, with the source change reverted, and the command; controls that pass on both sides listed apart>
- **Run on:** <client and build type; browser or operating system with version; which server>
- **To check it yourself:** <numbered steps from a named start state, each with what you should see>
- **Not checked:** <each client, platform or path not run, with the reason>

## Left out
- <Thing> , tracked in <ticket>
```

## What good ones did

- **Named the unchanged part of a large change.** Every file except the strings file is byte-identical to the already reviewed branch, and the description says so: approved in half an hour at 5,000 lines (clients#24632).
- **Grouped by area with an explicit "Left out" list,** on a 45-file port (server#8685).
- **Stated merge order, a behaviour table by condition, and a table of which test covers which case;** two teams approved without a question (clients#24924).
- **Gave the deploy order and a manual test matrix** for client work waiting on a server endpoint (clients#23390).
- **Listed each behaviour change of a dependency upgrade** and whether it breaks clients (sdk-internal#1802).
- **Said how unchanged output was verified** when touching shared startup code (server#7878).
- **Named invariants later work must keep** in a notes-for-reviewers section (server#7827).
- **Stated a known trade-off** up front instead of leaving it to be found (server#8870).
- **Gave the exact run command, the services needed and repeat-run results** for end-to-end tests (clients#24965).
- **Put the observed values in a table of cases** (clients#24364) **and showed the old behaviour beside the new** (clients#25146), so the reviewer could check each row.
- **Said that each new unit test fails without its change,** and that the end-to-end test passes on `main` too and so guards the behaviour without reproducing the failure (clients#25311).
- **Listed what was not checked** (clients#24967, clients#23801).

## What goes wrong

- **The description drifts from the diff.** Review changes the change. Re-read the description before the last approval and before merge.
- **Screenshot placeholders never filled.** If the template's screenshot section says "to do", fill it or delete it.
- **"Purely additive" when a check says otherwise.** If a breaking-change check or a type check disagrees with the description, the description is wrong until shown otherwise.
- **A long narrative of how you got here.** Reviewers ask for history and exploratory commentary to be cut, in descriptions and in code comments alike.

## Titles

`[KEY-123] Imperative summary`, under 70 characters. 73% of `clients` titles use the bracketed key and 77% are under 70 characters. `server` and `sdk-internal` have no written title rule and follow the same shape at 69% and 60%.
