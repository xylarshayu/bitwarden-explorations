# Proof: showing that a change works

**Status: read from code, not run.** Added 16 December 2026 from a second reading: the descriptions and review comments of pull requests created from 16 December 2025 to 15 December 2026 in `bitwarden/clients`, with the repositories read at clients `eba2650246`, sdk-internal `01be1a51ae`, contributing-docs `db2ae7de94`. `evidence.md` says how each number was counted.

**Why a page on this.** The pull request template has three headings: tracking, objective and screenshots. It has no place for how the change was tested, and most descriptions do not say. A reviewer who approves is asked by the contributing docs to have "confidence in that the code works and that it does what the PR claims". This page is about giving them that on the page, in a form they can check.

Labels are the ones the skill uses.

## What the record shows

- **A testing section is still uncommon, and rising.** `[measured]` Through 15 December, 458 of the 5,286 descriptions written by people in `clients` (8.7%) had one, by a count of headings and line labels. The share rose from 2.7% of those opened in January 2026 to 23.4% in December to the 15th.
- **The parts that carry the most are the rarest.** `[measured]` About 1% of descriptions say that a new test fails without the fix. About 2% list what was not checked.
- **Reviewers ask for those parts.** `[examples]` The written questions in review are about the path with the flag off, which clients and operating systems were run, and whether the new test fails without the fix.
- **End-to-end tests now belong to the change.** `[written]` An accepted decision record (ADR 0042, 8 December 2026) puts end-to-end tests beside the code they cover, and the repository's own skill for writing them says of a bug fix: "run the test without the fix too. It must fail there."
- **No speed benefit is established.** `[measured]` The comparisons of change requests and hours to merge show no effect either way. `[judgment]` Write the section because a short test note lets a reader reproduce the result, and because filling it in shows you what you did not run.

## The block

Under a `## Testing` heading, between the objective and the screenshots. Drop the lines that do not apply. A small change gives the result, the command that produced it and the one gap that matters.

```
## Testing
**Claim:** <one sentence: what is true after this change that was not true before. Or: "No behaviour change.">

| # | Case | Before (the target branch at <sha>, usually `main`) | After (this branch at <sha>; with a flag, one row for off and one for on) | How checked |
|---|---|---|---|---|
| 1 | <case> | <what was observed> | <what was observed> | unit / e2e / manual / command |

- **Fails without the change:** <for a fix: which tests fail, for the expected reason, with the source change reverted, and the command; controls that pass on both sides listed apart>
- **Run on:** <client and build type; browser or operating system with version; which server>
- **To check it yourself:** <numbered steps from a named start state, each with what you should see>
- **Not checked:** <each client, platform or path not run, with the reason>
```

## Six rules that make it checkable

1. **Every cell holds an observed value.** An amount, an exit code, the text on screen, "3 passed". Never a tick, "works" or "ok". `[examples]` clients#24364 puts the amounts in the cells of its table of cases.
2. **Show the old behaviour beside the new.** Run the same thing on the branch the change will merge into and on yours, and report both, including failures that are already there. For a change stacked on another branch, the comparison is with that branch, not with `main`. `[examples]` clients#25146 does this; clients#24924 sets out the behaviour for each flag state. `[judgment]` Flag off against on is not this comparison: a mistake both states share shows in neither row.
3. **For a fix, see the reproducing test fail for the expected reason.** In a separate checkout (`git worktree add`), put the source files back to the base, keep the new tests and run them: the same assertion must fail there and pass at the head. `[examples]` "Each one fails without its change" (clients#25311); "It fails without the fix" (clients#25284); a spec "which fails on main and is fixed by this" (clients#25092).
4. **Keep three results apart: a reproduction, a control and a setup failure.** `[judgment]` A reproduction fails without the change and passes with it. A control, such as the nearest case that must keep working, passes on both sides: list it, and do not count it as proof of the fix. A test that does not compile or cannot set up against the old code is inconclusive: say so and name the closest check you used. `[examples]` clients#25311 says that each new unit test fails without its change and that its end-to-end test passes on `main` too.
5. **Name what it ran on.** Browser and version, operating system, install type, server. `[examples]` clients#21466 gives its results by browser and version.
6. **Write the not-checked list.** `[examples]` clients#24967, clients#23801. Name the clients and platforms you did not run. Write "inconclusive" for a check that could not run. Do not round it up to a pass.

## Tests that prove something

- **Two questions for each new test.** `[judgment]` Would it fail if the behaviour broke? Would it survive a refactor that keeps the behaviour? A test that only asserts a mock was called fails the first, unless the call is the behaviour ("saves once", "never logs the value").
- **Vary the order of events.** `[examples]` The strongest regression tests in the shared layer keep the same service instance and change the order: subscribe after the value changed (clients#25196), a second account and an older call finishing after a newer one began (clients#24072), a recipient that never answers (clients#25092), a timeout or a disconnect while a call waits (clients#25046).
- **No test is sometimes right, and then it is said.** `[judgment]` Where a change ships without an automated test, write the reason as one line.

## Evidence on a public repository

- **From a throwaway account.** `[judgment]` Attachments on a public repository can be read without signing in. Look at each image and recording for email addresses, names and vault contents before attaching.

## What the checks do and do not show

- **Required to merge:** `[written]` one code owner approval, lint, the unit tests (which include the type check), the label check, and the two visual checks. No coverage percentage and no end-to-end run is on that list.
- **The end-to-end workflow runs nightly, and on a pull request only when it changes the `e2e/` folder or carries the `ci:km-e2e-tests` label.** `[written]` The workflow's web suite drives a deployed environment: in the words of the suite's README, "a PR's web changes are not under test".

So one line in the block says which suites ran against this code and which did not.
