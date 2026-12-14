# Evidence: what was counted, how, and what it cannot show

**Status: read from code, not run.** Unofficial. The sources are Bitwarden's public repositories on GitHub (code, commit history, pull requests and their public review comments), the public contributing docs, and public write-ups of comparable migrations in other projects. Nothing here was learned inside the company: the notes were compiled by agents that read only the public sources listed below. No person is named and nothing here ranks people or teams.

The general sources, the window (14 December 2025 to 14 December 2026), the pinned commits and the definitions of effective lines, ready, hours, rounds and owning teams are in the landing skill's `references/evidence.md`. This page covers what is specific to planning.

## The 22 efforts

- **What an effort is.** A group of pull requests that belong to one piece of work. Two ways of grouping were used. Ticket-based: all pull requests across `clients`, `server` and `sdk-internal` whose first ticket key in the title is the same (15 efforts). Flag-based: the pull requests that add, read and remove one feature flag, with the server counterpart (7 efforts).
- **How they were chosen.** By hand. Ticket-based efforts with five or more merged pull requests in the window, taken to cover the kinds of work present: mechanical migrations, SDK moves, features across repositories, performance work, CI and tooling, a component rewrite. Flag-based efforts were taken from the flags with the most pull requests. This is a chosen sample, not a random one. Short, easy efforts are under-represented by construction.
- **Size.** 286 distinct pull requests outside the held-out set: 271 merged, 11 closed without merging, 4 open. One pull request can belong to two efforts and is counted once in per-pull-request figures.
- **How they were read.** About 110 pull requests in full (description and the human review timeline): every pull request in the ticket-based efforts, and the add, removal and anchor pull requests of the flag-based ones. The remaining flag-based pull requests were used through recorded fields and titles.
- **Step types.** Each pull request was given one type (scaffold, vertical slice, mechanical step, and so on) by hand from its description and diff summary. For the flag-based pull requests not read in full the type was assigned by rule: flag added, flag removed, "fix" in the title, otherwise vertical slice. So the vertical slice row leans on rule labels.
- **Held out.** About a fifth of all pull requests, including several whole efforts chosen in advance, were set aside before any of this was written and used only to test these skills (see `skills/evals/`). Fifty-one rows that would have fallen in the 22 efforts were held out and not read.

## The planned-split comparison

- **Population.** Merged `clients` pull requests by a person, outside the held-out set, not targeting a release branch, grouped by first ticket key. Tickets with exactly two or three pull requests: 106. Tickets with exactly one are the comparison.
- **Rule.** A later pull request counts as planned if it was opened before the earlier one merged, or its text says it is stacked on, depends on or is part of a series, or the earlier one promised it. It counts as an unplanned fix if it was opened after the earlier one merged and reads as a fix. Otherwise unclear.
- **Result.** 42 planned, 31 unplanned, 33 unclear.
- **How good the rule is.** Read by hand: 30 of 31 unplanned confirmed; 27 of 40 planned confirmed (68%). The misses were follow-ups asked for in review and unrelated work under one ticket key. Using only the hand-confirmed planned tickets gives the same median hours (83) and a lower one-round share.
- **Small cells.** The planned groups hold 4 to 14 tickets per size band.

## Flags and cross-repository order

Flag figures come from the git history of the flag definition files in `clients` and `server` (128 flags with both sides visible for order; 69 removals). Cross-repository order within efforts compares the first producer merge (server or SDK code, or the server flag key) with the first `clients` merge that changes behaviour.

## Evidence from elsewhere

- **What it is.** Public engineering write-ups, issues and pull requests from other open-source and commercial projects that moved package manager, bundler, test runner, monorepo tooling or a repo-wide code pattern: several dozen cases, collected for a separate set of notes. Each case was read at its source.
- **How it is used.** Only as `[elsewhere]`, and only where several independent cases agree. Projects are not named here because the claims are about the pattern; the cases differ from Bitwarden's in size, team structure and product.
- **What it cannot show.** Published migration stories are the ones that finished or failed loudly. Quiet abandonments are missing. Durations are mostly self-reported or computed from public dates.

## Written rules

Version compatibility, feature flags, evolutionary database design, API deprecation and the decision record process are quoted from `bitwarden/contributing-docs` at commit [07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3). Where this skill says `[written]`, the rule is theirs and the page is linked from `rollout.md`. The version compatibility page reached its present form late in the window, so there is no history yet to measure removals against it.

## Limits

- **Small numbers.** Twenty-two efforts. A row built on five or ten pull requests is an indication. The four "everything at once" openings and the one abandoned plan are counts, not rates.
- **Association, not cause.** Scaffolds may merge fast because they are low-risk, not because opening with one makes the effort go well. Per-team cuts are used by people who plan carefully in other ways too.
- **Public record only.** Planning that happened in tickets, documents, meetings and chat is not visible. An effort that looks unplanned here may have had a plan elsewhere. Turning a flag on leaves no public trace, so "days from last behaviour change to removal" stands in for "days on".
- **Baselines.** One effort in 22 stated numbers before and after. That is a count of what was written in pull requests, not of what was measured privately.
- **Mobile.** The mobile repositories were not read. Statements about mobile here come from the written rules only.
- **Time.** Wall-clock hours include nights, weekends and holidays, and the window includes year-end.
- **Readers.** Step types, plan changes and the wording examples were labelled by language models and spot-checked against the source by a second model, not by a second independent human coder.

## What was tested and not supported

| Idea | What the efforts showed |
| --- | --- |
| Opening many pull requests at once speeds each one up | No: 70 hours with more than three open at once, 59 otherwise. It lets fast teams finish early; it does not shorten reviews. |
| Stacking is the standard way to split | No: 24 stacked pull requests merged, at 168 hours against 64. |
| Baseline-first is common practice | No: one effort in 22, plus one case outside them. Recommended on evidence from elsewhere and on judgment, and labelled so. |
| Flags come out soon after launch | No: five of 13 removed within the window. |
| Splitting reduces total review time | No: it lowers time and friction per pull request; the sum over the parts is higher. |
