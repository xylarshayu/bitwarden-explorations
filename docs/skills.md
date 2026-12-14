---
title: Three skills for working in Bitwarden's public repositories
objective: What each of the three skill sets does, what it weighs, the practices that carry the most weight with the evidence for each, how the sets sit beside Bitwarden's own rules, and what the evaluations showed.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

**Status: read from code, not run.** Unofficial notes, not Bitwarden's documentation. Built from public pull requests, public review comments, commit history and the public contributing docs, read at [clients 707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84), [sdk-internal 3bc960095e](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481), [server 98d3ed2bdc](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890) and [contributing-docs 07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3), all from 11 December 2026. Pull request history runs to 14 December 2026. Nothing was learned inside the company. No person is named and nothing ranks people or teams.

**The short version.** [`skills/`](../skills/README.md) holds three agent skills. A skill is a folder of instructions that a coding agent loads when a task matches its description. Bitwarden's repositories already tell an agent how to write the code. These three cover the decisions around the code, and each recommendation carries a label saying how strong its evidence is.

| Skill | For | The idea in one line |
| --- | --- | --- |
| `landing-bitwarden-changes` | One piece of work, from ticket to the day after merge | Review time follows the number of teams that must approve a change as well as its size, so know the owners before writing and cut by owner when you cut |
| `reviewing-bitwarden-changes` | Reviewing a pull request, or your own diff before asking for review | Review comments are about the lines shown; reverts come from what is not shown, so read for that first |
| `planning-bitwarden-work` | Work that takes more than three pull requests, two teams, two repositories or a release boundary | Open with a pull request that does nothing, then go one owner and one layer at a time, each step shippable and undoable |

```diagram title="Where each skill applies"
flowchart LR
  P["planning-bitwarden-work<br/>weeks to months"] --> L["landing-bitwarden-changes<br/>one pull request"]
  L --> R["reviewing-bitwarden-changes<br/>each review, and self-review"]
  R --> L
  B["Bitwarden's own rules and skills<br/>how to write the code"] -.-> L
  B -.-> R
  B -.-> P
```

**Where the numbers come from (FACT).** Every pull request created or updated between 14 December 2025 and 14 December 2026 in `clients`, `server`, `sdk-internal` and `contributing-docs`: 10,784. About a fifth were set aside before any reading and used only to test the skills. Counts below are for `clients` unless another repository is named: 2,772 merged pull requests by people. "Hours" means the median of wall-clock hours from ready-for-review to merge. "One round" means approved without a further author commit after the first review.

```callout tone=info title="How to read the labels"
**FACT** is a count over that year, or something read in the code or the contributing docs at the commits above.
**INFERENCE** is reasoned from those facts.
Inside the skills the labels are finer: `[measured]`, `[examples]` (several consistent cases read by hand), `[written]` (Bitwarden's own rule), `[elsewhere]` (public write-ups of comparable work in other projects) and `[judgment]`.
```

<!-- chapter: Doing a change -->

**What it does.** `landing-bitwarden-changes` gives an agent ten decisions in order, from "who owns the files I will touch" to "what to watch the day after merge". It comes with a small script, `shape.py`, that reads a diff or a list of planned files and reports size, owning teams and a few warning signs.

**What it weighs.** The owners of each file under CODEOWNERS (the file that says which team must approve a change to which path). Size after leaving out generated files. Order across repositories. Whether a feature flag is needed and what it must guarantee. What the description has to say. The automated review, the human review, the first red checks, and the release calendar.

**What it makes possible.**

- **Merging unfinished work safely:** a feature goes in as a series of small pull requests, the first of which changes nothing, behind one flag whose off state is exactly the old behaviour.
- **A change one team can approve alone:** the cut follows ownership, so nobody waits on a second team for files that are not theirs.
- **A description a reviewer can act on in ten minutes:** why, how it was tested, what is left out, and which files belong to which team.

**The practices that carry the most weight.**

