# Evaluation results

**Status: read from code, not run.** That status is about Bitwarden's code, read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e` and contributing-docs `07fbe909cc` and never built or run here. The evaluation was run: the numbers below are what the harness in this folder produced on 14 December 2026. They measure plans and reviews written by an agent, not work done in the repositories.

## The answer

- **The task skill scores above the baseline, mostly on one thing.** With it, a plan scored 69% against what actually merged; without it, 62%. A blind judge preferred the plan written with the skill in 18 of 24 pairs. Most of the gain is one thing: the plan names the teams that will have to review (83% against 25%, which is 28 of the 45 points gained). Without that dimension the score is 68% against 65%. The first version was level overall and worse at slicing. The revision was made from eight of the twelve tickets; on the other four the margin is four points (63% against 59%).
- **The review skill does not find more.** Across two versions of the skill and two reviewer models, it was within two points of the baseline on full hits, either way, and between level and four points ahead when partial hits count for half, which is inside the noise for 86 points. It writes about 8% fewer findings and fewer nitpicks for the same recall. It did not reduce false alarms.
- **The planning skill does not help on this measure.** 56% with it, 58% without, and level on blind preference (7 of 14). One revision did not change that.
- **The right skill loads.** 25 of 25 trigger cases passed.

The sets are small (26 pull requests, 12 tickets, 7 efforts, two runs each) and the same model family wrote the skills, did the work and judged it. Differences of a few points mean nothing. The limits are at the end and in `README.md`.

## How to read the tables

- **Baseline:** the agent has Bitwarden's own agent rules and contributing docs, at pinned commits.
- **With skill:** the same, plus the skills in this repository.
- **Model:** `claude-opus-5-5` did the work in both arms and judged, unless a row says otherwise. Two runs per item per arm.
- **Dev and test:** each set was split by a fixed rule. A skill was revised only from misses read on the dev half. The test half was scored but not read.
- **Hits:** a point is a full hit, a partial hit or a miss. "Partial at half" counts a partial hit as half. Minor asks are small points a human reviewer raised, such as a name or a wording; they are reported in their own row and left out of the totals.
- **Versions:** version 1 is each skill as first written. Version 2 is after one revision. Baseline outputs were reused between versions and judged again by a fresh judge, so the baseline total moves by a point or two between versions, and single dimensions by more (naming the owners in the task set: 31%, then 25%). That movement is the judge's noise.

## Does the right skill load

25 short requests, 2 runs each, `claude-sonnet-5-5`, with all three skills installed.

| Cases | Expected | Result |
| --- | --- | --- |
| 19 requests that should load one skill | That skill and no other | 19 of 19, in both runs |
| 6 near misses (other projects, unrelated work on these repositories) | No skill | 6 of 6, in both runs |

## Reviewing

26 held-out pull requests. Each review was scored against points from the public record: what human reviewers raised on the same version, what the automated reviewer raised that the author then fixed, and, where a later revert or fix named a defect visible in that diff, the defect. A point is a hit, a partial hit or a miss.

**Recall, all points except minor asks (86 scored points across two runs).**

| Run | Baseline, full hits | With skill, full hits | Baseline, partial at half | With skill, partial at half |
| --- | --- | --- | --- | --- |
| Version 1 | 48% (41/86) | 49% (42/86) | 55% | 59% |
| Version 2 | 47% (40/86) | 45% (39/86) | 53% | 56% |
| Version 2, `claude-sonnet-5-5` as the reviewer | 45% (39/86) | 43% (37/86) | 53% | 53% |

**By type of point, version 2.**

| Type of point | Scored points | Baseline, full hits | With skill, full hits |
| --- | --- | --- | --- |
| Defect named by a later revert or fix | 10 | 60% (6) | 50% (5) |
| Substantive ask by a human reviewer | 50 | 38% (19) | 38% (19) |
| Automated finding the author fixed | 26 | 58% (15) | 58% (15) |
| Minor ask by a human reviewer | 38 | 26% (10) | 39% (15) |

