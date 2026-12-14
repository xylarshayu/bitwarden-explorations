# After the merge

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

How a change reaches users is described on the repository's page [how a change ships](https://github.com/xylarshayu/bitwarden-explorations/blob/main/architecture/1-5-how-a-change-ships.md). This page covers what the commit history shows about the day after: reverts, the release branch, and cleaning up.

## Reverts

Found by reading every revert commit on `main` in the window and matching it to the pull request it undid. This reading covers every merged pull request in the year, including the fifth held out of the other counts. The rates per 1,000 in `evidence.md` use the counted population only, which has 26 reverts.

| | clients | server | sdk-internal |
| --- | --- | --- | --- |
| Reverts | 44 | 12 | 4 |
| Commits on `main` | 4,053 | 1,850 | 954 |
| About one in | 92 | 154 | 239 |

- **Reverts come fast.** Median 26 hours from merge to revert. 20 of the 44 in `clients` were within 24 hours.
- **Stated reasons, all 60 reverts in the three repositories** (44 in `clients`, 12 in `server`, 4 in `sdk-internal`): unintended behaviour change 10, broke a build or CI job 9, landed before it should have ridden a release 6, broken behaviour found in QA or tests 5, incompatible with the server, the SDK or older clients 5, process or a change of direction 11, broke a release 2, performance 1, not stated 11.
- **What reverted changes had in common:** size (2.4 times as frequent over 500 lines: 9 reverts in 495 pull requests against 17 in 2,277, itself a small count). Three other leanings are too weak to count as evidence: no flag (36 of 38, where about 33 would be expected from the share of work without one), shared code (12.9 per 1,000 for changes touching `libs/common` or `libs/angular`, 8.2 otherwise), and no testing note in the description (38 of 41, the same share as all pull requests).
- **What did not separate them:** having tests in the pull request, or the number of approvals (9.2 per 1,000 with one approval, 9.7 with more).

What to do with that:

1. **Stay reachable for a day after merging** anything over 200 lines or in shared code.
2. **Revert first.** A revert is a normal event here, about once a week in `clients`. Do not fix forward under pressure unless the fix is a few lines and obvious.
3. **Land again with what was missing.** 25 of 60 reverted changes landed again. Of the 24 that could be compared: 10 unchanged (the timing was the problem), 8 larger, with a flag, tests or wider handling added, 4 nearly the same and 2 smaller. Say in the new description what differs from the reverted one.

## The release branch

- **Cadence.** A new major version of each client (the `M` in `YYYY.M.patch`) about every 27 days.
- **Timing a merge.** A change that needs server support not yet released, or that should not ship half-finished, must not be on `main` when the release branch is cut unless a flag keeps it dark. Six of the 60 reverts in the year gave timing as the reason.
- **Fixes after the cut.** 146 in the year in `clients`, median 38 lines, 60% at 50 lines or fewer. 129 were picks of a commit already on `main`, each through a short pull request against the release branch, landing a median 0.1 day after the original, most with one approval.
- **So keep fixes pickable.** A fix that might be needed on the release branch should be its own small pull request with no refactoring around it. A large change on `main` cannot be picked and gets replaced by a small targeted fix (clients#18302 is one such small fix).

## Cleaning up

- **Flag removal.** See `flags.md`. The ticket should exist from the day the flag was added.
- **Follow-ups you promised in review.** Reviewers accept "in a follow-up" when it comes with a ticket key. Open the ticket before merging and put the key in the thread.
- **Abandoned pull requests.** Of internal pull requests closed without merging, 57% never left draft, and the most common reasons were being superseded (28%) and being a proof of concept (22%). Close with a comment that links what replaced it, so the next reader of the ticket is not sent to a dead end.
- **The description.** It is the record people find later from `git blame`. Make it match what merged.