| Practice | Evidence |
| --- | --- |
| One owning team per pull request once it is over about 200 lines | FACT: changes owned only by `@bitwarden/team-platform-dev`, which owns most of the shared layer, merged in 26 hours with 74% in one round. The same team's code changed together with another team's took 161 hours and 33%. The gap holds in each size band from 51 to 1,000 lines. |
| Start from one pull request per repository and split only for a named reason | FACT: 92% of tickets landed as one pull request. Tickets split in two got more total review time, not less (234 hours against 120). The first version of this skill led with size and over-split in the evaluation; the revised one leads with this. |
| Preparation first, alone, with no behaviour change | FACT: in 22 multi-pull-request efforts, the 17 pull requests that only added a scaffold or an interface merged in 22 hours and none drew a change request. The 133 slices of behaviour took 99 hours and 23% drew one. Thirteen efforts opened with preparation. |
| A flag buys a way to turn a mistake off, not speed, and off must be exactly the old behaviour | FACT: flagged pull requests were not faster inside a size band, and the median flag lived 121 days. INFERENCE: the safety is in the off switch. Reverted work was unflagged in 36 of 38 cases, which leans that way but is close to what chance would give (about 33). |
| Say why, how it was tested, what is left out, and give each team a guide | FACT: descriptions rated good by readers who could not see the outcome were approved in one round 45% of the time, weak ones 19% (173 rated). With a per-team guide, change requests fell from 17% to 7%. |
| Verify by running each client, and write down what was run | JUDGMENT, labelled as such: only 8% of descriptions say what was run, too few to measure an effect. FACT: tests in the diff did not separate reverted work from the rest (46% against 52%), and 9 of the 60 reverts in the three repositories broke a build or a CI job. |
| Batch pushes after an approval | FACT: 29% of pull requests had an approval dismissed by a later push, rising to 59% among those that touch three or more teams. Inside a size band a pull request with a dismissal took about three times as long, though long reviews also collect dismissals. |

**Direction of travel.** The skill has a page on where the code is moving: 49 of the last 50 new components use OnPush change detection (Angular re-renders the component only when its inputs change), signal inputs went from 30% to 76% of inputs, logic on vault data and keys is moving into the Rust SDK. New code follows that. INFERENCE: migrating old code belongs in its own pull request, because pull requests that moved code toward the new patterns were approved in one round 26% of the time against 48% for the rest.

**Where practice differs from a written rule.** The skill lists six cases and says which to follow. Two examples. FACT: the contributing docs call flags short-lived; the median lifetime was 121 days, so the skill says to open the removal ticket when the flag is added. FACT: the docs say the author answers each comment and the reviewer resolves the thread; 57% of pull requests with threads merged with one unresolved, so the skill says to answer every thread and not to treat the resolved state as the gate.

**What it does not claim.** Nine plausible ideas were tested and dropped, among them "stacked pull requests land faster", "a flag speeds up review", "splitting reduces total review time" and "a longer description is better". The skill's evidence page lists each with the number that ruled it out.

<!-- chapter: Reviewing -->

**What it does.** `reviewing-bitwarden-changes` sets the order in which a change is read: shape, unstated behaviour change, the flag-off path, other clients and older versions, eight classes of security question, then the lines on the screen, then the automated review. It ends with a table for the verdict and a page of wording.

**What it weighs.** The gap between two lists. FACT: of 840 asks from human reviewers read one by one, the largest groups were correctness of the lines shown (13%), naming (11%), API design (9%) and cleanup (8%). FACT: the stated reasons for 44 reverts were an unintended behaviour change (10), a broken build or CI job (9), landing before the right release (6), and incompatibility with a server, the SDK or older clients (5). INFERENCE: the most useful minutes of a review are spent on the second list.

**What it makes possible.**

- **A review that asks about what is absent:** the caller not updated, the client not built, the data already stored.
- **A scoped approval:** each team approves its own files in words and says what it did not read.
- **Less noise:** the skill says to approve with one line when there is nothing to say. In the evaluation it wrote fewer findings and fewer nitpicks for the same recall, but asked for changes on clean pull requests as often as the baseline did.

