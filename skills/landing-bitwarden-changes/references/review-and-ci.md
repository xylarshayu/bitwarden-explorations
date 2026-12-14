# Review and CI: what to expect and what to do

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

The written process is in the contributing docs ([code review](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/code-review.md)). This page gives the measured baseline, so you know when something is slow, and the moves that kept reviews short.

## The baseline

| | clients | server | sdk-internal |
| --- | --- | --- | --- |
| Median lines changed | 90 | 130 | 151 |
| Median hours to first human review | 9.8 | 10.4 | 7.3 |
| First review within 24 h | 68% | 71% | |
| First review after more than 7 days | 5.5% | 2.8% | |
| Median hours, ready to merge | 78 | 60 | 46 |
| Approved in one round | 60% | 62% | 61% |
| Changes requested at least once | 12% | 15% | 10% |
| Merged with one approval | 70% | 72% | 57% |
| An approval was dismissed at least once | 29% | 25% | 26% |
| Merged by the author | 93% | 95% | 94% |
| Median hours, last approval to merge | 1.7 | | |

Merging without an approval is close to absent: none in `clients`, 0.1% in `server`, 0.2% in `sdk-internal`.

## Before a person looks: the automated review

A review bot comments on about a quarter of pull requests, more in recent months. In a hand-coded sample, 38% of its asks were about correctness and 67% were fixed. Its findings are often real: a missing authorization check, a broken flag-off path, a flipped local default, test files left stale after merging `main`. They are also sometimes duplicated or wrong.

- **Run it while the pull request is a draft,** and work through the findings before asking a person.
- **Reply to each one.** Fix it and say so, or decline with one line of reasoning. Reviewers accept a reasoned decline, and the bot sometimes withdraws the finding.
- **Do not leave them silent.** A person reading later cannot tell "considered and rejected" from "not seen". For security findings from the bot, 47% had no visible response; for findings from people, 13%.
- **Expect people to pick them up.** Human reviewers relay or endorse bot findings ("please add the coverage from the bot's note").

Pull requests where the bot's threads were cleared in draft show the pattern at its best: a 3,000-line bundle with one human approval within a day (server#8507), a 590-line change approved 20 minutes after it was marked ready (server#8772), a 1,400-line change whose author fixed two of the bot's findings in draft, before any person looked (clients#24324).

## Approvals are fragile

Any push after an approval dismisses it. Merging `main` into the branch counts as a push.

| Teams touched | Had an approval dismissed | Mean dismissals when any |
| --- | --- | --- |
| One | 24% | 1.5 |
| Two | 46% | 2.3 |
| Three or more | 59% | 4.0 |

Within a size band, pull requests with a dismissal took about three times as long (51 to 200 lines: 162 h against 50 h). Part of that is the other direction: long reviews collect dismissals. The moves that avoid the avoidable ones:

- **Batch fixes.** One push per review round, not one per comment.
- **Leave `main` alone until the end.** Merge it once, right before the last approval, unless a conflict blocks review.
- **Say why when you must push after approval.** "Merged main to fix the conflict in X, no other change" gets a fast re-approval.
- **Get the slowest team's review first** when two teams must approve.

## Replying to threads

In the hand-coded sample (840 asks from people on 461 merged pull requests): 49% were marked or worded as non-blocking, 31% blocking, 20% questions. Authors fixed 66%, explained why not for 11%, deferred 6% to a follow-up, and left 3% unanswered.

- **Fix, explain or defer, and say which.** A deferral needs a ticket key.
- **Pushing back with a reason is normal.** It appears in 15% of sampled pull requests and is usually accepted.
- **Changes requested is not a verdict.** It is used for small points too and clears quickly once answered.
- **Resolved is not the gate.** 57% of pull requests with threads merged with at least one unresolved. The written rule is that the reviewer resolves, not the author. Make sure each has an answer.

What people asked about most, so you can check it yourself first: correctness (13%), naming (11%), API design (9%), leftover code and cleanup (8%), UI text, translation and accessibility (7%), tests (6%), docs and comments (6%). On platform-owned code: naming, API design, correctness, and where the code should live.

## The first push is usually red

In a sample of first pushes with check runs (743 in `clients`, 323 in `server`, 312 in `sdk-internal`):

| Check | Share of first pushes failing | What it means | Do |
| --- | --- | --- | --- |
| `Enforce Label` (clients) | 41% | No `t:` change-type label yet, or more than one, or a `hold` or `needs-qa` label is present | Add exactly one `t:` label. The labeler adds some automatically; wait for it, then fix by hand. |
| `Run tests` (clients) | 22% | A unit test fails | Yours. Reproduce locally with the path filter. |
| `Rust advisories` (clients) | 18% | A dependency advisory | Usually not yours. Check `main` first. |
| `Run typechecking` (clients) | 15% | Type errors, often in a client you did not build | Yours. Run the workspace type check. |
| Affected-project tasks (clients) | 14% | Lint, build or test in a project affected by the change | Yours. |
| `Enforce Label` (server) | 36% | As above | As above |
| `Run tests` (server) | 16% | | Yours. |
| `Lint` (server) | 12% | Lint or formatting | Run the formatter and the linter. |
| `Check Style` (sdk-internal) | 19% | Formatting or lint | Run the formatter and lint. |

- **A red first push costs nothing in review.** Pull requests whose first push failed a code check were approved in one round as often as the rest (66% against 67%). Push the draft early and let CI tell you.
- **`hold` and `needs-qa` block merge by design.** They fail the label check until removed. Pull requests labelled `needs-qa` waited a median 67 hours between last approval and merge, against under 2 hours otherwise.
- **From a fork,** some checks cannot run without secrets and show as failed or skipped. That is expected.
- **In `sdk-internal`,** the breaking-change check needs an explanation or a paired client pull request when it fires.

## If you are contributing from outside the organisation

The numbers are different: a median 573 hours to merge, and between 11% and 45% of pull requests merged, depending on size. In the sample, community pull requests that closed unmerged mostly stalled on process or product questions, not code. Open or find an issue or discussion first, keep the change small, and include before and after screenshots for anything visible.
