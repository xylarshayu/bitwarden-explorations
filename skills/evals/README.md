# Evaluations

**Status: read from code, not run.** That status is about Bitwarden's code, none of which was built or run here. The evaluations described below were run; [`results.md`](results.md) has the numbers, the date and the models. Bitwarden's rules and docs in the baseline are at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`; each item's own commits are in `items.json`.

Two questions, two harnesses:

1. **Does the right skill load?** `run.mjs` with `cases/triggers.json`: 25 short requests, 19 that should load one of the three skills and 6 near misses that should load none.
2. **Does the skill change the work for the better?** `outcome.py` with `items.json`: the same agent does the same job twice, once with only Bitwarden's own rules and once with these skills added, and a blind judge scores both against what happened in the project's public history.

## What was held out

Before any pull request was read for the skills, about a fifth of the year was set aside by a fixed rule: pull request number ending in 3, first ticket number ending in 3, five whole multi-pull-request efforts and one flagged feature. The counts from the pull request dataset, the 581 read one by one and the 22 efforts leave them out, and none is cited as an example. Two readings of commit history cover the whole year and so include them in their totals: the reverts with their stated reasons, and the flag definitions. The security reading left them out. The evaluation items come only from the held-out set.

| Kind | Items | What the agent gets | What it is scored against |
| --- | --- | --- | --- |
| `review` | 26 pull requests | The description, and the diff as it stood at the commit the first human reviewer saw, plus the repository at that commit | What human reviewers raised on that version, what the automated reviewer raised that the author then fixed, and, where a later revert or fix names a defect visible in that diff, the defect |
| `task` | 12 tickets | A statement of the work (in `cases/task/`) and the repositories at the commit before the work began | How the work was cut, ordered, flagged and owned when it merged, and the trouble it met in review |
| `planning` | 7 efforts | A statement of the goal (in `cases/planning/`) and the repositories at the starting commit | The same, over the whole effort |

The 7 planning items are four of the five efforts held out whole, the flagged feature, and two efforts held out by the ticket-number rule. The files under `cases/` are prompts given to the agent, not pages of notes, so they carry no status line.

Each task and planning statement was written for this evaluation from the public titles and descriptions of the pull requests that did the work, with the cut, the order, the flag and the owners left out. No ticket was read; ticket keys appear only as labels, as they do in public pull request titles.

The 26 review items were drawn in three groups: 11 pull requests that were later reverted, 10 that drew substantive review, 5 that were approved clean. The clean ones are there to measure false alarms. `items.json` lists them without saying which is which. Four of the 26 change files under a `bitwarden_license/` folder; only their numbers are listed, and no content from that folder is in this repository.

## The two arms

Both arms run the same model through the `claude` CLI in a fresh folder, with no user settings, no network tools and no memory of other runs.

- **`base`:** the folder holds Bitwarden's own agent rules for the three repositories (`.claude/`, `AGENTS.md`, the pull request template) and the contributing docs pages on pull requests, review, feature flags, version compatibility and database changes, all at the pinned commits.
- **`skill`:** the same folder, plus this repository's three skills, plus one sentence in the prompt naming the skill for the job.

Nothing else differs. The output format asked for is minimal and the same in both arms, so the format cannot carry the skill's ideas into the baseline.

**What the agent cannot see.** The pull request number, the merged result, review comments, and any commit later than the one under test. Each run gets a git directory holding exactly one commit. `outcome.py audit` reads every tool call a run made and lists any that tried the network, another item's folder, the shared object store or the home directory. A run may use its own folder, its own git directories and temporary files. The audit reads the first 4,000 characters of each call, so a flagged or cut-off call is settled by reading the run's transcript.

## Revising a skill without fitting it to the test

Every set is split in two by a rule fixed before any miss was read: an item is `dev` if the tens digit of its pull request or ticket number is even, otherwise `test`. That gives 11 and 15 review items, 8 and 4 task items, 3 and 4 planning items. A skill is revised only from misses on the `dev` half. The `test` half is scored and its totals read, but its outputs and misses are not read by whoever edits the skill. `score --split dev` and `score --split test` print each half. `results.md` reports every version that was run, not only the last.

For the task set the rule was fixed after the first totals per item had been seen, but before any output or judge note was read.

Version 3 was not revised from misses at all. It adds pages from new reading, and its one revision was a fact-check of those pages against the code and the public record, written before the first version 3 scores existed.

## Judging

A separate session scores each pair. It sees the two outputs labelled X and Y in an order fixed by a hash of the item and run, never the arm names.

- **Review.** For each point in the answer key the judge marks each review `hit`, `partial` or `miss`. The score is the share of points hit, by type of point. Findings per review, blocking findings and verdicts are counted by a script, per group, so that extra findings on clean pull requests show as a cost.
- **Task and planning.** The judge compares each plan with what happened on seven dimensions: the key decisions (matched, partly, missed, or the opposite was recommended), foreseeing the review friction, the slicing, the order, the flag, the owners, and false starts the plan would have avoided. It also states which plan it would rather have had.

## The answer key

The answer key is not in this repository. It says what was wrong with individual pull requests, and this repository does not attach negative statements to pull requests. It can be rebuilt from the public record. One JSON file per item:

```
review/ground-truth.json   a list of
  { "id": "clients-12345", "stratum": "R1_later_reverted | R2_substantive_review | R3_clean_approval",
    "human_asks": [ { "k": "H1", "what": "...", "substantive": true, "blocking": false, "on_reviewed_version": "yes" } ],
    "bot_findings_fixed": [ { "k": "B1", "what": "..." } ],
    "later_defect": { "what": "...", "visible_in_reviewed_diff": "yes | partly | no", "evidence": "revert or fix pull request" },
    "human_verdict": "approved | changes requested" }