**The practices that carry the most weight.**

| Practice | Evidence |
| --- | --- |
| Read for effects outside the diff before reading lines | FACT: the two lists above. In 20 cases a security fix followed a change to the same files whose review had already raised a security point; in none had that review named the defect later fixed. |
| Raise the shape first, in one comment | FACT: pull requests over 500 lines were reverted 2.4 times as often (9 reverts in 495, a small count), and a change across three or more teams took 1.3 times as long as a one-team change of the same size at 201 to 500 lines and 2.8 times at 501 to 1,000. |
| Eight classes where an unanswered question blocks | FACT: 309 security-relevant findings in 213 pull requests were sorted into classes (authorization, keys, trust, cryptography, logging, supply chain, session, compatibility). Half were in files outside the obviously sensitive paths. |
| Read the automated review before writing your own comments, and endorse or dismiss each finding in a reply | FACT: 47% of the review bot's security findings had no visible response. Of 25 it marked critical, 12 were rejected with a reason and 2 were fixed, so its severity labels cannot be taken as given. |
| Approve with open remarks when nothing blocks, and do not invent a remark | FACT: in 112 of 461 merged pull requests read one by one, an approval was given with comments still open, and 55% of reviewed pull requests got an approval as their first review from a person, with no comment thread. |
| Label the weight of every comment | FACT: asks from people were 49% non-blocking, 31% blocking and 20% questions. The contributing docs define the labels. |

**Built on the first skill.** The review skill reads a change for the same things the landing skill tells an author to do: one owner, a stated flag-off behaviour, a description that says what was tested. Its last section turns the same order of reading on your own diff before marking it ready.

**What it leaves out on purpose.** The page on security classes carries no pull request numbers. It describes what to look for, not where something was once missed.

<!-- chapter: Planning -->

**What it does.** `planning-bitwarden-work` gives ten decisions for work that will not fit in three pull requests: take the numbers first, find everyone who will have to move, open with a pull request that does nothing, cut by owner and layer, stop new uses before converting the old ones, prove the risky part early, keep every step shippable and undoable, plan the rollout against the version windows, write the plan where reviewers will meet it, and know the signals to stop and re-plan.

**What it weighs.** Who owns and who consumes the code. The order across `server`, `sdk-internal` and `clients`. The compatibility window (FACT: server and clients must each work with the other up to two major versions older or newer, and a major version ships about monthly). The two releases a destructive database change spans. How long flags really live. What a reader in another team needs from the plan.

**What it makes possible.**

- **A chart of multi-month work where each step can ship and can be undone,** with the release each step rides on.
- **An estimate with a basis:** how long comparable efforts took here.
- **A plan that survives a surprise:** thresholds for when to stop and re-cut.

**The practices that carry the most weight.**

| Practice | Evidence |
| --- | --- |
| The first pull request does nothing | FACT: 13 of 22 efforts opened with a scaffold, an interface, a flag or a benchmark. Four opened with everything at once, and none of those merged as planned within two weeks. |
| Cut by owner and layer, one batch per team, producer before consumer | FACT: per-team mechanical pull requests were approved in one round 32 times in 38. The one migration plan that was abandoned was a 14-deep stack cut per symbol across up to ten teams. The server or SDK part merged first in 13 of 13 cross-repository efforts. |
| Every step shippable and reversible, with the flag's removal planned | FACT: 2 of 271 merged pull requests in the efforts were reverted, neither behind a flag, which is too few to credit the flag. Five of 13 flags were removed inside the year. |
| Plan the rollout against the version windows | FACT: of the 60 reverts in the three repositories, six gave timing as the reason (the change landed before it should have ridden a release) and five were incompatibilities with a server, an SDK or an older client. The rules themselves are Bitwarden's and are linked, not restated. |
| Know the signals to stop and re-plan | FACT: 9 of 15 ticket-based efforts changed their plan part-way, and 19 of 286 pull requests sat ready for more than 14 days. |
| Take the numbers before choosing | JUDGMENT, labelled as such: only one effort in 22 stated a baseline. Recommended on the strength of public migration write-ups from other projects, where the headline claim often did not hold when measured. |

