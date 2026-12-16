# Evidence: what was counted, how, and what it cannot show

**Status: read from code, not run.** Unofficial. The sources are Bitwarden's public repositories on GitHub (code, commit history, pull requests and their public review comments) and the public contributing docs. Nothing here was learned inside the company: the notes were compiled by agents that read only the public sources listed below. No person is named and nothing here ranks people or teams.

## Sources

- **Pull requests.** Every pull request created or updated from 14 December 2025 to 14 December 2026 in `bitwarden/clients` (6,628), `bitwarden/server` (2,558), `bitwarden/sdk-internal` (1,378) and `bitwarden/contributing-docs` (220): 10,784 in all, read through GitHub's public API with reviews, review threads, timeline events, labels and file lists.
- **Check runs** on the first pushed commit of a sample: 743 in `clients`, 323 in `server`, 312 in `sdk-internal`.
- **Commit history** of the four repositories for reverts, flag definitions, release branches and the direction counts, at heads dated 11 December 2026 (clients [707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84), sdk-internal [3bc960095e](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481), server [98d3ed2bdc](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890), contributing-docs [07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3)).
- **Written rules.** The contributing docs and each repository's agent files (`.claude/`, `AGENTS.md`, pull request templates, workflows) at the same commits.

## Definitions

- **Population.** Unless stated, pull requests merged into `main` in the window and opened by a person. Bots and automated version or sync pull requests are excluded.
- **Effective lines.** Added plus deleted lines, without lock files, non-English locale files, snapshots and generated API code.
- **Ready.** Creation time, or the first ready-for-review event if opened as a draft. **Hours** are wall-clock hours from ready to merge, nights and weekends included.
- **A round.** A burst of human review activity followed by an author commit. "One round" means approved without a further author commit in between.
- **Approved clean at the first review.** The first review by a person is an approval and no person opened a comment thread. 55% of reviewed pull requests in `clients`; 60% were approved in one round.
- **Owning teams.** Distinct owners of the changed files under the repository's CODEOWNERS file at the head commit, leaving out catch-all owners. Files matched by no rule count as zero teams.
- **Behind a flag.** The diff or description references a feature flag key from the flag definition file.
- **Reverted.** A later commit on `main` reverts the merge commit, matched by message and content.

## The held-out fifth

Before any reading or synthesis, about a fifth of pull requests were set aside by a fixed rule (pull request number or first ticket number ending in 3, plus five whole multi-pull-request efforts and one flagged feature). Counts in these skills are from the other four fifths: for `clients`, 2,772 merged pull requests by people. The held-out part was used for two things: checking that the size and team tables have the same shape there (they do), and the evaluations in `skills/evals/`. Two readings of commit history cover the whole year and so include held-out pull requests in their totals: the 60 reverts (44 in `clients`) and the flag definitions. The security reading left the held-out pull requests out. No held-out pull request is cited as an example.

## Kinds of evidence

| Label | What it is | Size |
| --- | --- | --- |
| `[measured]` | A count over the population above | Thousands of pull requests |
| `[measured, hand-coded sample]` | A stratified sample read one by one against a fixed codebook | 581 pull requests (461 merged, 120 closed), weighted toward platform-owned code |
| `[examples]` | A pattern seen in several pull requests during that reading, without a count over the population | Several each |
| `[judgment]` | A recommendation with no count behind it | |

About the hand-coded sample:

- **Sampling.** Thirteen strata from a pool of 4,727, over-sampling platform-owned code, large changes, reverted changes, changes with many review rounds, and pull requests closed without merging. Shares from the sample describe the sample, not the population.
- **Agreement.** Two coders working apart on the same 40 pull requests agreed strongly on description features (kappa 0.93 to 1.0), description quality (0.80, never more than one point apart), friction (0.96) and security relevance (0.84). They agreed weakly on three themes of review comments: direction and pattern (0.48), build and dependencies (0.47), placement and ownership (0.53). Shares for those three are rough.
- **Coders were language models,** so agreement shows the codebook can be applied consistently, not that it is right.
- **Blind check.** Coders could see how each review went. To test whether that coloured their description scores, 173 descriptions were scored again by raters who saw only the description. The effect survives, and the gap between blind and outcome-aware scores is no larger for pull requests that went well.
- **Multi-pull-request efforts.** 22 efforts, 286 pull requests, read end to end for sequencing.
- **Security review.** 14,370 review comments by people and 5,181 by the review bot were screened by keyword; 1,020 were read; 309 findings in 213 pull requests were classified by one reader.