With partial hits at half, the later-defect row is 70% against 75%. With the smaller model as reviewer it is 7 of 10 against 8 of 10.

**Volume and verdicts, version 2 (52 reviews per arm).**

| Measure | Baseline | With skill |
| --- | --- | --- |
| Findings per review | 6.7 | 6.2 |
| Nitpicks per review | 1.8 | 1.4 |
| Request for changes on the 10 reviews of pull requests that people approved clean | 4 | 4 |

**Dev and test halves, version 2, all points except minor asks.**

| Half | Items | Baseline | With skill |
| --- | --- | --- | --- |
| Dev (read, used for the revision) | 11 | 42% (20/48) | 42% (20/48) |
| Test (not read) | 15 | 53% (20/38) | 50% (19/38) |

**What the revision was.** After version 1, the misses on the dev half were mostly of two kinds: the code did not follow how its neighbours do the same job, and a state the diff does not show (a request in flight, a second submit) was not considered. Two moves were added to the skill for these. Recall did not rise.

**What this says (INFERENCE).** A capable model with the project's own rules already reviews the lines on screen about as well as it is going to, as measured against what people said. The skill's order of work (shape first, then behaviour, then the code) does not surface more of those points. What it changes is restraint: fewer findings, fewer nitpicks. Whether its findings are better aimed at what later breaks cannot be told from ten points (five defects, two runs each).

**The judge repeats itself.** The baseline reviews were judged twice by separate sessions. The mark was the same for 115 of 124 points (93%).

## Doing a change

12 held-out tickets. The agent wrote a delivery plan from a statement of the work and the repositories at the commit before the work began. A blind judge compared each plan with what happened: how the work was cut, ordered, flagged and owned when it merged, and the trouble it met in review. Scores are points earned out of points possible.

| Dimension | Version 1, baseline | Version 1, with skill | Version 2, baseline | Version 2, with skill |
| --- | --- | --- | --- | --- |
| Names the teams that had to review | 31% | 81% | 25% | 83% |
| Foresees the review friction | 46% | 52% | 45% | 54% |
| Same decision on a flag | 88% | 83% | 83% | 90% |
| Same cut into pull requests | 81% | 71% | 77% | 81% |
| Same order | 88% | 83% | 83% | 79% |
| Matches the key decisions | 66% | 64% | 67% | 68% |
| Would have avoided the false starts | 67% | 67% | 62% | 62% |
| All dimensions | 63% (373/592) | 66% (390/592) | 62% (367/594) | 69% (412/594) |
| Blind preference, of 24 pairs | 12 | 12 | 6 | 18 |

The points possible differ by two between versions because the judge listed one more friction point for one ticket the second time.

**Dev and test halves, all dimensions.**

| Half | Tickets | Version 1, baseline | Version 1, with skill | Version 2, baseline | Version 2, with skill |
| --- | --- | --- | --- | --- | --- |
| Dev (read, used for the revision) | 8 | 65% | 66% | 63% | 73% |
| Test (not read) | 4 | 60% | 65% | 59% | 63% |

Blind preference on the test half went from 3 of 8 to 6 of 8.

**What the revision was.** Version 1 cut cohesive changes into several pull requests where the work merged as one, and added a new flag with a server pull request where the work rode a flag that already existed or needed none. It had the numbers that argue against this in a reference file (92% of tickets are one pull request) but led with "aim for 200 lines". Version 2 starts from one pull request per repository and splits for a named reason, reads an existing flag before adding one, and puts the design before the count of owners.

**Where the skill still does not help.**

- **Order.** Slightly lower with the skill in both versions (one or two points of 24).
- **Opposite choices.** On key decisions the skill's plans chose the opposite of what happened 17 times, the baseline's 13.
- **The unread half.** The overall margin there is about the same before and after the revision (five points, then four). Most of the revision's gain shows on the half it was made from.