task/<id>.json and planning/<id>.json
  { "id": "...", "statement": "<the text in cases/>",
    "actual": { "prs": [...], "repos_in_order": [...], "flag": "...", "owning_teams_touched": [...],
                "what_was_proved_first": "...", "review_friction": [...], "post_merge_trouble": "...",
                "closed_unmerged_attempts": [...] },
    "key_decisions": [ "..." ] }
```

To rebuild: for each pull request in `items.json`, read its reviews, review threads and timeline through GitHub's public API; keep the asks made on or before `reviewed_sha`; search the commit history for a revert of its merge commit and read the revert's stated reason. For each effort, list the pull requests in `merged`, their order, owners and flags.

## Running it

```sh
python3 outcome.py prepare --work W
python3 outcome.py run   --work W --out O --kind review --runs 2
python3 outcome.py judge --work W --out O --truth T --kind review --runs 2
python3 outcome.py score --out O --truth T --kind review
python3 outcome.py score --out O --truth T --kind review --split test
python3 outcome.py audit --out O
node run.mjs --runs 2
```

`W` is a scratch folder, `O` an output folder, `T` the answer key folder. `prepare` makes read-only calls to public repositories. A full pass is 180 agent runs and 90 judge runs.

## Limits of these evaluations

- **The answer key is the public record, not the truth.** A reviewer who said nothing may have seen nothing or said it elsewhere. Of the 11 reverted items, the revert names a defect that was visible in the reviewed diff fully in four and partly in one. For the rest the review can only be scored against what people raised.
- **Scoring against what human reviewers raised rewards sounding like them.** A skill built from the same project's history may gain here for style. The defect and false-alarm rows are the stronger test.
- **The description is today's.** GitHub does not serve old versions of a pull request description through the API used here, so the description may include edits made after the reviewed commit. Both arms get the same text.
- **Some task statements hint at the answer.** No statement names a flag, but two (PM-40132, PM-41313) state a rollout need that points toward gating, and several name the repositories involved. Both arms get the same text. The statements are in `cases/` to be judged for this.
- **The reverts reading saw the held-out reverts.** The counts of why changes were reverted, which the review skill leans on, include the 11 reverted items in the review set. That favours the skill arm on those items.
- **The author of the skills saw a summary of the review answer key** while finishing the review skill, and removed two phrasings that echoed it. The task and planning answer keys were built by a separate session and were not read while those skills were written; the author saw their format and one task item's entry afterwards, while building this harness. For the revisions, the author then read the answer keys and judge notes of the `dev` halves only.
- **Version 3's reading was not blind to the held-out set.** The reading for the seven pages added in version 3 covered the public history of one planning item, and the first text measured cited one pull request from each of two more items. Those two citations were removed before the second measurement. `results.md` names the items and gives the scores with them left out. Since then, every pull request number cited in a skill page is checked against the hold-out rule and against every answer file.
- **Version 3's new pages are mostly outside what these tests ask for.** The items ask for a review or a plan. Pages about proving, finishing and describing a change are seldom opened in such a run, so the version 3 scores say little about them.
- **One model family** wrote the skills, did the work and judged it. A judge from another family would be a better check.
- **Small numbers.** 26, 12 and 7 items, two runs each. Differences of a few points are noise.
- **Plans are judged, not executed.** Nothing here shows that code written under the skill is better, only that the cut, order and stated risks are closer to what worked.