**How long these take (FACT).** Ticket-based efforts: a median of 7 merged pull requests and 37 days from first open to last merge. Flag-based features: 12 pull requests and 130 days. The efforts were chosen by hand and short ones are under-represented.

**What splitting buys (FACT).** Planned two or three part tickets were calmer per piece than one pull request of the same total size: at 201 to 500 lines, 79 hours against 121 and change requests 7% against 20%. Each size band holds 4 to 14 split tickets, so read the direction and not the digits. The sum of review hours over the parts was higher, 234 against 120. INFERENCE: split for safety and for the reviewer, not to save time.

<!-- chapter: Beside Bitwarden's own rules -->

**The short answer.** These skills do not replace or repeat anything Bitwarden has written. They start where the written rules stop.

| Bitwarden's own material | What it covers | What these skills add |
| --- | --- | --- |
| `.claude/CLAUDE.md` and `.claude/rules/` in each repository | How to write the code: patterns, naming, what not to touch | Nothing on these. Follow them. |
| The repositories' own skills for writing code, creating a pull request and reviewing | The steps and the format | When to split, who must approve, what the description must add beyond the template, the order of reading in review |
| Contributing docs: pull requests and code review | Process and etiquette | Counts showing which parts decide outcomes, and six places where practice differs |
| Contributing docs: feature flags, version compatibility, database changes, deprecation | The rules for rollout | A calendar reading of those rules, and how long flags live in practice |
| Architecture decision records | Decisions and intended direction | Which accepted records are visible on `main` today and which are not yet |

**When the two disagree.** Each skill has a table. Where a written rule is a requirement (no force-push after review, answer the review bot), the skill says to follow the written rule even though practice is looser. Where a written rule is a guide (pull request size, flag lifetime), the skill gives the number the history supports.

<!-- chapter: What the evaluations showed -->

**The answer.** One of the three scored above its baseline, one changes volume but not recall, and one does not help on this measure. Each was tested on work held out before any reading: the same agent did the same job with Bitwarden's own rules only (the baseline) and with the skill added, and a judge that was not told which was which scored both against what happened in the public history.

| Skill | Tested on | Baseline | With skill | Reading |
| --- | --- | --- | --- | --- |
| `landing-bitwarden-changes` | 12 held-out tickets: a delivery plan scored against how the work was cut, ordered, flagged, owned and reviewed | 62% | 69% | Ahead, mostly on one thing. The judge preferred the skill's plan in 18 of 24 pairs. Most of the gain (28 of 45 points) is naming the teams that had to review: 83% against 25%. On the four tickets kept out of the revision the margin was four points (63% against 59%). |
| `reviewing-bitwarden-changes` | 26 held-out pull requests: a review scored against what people raised, what the bot raised and the author fixed, and defects named by a later revert or fix | 47% | 45% | Level. Same result with a smaller model as the reviewer (45% against 43%). 8% fewer findings and fewer nitpicks for the same recall. False alarms on clean pull requests unchanged (4 of 10 in both arms). |
| `planning-bitwarden-work` | 7 held-out multi-pull-request efforts: a plan scored the same way as the task set | 58% | 56% | Does not help on this measure. Blind preference 7 of 14. |

**Does the right skill load (FACT).** 25 of 25 cases: 19 requests each loaded the intended skill and no other, and 6 near misses loaded none, in both of two runs.

**Each skill was revised once, from half the items (FACT).** Every set was split in two by a fixed rule. Misses were read on one half only, the skill was revised, and the other half was scored without its outputs being read. For the task set the halves were fixed after the first per-ticket totals had been seen.

