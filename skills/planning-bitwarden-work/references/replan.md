# When to stop and plan again

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

Changing the plan is the usual case. Nine of 15 ticket-based efforts changed plan visibly, and so did at least one flag-based effort. `[measured]` What separates the ones that finished is that they changed early and said so.

## How plans changed in the efforts read

| Change | Efforts | What it looked like |
| --- | --- | --- |
| Whole plan cut again | 3 | The first attempt was closed with a pointer to its replacement. The new cut was by owning team (2) or by layer (1). |
| Split during review | 1 | Reviewers asked; one pull request became several. |
| A step dropped | 1 | An SDK change needed another platform first and was taken out. |
| A flag added because review asked | 1 | The pull request that gained it was ready for weeks. Deciding on the flag in the plan would have been cheaper. |
| Experiments closed on the numbers | 1 | Six measured attempts closed by design, with the figures in the closing comments. |
| A step folded into another, catch-up steps added | 1 | Old-style code kept arriving during the migration. |
| Order changed, refactor moved to follow-ups | 1 | A reviewer-requested refactor became named follow-up pull requests so the feature could land. |

## Signals, with where they come from

| Signal | Source | Threshold to act |
| --- | --- | --- |
| A pull request ready for review for a long time | `[measured]` 19 of 286 were ready more than 14 days | Two weeks, or one week with no review at all |
| Review rounds piling up | `[measured]` 36 of 286 took four or more rounds, over half of them in two efforts | The third round on one pull request |
| A deep stack | `[measured]` Stacked 168 hours against 64; the abandoned plan was 14 deep | Deeper than three |
| Slices crossing teams | `[measured]` In the efforts, at 100 to 1,000 lines: 129 hours and 25% one round at three or more teams (12 pull requests), against 45 and 62% at one (73) | Any slice with three teams; two teams over 200 lines |
| Catch-up work | `[examples]` Three catch-up pull requests in one migration | The first one |
| The opening pull request is large | `[measured]` None of four merged as planned within 14 days | Before opening it |
| The number is not moving | `[elsewhere]` Projects that changed metric or scope when the measure went the wrong way finished; one found the new tool slower and reframed the goal | Two reports in a row with no change |
| Total cost rising while the headline falls | `[elsewhere]` Critical path shorter, total compute higher, a coverage threshold lost on the way | Any time a secondary number gets worse |
| A check that cannot fail | `[elsewhere]` A job marked to continue on error stays green while logging that it could not run | When adding any non-blocking check |
| A draft far behind `main` with no reviewer | `[elsewhere]` Experiments without an owner stayed open for most of a year | Thirty days without a push or a review |
| Upstream changed | `[elsewhere]` A tool's new major version stopped reading the configuration a long-running branch relied on | Any major release of the tool being adopted |
| A flag past its date | `[measured]` 44 of 65 live flags in `clients` were older than 90 days | The date in the plan |
| The fix-up tail runs long | `[elsewhere]` Fix-up waves after a cutover ran from one day to ten weeks | Longer than the budget in the plan |

## What to do at a signal

1. **Stop opening new pull requests in the series.** Let what is in review finish or close it.
2. **Take the numbers again.** The count remaining, the measured effect, the age of each open pull request.
3. **Name the cause in one sentence.** Wrong axis, too large, missing gate, no owner, premise false, outside change.
4. **Choose one of four.**
   - **Cut again.** Close the oversized pull request with a link to what replaces it. Do not keep reshaping it in place; the review history stops matching the diff.
   - **Reduce.** Finish the part that pays for itself, gate the rest, record what is left and why.
   - **Pause with a date.** Leave `main` consistent, write the state into the plan, name who will look again and when.
   - **Stop.** See below.
5. **Write it in the plan's change log and tell the teams already asked for review.**

## Stopping well

A stopped effort should leave the repository no worse than it found it. `[judgment]`

- **One pattern for new code.** If the gate is in, keep it or remove it deliberately. Do not leave a half-enforced rule.
- **No orphans.** Close open pull requests with a comment saying what was learned. Delete branches. Remove scaffolding that nothing uses, or record who will use it and when.
- **Flags decided.** Each flag is either on its way to removal with an owner or removed with its feature.
- **The record updated.** If a decision record started this, amend it with what was measured and why the work stopped. A superseded or rejected record is a useful one.
- **The number published.** The baseline and the last measurement, with the method, so that the next attempt starts from evidence.

## Not signals

- **A red check on the first push.** Three quarters of first pushes have one. `[measured]`
- **A reviewer disagreeing.** Replying with a reason is normal, and a tenth of review asks end that way. `[measured]`
- **One slow team in a batch.** Expected; do not block the rest.
- **A revert.** `[measured]` Two of 271 merged pull requests in these efforts were reverted and both landed again within four days. Revert first, fix, continue.