## The second reading, 16 December 2026

The page `proof.md` comes from a second pass with a different question: what makes a change checkable, as opposed to quick to merge. The repositories were read at clients `eba2650246`, sdk-internal `01be1a51ae`, contributing-docs `db2ae7de94`, server `ec89a77253`. The same rules apply: public sources, aggregate counts, a pull request number only as an example of something done well, and only if it merged.

- **Testing sections.** 5,975 pull requests created in `clients` from 16 December 2025 to 15 December 2026; 5,286 after bot accounts are removed. A description has a testing section when it has a heading such as "Testing", "Verification", "Test plan", "How to test", "QA notes" or "Steps to reproduce", or a line that starts with a label such as "Testing:" (template comments removed first). 458 have one (8.7%). By month created: 2.7% in January 2026, 10.8% in October, 17.8% in November, 23.4% in December to the 15th. The heading test has a few false positives and misses testing notes written as ordinary prose, so read the shares as accurate to about one point. The 8% in the first reading came from a different test over a window ending two days earlier; the two figures are close but are not the same count.
- **The rare parts.** "Fails without the change" (about 1%) and a list of what was not checked (about 2%) are pattern matches over the same 5,286 descriptions, checked by reading the matches. They are lower bounds.
- **What the best ones contain.** About 60 of the highest-scoring descriptions were read by hand and each was marked for eight elements (cases with results, old behaviour beside new, exact environment, steps, media, command output, a negative check, stated limits). The examples in `proof.md` are the merged ones among them, each opened again to confirm it shows what it is cited for.
- **Effect on review.** 3,294 merged pull requests by people inside the organisation: a change request on 12.5% of those with a testing section and 10.5% of those without (the 95% interval on the difference is about plus or minus 5 points), with the sign flipping between size bands. Median hours to merge 109 against 94. Restricted to October to December 2026: 10.3% against 8.5%, 62 hours against 67. No effect either way can be claimed.

## What this cannot show

- **Cause.** Everything here is an association in one year of history. Small pull requests may be quick because easy work is small. Where a confounder is known (size, team count), the comparison is made within a band, and the text says when an effect disappears.
- **Anything not on GitHub.** Ticket content, chat, calls, planning and QA are invisible. A review that looks silent may have happened elsewhere.
- **Review quality.** Speed and number of rounds are not correctness. A fast approval can be a missed defect: in 20 cases where a security fix followed an earlier reviewed change to the same files, no earlier review had named the later defect.
- **Hours.** Wall-clock medians are skewed by weekends and time zones. Use them to compare, not to predict.
- **Small counts.** Reverts are rare (26 in the `clients` population used here), so revert ratios under about 2 are not evidence.
- **Check results.** GitHub reports a check's current state, so reruns hide earlier failures. First-push figures are lower bounds.
- **The future.** Process changes. The share of merged pull requests with review-bot threads moved between 9% and 57% from month to month within the window.

## What was tested and not supported

These were plausible and did not hold, or held only in part. They are not recommended in the skill.

| Idea | What the history shows |
| --- | --- |
| Stacked pull requests land faster | Mixed. Rare on `main` (35 in the year): fewer hours than the rest (43 against 77) but more rounds, and slower inside multi-pull-request efforts (168 hours against 64) |
| A flag speeds up review | No. Same or slower within a size band. Its benefit is a way to turn a change off; the revert counts are too few to show more. |
| Splitting a ticket reduces total review time | Not at ticket level. Per-piece outcomes improve; summed hours do not. |
| More approvers means fewer reverts | No difference (9.2 against 9.7 per 1,000) |
| Tests in the pull request prevent reverts | No difference (46% against 52%) |
| A longer description is better | No. Content matters, length does not. |
| Author notes on their own diff help large changes | No measurable effect; hard changes get more notes |
| Following the direction of travel gets easier review | The opposite within the sample; such changes are larger |
| A red first push hurts | No |
| A testing section in the description speeds review | No measurable effect on change requests or hours, over the year or over its last three months. It is recommended for what it makes checkable, not for speed. |

## Reproducing

The counting scripts and the raw API responses are kept outside this repository, because the raw data carries names. The method above is complete enough to rebuild them: one pass over the public API for the window, CODEOWNERS matching per file (see `scripts/shape.py` for the matcher), and medians by band. The evaluation harness is in this repository under `skills/evals/`.