- **Task skill:** the first version was level overall (66% against 63%) and worse at slicing (71% against 81%). It cut cohesive changes that merged as one pull request and added flags the work did not need. The revision starts from one pull request and reuses an existing flag. On the unread half the margin was about the same before and after (five points, then four); most of the revision's gain shows on the half it was made from.
- **Review skill:** the revision added two moves (compare with the nearest file that does the same job; walk the states the diff does not show). Recall did not rise.
- **Planning skill:** the revision made the gate against new uses lighter for short migrations and moved the early proof into the producer's repository. On the half it was made from, the order of work improved (67% to 83%) and the skill stayed two points ahead overall (62% against 60%); the unread half stayed behind the baseline (52% against 58% before, 52% against 56% after).

**What to make of it (INFERENCE).** A capable model that already has the project's own rules reviews the lines on screen about as well with or without the review skill, as far as the public record can show. Where a skill adds something the rules do not carry (who owns what, and what that costs), the result moves. The planning result may be a true negative or may reflect that the measure rewards matching history even where history went badly; seven efforts cannot tell these apart.

**Limits of these numbers.** 26, 12 and 7 items, two runs each. One model family wrote the skills, did the work and judged it. Plans and reviews were judged; no code was written or merged. When the same reviews were judged twice, 115 of 124 points (93%) got the same mark. Full tables, every version and the harness are in `skills/evals/`.

<!-- chapter: How it was made, and its limits -->

**How it was made (FACT).**

1. **Counted:** 10,784 pull requests read through GitHub's public API with reviews, threads, timelines and files.
2. **Held out:** about a fifth set aside by a fixed rule before any reading.
3. **Read:** 581 pull requests against a fixed codebook, 40 of them twice by readers working apart; 22 multi-pull-request efforts end to end; 60 reverts (44 in `clients`) matched to what they undid; 1,020 review comments for security findings. The reverts reading and the history of flag definitions cover the whole year, held-out pull requests included. The security reading left them out.
4. **Tested against the written rules:** the rules in the contributing docs that could be counted from public data were counted.
5. **Written:** recommendations labelled with the strength of their evidence, and every idea that failed its test listed as not supported.
6. **Evaluated** on the held-out part.

**Limits.**

- **The public record is partial:** tickets, chat, calls, QA and planning documents are not visible. A review that looks silent may have happened elsewhere.
- **These are associations:** small pull requests may be quick because easy work is small. Known confounders are handled by comparing inside size bands.
- **The readers were language models,** checked against each other (agreement was strong on most codes and weak on three review themes) and spot-checked against the source by a second model. No person re-read their coding.
- **Counts are small in places:** 26 reverts in the counted population (44 in the whole year), 22 efforts. Revert ratios under about 2 are not treated as evidence.
- **It is a snapshot of one year.** Process moves: the share of pull requests with automated review threads ranged from 9% to 57% by month.
- **Mobile repositories were not read.**

<!-- chapter: Judgment calls -->

These choices shaped the skills. Each has a recommendation; change any of them and the skills change with it.

```questions
# Should pull request numbers appear in the skills at all?
default: Yes, only as examples of a pattern done well, and never beside a negative statement.
option: No pull request numbers anywhere
# Should the skills publish the places where practice differs from a written rule?
default: Yes, in neutral wording with the count, and with a clear statement of which one to follow.
option: Leave those tables out
# Should the security classes page carry examples?
default: No. It describes what to look for and gives counts only.
option: Add examples of findings that were raised and fixed
# Should the evaluation answer key be published?
default: No. It says what was wrong with individual pull requests. The list of items and the way to rebuild the key are published.
option: Publish it
# Should projects outside Bitwarden be named where the planning skill cites them?
default: No. The claims are about a pattern, and the label says the evidence is from elsewhere.
option: Name and link each case
# The planning skill did not beat the baseline in its evaluation. Should it be published?
default: Yes, with the result stated beside it, as now. Seven efforts are too few to call it useless, and its content is the evidence either way.
option: Hold it back until it is tested on more efforts
# The review skill finds no more than the baseline. Should it be published?
default: Yes, with the result stated. It is the same recall with fewer findings, and it carries the phrasing and the security classes.
option: Fold its useful parts into the task skill and drop it
```
