# Evidence behind the review skill

**Status: read from code, not run.** Unofficial. Sources are Bitwarden's public repositories on GitHub (pull requests, public review comments, commit history) and the public contributing docs, read at heads dated 11 December 2026 (clients [707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84), sdk-internal [3bc960095e](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481), server [98d3ed2bdc](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890), contributing-docs [07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3)). Nothing was learned inside the company. No person is named and nothing here ranks people or teams.

The full method, definitions and limits are in `landing-bitwarden-changes/references/evidence.md`. This page lists what is specific to review.

## What reviewers ask for

From 581 pull requests read one by one against a fixed codebook (461 merged). 840 asks from people, 473 from the review bot.

| Theme | People | Bot |
| --- | --- | --- |
| Correctness | 13% | 38% |
| Naming | 11% | |
| API design | 9% | |
| Cleanup and leftovers | 8% | |
| UI text, translation, accessibility | 7% | |
| Tests | 6% | 10% |
| Docs and comments | 6% | |
| Style nit | 5% | |

- **Weight of asks from people:** non-blocking 49%, blocking 31%, question 20%. From the bot: 86% non-blocking.
- **What authors did:** fixed 66%, explained without changing 11%, deferred 6%, no reply 3%.
- **On platform-owned code** (110 pull requests): naming 10%, API design 10%, correctness 9%, placement and ownership 8%.
- **Praise,** in 152 pull requests: design and abstraction 15%, tests 9%, responsiveness 7%, thoroughness 6%, docs 6%.
- **Approvals with comments still open:** 112 of 461.

The sample over-weights platform-owned code, large changes and difficult reviews, so these shares describe the sample. Two coders working apart agreed well on ask themes overall (overlap 0.85) and weakly on three of them: direction and pattern, build and dependencies, placement and ownership.

## What was reverted

60 reverts in the window (44 in `clients`, 12 in `server`, 4 in `sdk-internal`), each matched to the pull request it undid. Stated reasons across the 60: unintended behaviour change 10, broke a build or CI job 9, landed before it should have ridden a release 6, broken behaviour found in QA or tests 5, incompatible with the server, the SDK or older clients 5, process or a change of direction 11, broke a release 2, performance 1, not stated 11.

Reverted pull requests per 1,000 merged, with and without an attribute (26 reverts in the population used for counts, so ratios under about 2 are not evidence, and the testing row rests on a single revert):

| Attribute | With | Without |
| --- | --- | --- |
| Over 500 lines | 18.2 | 7.5 |
| Touches `libs/common` or `libs/angular` | 12.9 | 8.2 |
| Behind a flag | 5.8 | 9.9 |
| Description mentions testing | 4.7 | 9.8 |
| One approval only | 9.2 | 9.7 |
| No test file changed | 10.5 | 8.8 |

## The gap this skill is built around

Put the two tables side by side. Review asks concentrate on the code shown. Reverts concentrate on effects outside it. INFERENCE: the highest-value change to a review in this project is to spend the first minutes on the second list. The evaluation in `skills/evals/` tested whether a reviewer given this skill finds more of what people raised and more of what was later reverted or fixed, without raising more false alarms on clean changes. It did not find more: recall was level with the baseline, with fewer findings written. `skills/evals/results.md` has the tables.

## Security findings

Method and counts are on `security-classes.md`. One reader classified the findings; a second reading would move some between neighbouring classes (trust and authorization, keys and cryptography).

## Limits specific to review

- **Only public review is visible.** Conversations elsewhere, and reviews done by reading without commenting, leave no trace.
- **"No visible response" is not "ignored".** A fix can land without a reply.
- **A revert reason is what the revert says.** A quarter give none.
- **Phrasing counts are pattern matches** over sampled sentences and are rough.