## Planning long work

7 held-out efforts, same method as the task set, over the whole effort.

| Dimension | Version 1, baseline | Version 1, with skill | Version 2, baseline | Version 2, with skill |
| --- | --- | --- | --- | --- |
| Names the teams that had to review | 82% | 86% | 79% | 86% |
| Same cut into pull requests | 71% | 75% | 71% | 71% |
| Same order | 82% | 64% | 75% | 71% |
| Same decision on a flag | 79% | 71% | 79% | 71% |
| Matches the key decisions | 60% | 59% | 59% | 57% |
| Foresees the review friction | 38% | 36% | 36% | 34% |
| Would have avoided the false starts | 71% | 71% | 71% | 67% |
| All dimensions | 59% (252/424) | 57% (243/424) | 58% (245/424) | 56% (238/424) |
| Blind preference, of 14 pairs | 6 | 8 | 7 | 7 |

**Dev and test halves, all dimensions.**

| Half | Efforts | Version 1, baseline | Version 1, with skill | Version 2, baseline | Version 2, with skill | Blind preference for the skill, version 1 then 2 |
| --- | --- | --- | --- | --- | --- | --- |
| Dev (read, used for the revision) | 3 | 61% | 64% | 60% | 62% | 4 of 6, then 5 of 6 |
| Test (not read) | 4 | 58% | 52% | 56% | 52% | 4 of 8, then 2 of 8 |

**What the revision was.** On the dev half, version 1 built a heavy gate against new uses for a migration that in practice landed a warning, merged as one batch within days and became an error at the end; and it proved a doubtful protocol through a consumer change where the work proved it with tests in the producer first. Version 2 matches the gate to how long the drain will take and puts the proof in the producer's repository. Order recovered on the dev half (67% to 83%) and nothing moved on the test half.

**What this says.** FACT: on seven efforts, plans written with the planning skill are no closer to what happened than plans written without it, and on the unread half they are a little further. INFERENCE: with this few items the result cannot separate "the skill does not help" from "the measure rewards matching history, and the skill sometimes argues for a different course than the one taken". The baseline already names owners well at this scale (79%), which is where the task skill made its gain. The skill was not revised a second time, because three dev efforts are too few to revise from without fitting them.

## What the runs could and could not see

`outcome.py audit` read every tool call of every run. No run reached for the network, another item's folder, the shared object store or the home directory. The calls it flagged were read by hand; each used the run's own folders by another spelling of the path, or a temporary file the run made and removed.

Five planning runs in the skill arm had started before the task skill was revised. They were set aside and run again, so that every planning run saw the same set of skills.

## Limits

- **Small sets, two runs.** 26, 12 and 7 items. The task result rests on 12 tickets and mostly on one dimension.
- **The answer is "what happened", not "what was best".** A plan that differs from history loses points even where history went badly. The false-starts row is the only one that asks whether the plan would have done better, and the skill did not raise it (62% against 62% for tasks, 67% against 71% for plans).
- **Reviews are scored against what people said.** Silence in the record is not absence of a problem. Only 10 scored points are defects named by a later revert or fix (five defects, two runs each).
- **One model family** wrote the skills, did the work and judged it.
- **Plans, not code.** Nothing here shows that code written under a skill is better.
- **The task revision was made by someone who had seen per-ticket totals for the whole set** before fixing the split, though no output or judge note outside the dev half.
- **No statement names a flag, but two hint at gating.** PM-40132 asks for "the same rollout behaviour" as commands that already switched, and PM-41313 says the feature "must not appear" before the rest is ready. One task is about flags as its subject. Several statements name the repositories involved, which gives both arms the cross-repository shape.
- **The review skill may have had an advantage.** The reading of why changes were reverted covered the whole year, so its counts include the 11 reverted items in the review set. It did not show in the scores.

## Cost

About 265 US dollars of model use for everything above: 429 agent runs and 232 judge runs, including the reruns.
