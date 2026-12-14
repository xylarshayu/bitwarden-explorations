# Cutting the work

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

How to turn one ticket into pull requests that each get a yes from one team in one sitting. Numbers are for `clients`, merged pull requests by people, 14 December 2025 to 14 December 2026, counted as described in `evidence.md`.

## The order of cuts

First ask whether to cut at all. 92% of tickets are one pull request, and a change of a few hundred lines with one owning team and one concern should stay whole. Cut when there are two owning teams, a second repository, preparation that can land without changing behaviour, or more than about 500 lines of code that is not mechanical.

When you do cut, apply these in order. Stop as soon as every piece has one owning team, does one thing and can be judged without the piece after it. Under about 200 lines each is the aim, not a rule to cut further for.

| # | Cut | What goes in the piece | Why this cut comes here |
| --- | --- | --- | --- |
| 1 | By owning team | Each team's files, per `.github/CODEOWNERS` | The largest cost after size. One team: 73 h, 64% one round. Two: 101 h, 41%. Three: 188 h, 33%. |
| 2 | Preparation out | Renames, moves, extractions, new interfaces with no caller, the flag itself. No behaviour change. | Reviewed by reading, not by reasoning about behaviour. 22 h median, 0 of 17 change requests when used to open an effort. |
| 3 | Producer out | Server endpoint, SDK function, database migration | Consumers cannot merge safely before it. Server or SDK first in 13 of 13 cross-repository efforts. |
| 4 | Mechanical out | Codemod output, generated code, bulk moves | Reviewable at any size if labelled. 32 of 38 per-team mechanical pull requests were approved in one round. |
| 5 | Vertical slices | One user-visible step each, behind the feature's flag | What is left. Keep each under 200 lines where possible. |
| 6 | Cleanup last | Flag removal, deletion of the old path | One pull request per owning area. See `flags.md`. |

## What the size bands cost

| Effective lines | Share of merged | Approved in one round | Changes requested | Median hours, ready to merge |
| --- | --- | --- | --- | --- |
| 1 to 10 | 18% | 89% | 2% | 22 |
| 11 to 50 | 22% | 73% | 6% | 62 |
| 51 to 200 | 25% | 60% | 9% | 90 |
| 201 to 500 | 17% | 43% | 17% | 117 |
| 501 to 1,000 | 9% | 29% | 24% | 127 |
| 1,001 to 2,000 | 5% | 28% | 35% | 192 |
| Over 2,000 | 3% | 32% | 26% | 98 |

"Effective lines" are added plus deleted lines without lock files, non-English locale files, snapshots and generated API code. The over-2,000 band is faster than the one below it because it is mostly mechanical work.

Does splitting pay at the level of the whole ticket? Not clearly in hours. Tickets delivered as two pull requests did not show less total review time than same-size tickets delivered as one, and 92% of tickets are one pull request. `[measured]` What splitting buys is fewer review rounds per piece, a smaller revert when one is needed, and pieces that can be picked into a release branch. Split for those reasons, by the cuts above. Do not split a 150-line single-owner change into three for its own sake.

## Owners and size together

| Effective lines | One team | Two teams | Three or more |
| --- | --- | --- | --- |
| 11 to 50 | 67 h | 35 h | 97 h |
| 51 to 200 | 91 h | 88 h | 91 h |
| 201 to 500 | 121 h | 96 h | 161 h |
| 501 to 1,000 | 113 h | 132 h | 321 h |

Rounds rise with team count in every band (1.6, 1.8, 2.0 at 51 to 200 lines; 2.3 against 4.2 at 501 to 1,000). So: a small change may cross two teams without much cost. A change over 200 lines should not cross three.

Code owned by `@bitwarden/team-platform-dev`, most of the shared layer, shows it most clearly:

| | n | Median hours | One round | Changes requested |
| --- | --- | --- | --- | --- |
| Platform-owned files only | 271 | 26 | 74% | 3% |
| Platform-owned files plus another team's | 229 | 161 | 33% | 23% |

The gap holds inside each size band (51 to 200 lines: 40 h against 89 h; 201 to 500: 40 h against 148 h; 501 to 1,000: 156 h against 316 h).

## What a planned split buys

Tickets in `clients` that were delivered as two or three planned pull requests, against tickets of the same total size delivered as one. `[measured]`

| Total lines | Planned split, hours per pull request | Single pull request, hours | Change requested, split | Change requested, single |
| --- | --- | --- | --- | --- |
| 51 to 200 | 76 | 96 | 8% | 9% |
| 201 to 500 | 79 | 121 | 7% | 20% |
| 501 to 1,000 | 80 | 144 | 0% | 25% |
| Over 1,000 | 122 | 164 | 31% | 32% |

- **Each part merges faster and with less friction**, most clearly at 201 to 1,000 total lines.
- **The total is not smaller.** Summed over its parts, a split ticket spent more hours in review (234 against 120), counting overlapping time twice. Splitting buys easier reviews and safer merges, not less work.
- **Over 1,000 lines the parts are still large**, and the advantage in change requests disappears.
- **Small cells and an imperfect rule.** 4 to 14 split tickets per band; "planned" was detected by timing and wording and confirmed by reading in 68% of a sample. The method is in the planning skill's `references/evidence.md`.

## Series, stacks and feature branches

Three ways to deliver several pull requests. What the year shows for each:

- **A series off `main`.** Each piece branches from `main` after the previous one merged, or is independent. The common case. Pieces in a declared series were approved cleanly more often when large: among pull requests over 500 lines, 41% of the clean ones said which part of a series they were, against 15% of the ones that took several rounds. `[measured, hand-coded sample]`
- **A stack.** Each piece is based on the previous piece's branch. Rare and not faster: 35 pull requests in the year were stacked and later retargeted to `main` (43 h, 44% one round, 23% changes requested). In the multi-pull-request efforts read by hand, stacked pieces took 168 h against 64 h for the rest. If you stack: keep the depth to two or three, name the parent in the description, and state the merge order.
- **A long-lived feature branch.** Small pull requests merge into the branch quickly (278 in the year, 2 h median), and the branch reaches `main` later in bundles. The bundles are large. They were approved fast when each said which predecessor it follows, that it sits behind a flag that is off, and which files are unchanged from the reviewed branch (clients#24231, clients#24235, clients#24614). Use this only when a team already works that way.

## When large is right

- **Moves and ports,** if the description says what is byte-identical and what is new (clients#24632, clients#24667, server#8685).
- **One team's mechanical batch,** such as one codemod applied across that team's files.
- **A schema-only step,** stating what is out of scope and which tests cover it (server#8521).
- **An atomic change,** where no intermediate state compiles. Say that it is atomic and why.

## Worked examples from the history

- **Peel each team's part into its own pull request, and state the chain and the flag-off behaviour:** clients#24394.
- **A preparatory extraction that names the work it enables and states there is no user-facing change:** clients#24834.
- **Ship the part that does not need the new SDK release first, and say what the follow-up adds:** clients#23559.
- **A stripped-down pull request with only the necessary change, opened to replace a first attempt that had grown, with a link back to it:** clients#20334 is the stripped-down one.
- **A rename and a feature kept as separate commits that each pass the suite:** server#8599.
- **A stacked change that states merge order and gives a behaviour table by condition:** clients#24924.

## Checks before opening

1. `scripts/shape.py --base origin/main` shows one owning team, or the description explains why not.
2. No file is in the diff only because of formatting or an unrelated rename.
3. If this is part of a series, the description says which part, what came before and what comes next.
4. If something upstream must merge first, it has merged, or a flag keeps this dark.
