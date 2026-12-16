---
name: reviewing-bitwarden-changes
description: How to review a pull request in Bitwarden's public repositories (clients, server, sdk-internal), someone else's or your own before asking for review, drawn from a year of public review history. Gives the order to read in (shape, unstated behaviour change, the flag-off path, other clients and older versions, the password-manager security classes, then tests, direction and naming), what to treat as blocking and what as noise, how comments are labelled and worded in this project, when to approve with comments open, how to treat the review bot's findings, and the classes of change never to approve without an answer. Use when asked to review a diff or pull request in these repositories, to self-review before marking ready, to decide between approve, comment and request changes, or to word review feedback. Builds on landing-bitwarden-changes. Not a replacement for the repositories' own review agents and rules, not for writing the change, and not for other codebases.
license: CC BY 4.0 for text, MIT for scripts (LICENSE and LICENSE-CODE in https://github.com/xylarshayu/bitwarden-explorations)
metadata:
  source: https://github.com/xylarshayu/bitwarden-explorations
---

# Reviewing a change in Bitwarden's repositories

Unofficial. **Status: read from code, not run.** Built from public pull requests and review comments, 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. Nothing here comes from inside the company. `references/evidence.md` says how each number was counted. The two sentences on tests that fail without a fix, added on 16 December 2026, come from a second reading at clients `eba2650246`.

**The idea in one paragraph.** Review comments in this project are mostly about what is on the screen: correctness of the lines shown, naming, API shape, cleanup. What later got reverted was mostly something else: a behaviour change nobody stated, a broken build on a target nobody ran, a change that met an older client or server, a change that landed at the wrong time. In 20 cases a security fix followed a change to the same files whose review had already raised a security point; in none had that review named the defect later fixed. So this skill puts the questions about what is not on the screen first, and the line comments last.

Labels: `[measured]` is a count over the year, or over the 581 pull requests read one by one where the line says sample. `[examples]` is several consistent cases read by hand; a number beside it counts those cases. `[judgment]` has no count behind it.

## Read in this order

### 1. Shape, before any line

Read the description and the file list. If a checkout is at hand, the `shape.py` script in the `landing-bitwarden-changes` skill prints size, owning teams and a few signals: from the root of the checkout, `python3 <skills-folder>/landing-bitwarden-changes/scripts/shape.py --base origin/main`.

- **Say which part you are reviewing.** `[examples]` Reviewers here approve their own team's files ("platform changes look good") and leave the rest to its owner. Do the same, and say what you did not read.
- **Over 500 lines with mixed concerns, or over 200 lines across three teams: raise that first,** before line comments. `[measured]` A change across three or more teams took 1.3 times as long as a one-team change of the same size at 201 to 500 lines and 2.8 times as long at 501 to 1,000. Among changes over 500 lines, mixed concerns were in 24% of the reviews that went badly and 10% of those that went well. Changes over 500 lines are reverted 2.4 times as often (9 reverts in 495, a small count). Ask for the split, or for a per-team guide and a statement of what is mechanical. One comment, not twenty.
- **Check the description against the diff.** `[examples]` Anything in the diff the description does not mention is the first question. Anything the description promises that the diff does not do is the second.

### 2. What changes for existing users that the description does not say

The most common stated reason for a revert (10 of the 60 in the three repositories, reasons read by hand). `[examples]`

- **List every behaviour that differs after this change,** including for code paths the author did not mean to touch. Shared components, base classes, and anything in `libs/common` or `libs/angular` reach every client. `[judgment]`
- **A deletion is a behaviour change.** `[judgment]` Ask what the removed code was for.
- **A refactor that claims no behaviour change gets held to it.** `[judgment]` Any behaviour difference in a rename or move is a blocking question or a separate pull request.

### 3. The flag-off path

- **With the flag off, is behaviour exactly as before?** `[examples]` Check shared code changed for the new path, data migrations that run regardless, defaults in config files, and new required fields.
- **Does anything security-relevant depend on the flag being on?** If so, what protects the data while it is off.
- **Is the flag's removal possible without touching logic?** If turning it on and deleting the off path are not the same thing, say so now.

### 4. Other clients, older versions, existing data

- **Does it build and behave on every client that imports the changed code?** `[examples]` Nine of the 60 reverts in the three repositories broke a build or a CI job. The targets are web, browser extension, desktop and CLI, and a change is rarely run on all four.
- **Older clients against this server, this client against older servers.** `[measured]` Five reverts were incompatibilities. The policy is two major versions either way. A renamed or re-typed field that existing clients or stored data still carry is the classic case, and it is the one class of security finding that was fixed every time it was raised.
- **Is the producer on `main`?** A client change that calls an endpoint or SDK function not yet merged upstream must be dark behind a flag.
- **Is this the right release to land in?** `[examples]` Six of the 60 reverts gave timing as the reason: the change merged before a release cut and should have waited.

### 5. The classes never to wave through

This is a password manager. For each class below, an unanswered question is blocking, whoever raised it, person or bot. If the change touches an endpoint, a permission, key material, an import or export path, a log line, a workflow file or a dependency, read `references/security-classes.md` before writing: it has what to look for in each class, and nine smaller classes.

| Class | The question |
| --- | --- |
| Authorization | Is the check on the server, and does it cover every path to the same data, including the CLI and the API? |
| Keys | Where does key material live, who can receive it, and is it cleared on lock, logout and account switch? |
| Trust | What input or peer is being trusted here, and who controls it? |
| Cryptography | Is new cryptographic logic being added outside the SDK? Does the server gain anything that would let it test guesses about a secret (an oracle)? |
| Logging | Can a secret, key, token or personal data reach a log, an error message or debug output? |
| Supply chain | New dependency, changed workflow, or a pin to something not released? Who approved it? |
| Session | Does lock, reprompt, verification or account switch still gate this, and does the gate fail closed? |
| Compatibility | Does an older client, or data already stored, lose a protection after this change? |

Half of the security findings in the year were in files outside the obviously sensitive paths. `[measured]` Do not let the path decide whether to ask.

### 6. Then the code on the screen

Two moves first, because they find what reading the diff alone does not:

- **Open one neighbour.** `[examples]` Many asks here are "this is not how the code around it does it": a factory where siblings are classes with injected services, an alias import where the folder uses relative ones, an inline check where a helper or guard already exists, a new input without the limits its siblings have. For each new construct, find the nearest file that does the same job and compare before commenting.
- **Walk the states the diff does not show.** `[judgment]` For a change to a screen or a request: while the request is in flight (loading, a second submit), on failure, when empty, and when reopened. For a new input or endpoint: absent, null, oversized, and sent by an older client.

Then the code itself. The shares are of asks from people, in a hand-coded sample of 840 asks. `[measured, hand-coded sample]` The order is the order to check in, not a ranking by share:

- **Correctness** of the lines shown (13% of asks from people).
- **Tests** (6%): do they assert the behaviour the description claims, including the flag-off case, or only that the code runs? For a fix, if the description does not say which assertion fails without it and why, ask, or check it yourself: a compile or setup failure shows nothing. A test that guards behaviour the change keeps is a control, and should pass both ways. `landing-bitwarden-changes/references/proof.md` has what a checkable testing section contains.
- **Direction and placement:** current patterns and existing helpers, and where the code lives. See `landing-bitwarden-changes/references/direction.md`. Ask for a migration to be split out, not added.
- **API design and naming** (9% and 11%). On shared code these are the main asks, and worth being exact about: a name in a shared library is paid for by every team.
- **Leftovers** (8%): dead code, debug output, comments that narrate history or how the change was made.
- **Docs, text, translation, accessibility** (6% and 7%).

### 7. The automated review

- **Read the review bot's threads before writing your own.** `[examples]` Its findings are often real and sometimes wrong. Its severity labels are not reliable: of 25 it marked critical, 12 were rejected with a reason and 2 were fixed.
- **Endorse the real ones, dismiss the wrong ones, in a reply.** `[measured]` A reply from a person is the main way a bot finding gets a decision on record. 47% of its security findings had no visible response.
- **Do not approve over an unanswered bot finding in one of the classes above.** Ask the author for a fix or a one-line reason.

## Decide

| Situation | Verdict |
| --- | --- |
| Nothing blocking remains; you have optional remarks | **Approve**, with the remarks labelled non-blocking. Routine here: in 112 of 461 merged pull requests in the sample, an approval was given with comments still open. |
| Nothing to say | **Approve** with one line saying what you checked. 55% of reviewed pull requests got an approval as their first review from a person, with no comment thread. Do not invent a remark. |
| Something must change before merge | **Request changes.** The written guidance says not to hesitate. It is used for small points too and clears fast. You then owe an exact statement of what would get your approval, and a prompt second look. |
| You reviewed only part, or need an answer first | **Comment**, and say which. |
| Your team's files are fine, another team's are not yours to judge | **Approve, scoped in words:** "Vault changes look good; leaving the platform files to their owners." |
| A push arrives after your approval | Re-read only what changed and re-approve the same day. The dismissal is mechanical, and waiting re-approvals are where multi-team changes lose days. |

## Word it the way this project does

- **Label the weight of every comment.** The contributing docs define emoji labels, and reviewers use them: question, nitpick, concern that must be addressed, suggestion, future work, praise. Some use word prefixes instead ("nit:", "suggestion:", "question:", "(non-blocking)"). Either is fine; unlabelled is not.
- **Ask when you do not know; say when you do.** About a quarter of sampled review sentences are questions. A real question invites the reason. A directive dressed as a question wastes a round.
- **Give the reason and the pointer:** the rule, the doc, the decision record, or the existing helper to use.
- **"We", not "you".** The code is shared.
- **Praise something specific when it is earned.** In the sample, praise went to design and abstraction, tests, and thoroughness.
- **One comment per issue.** If the same thing recurs, comment once and say "and in the other N places".

`references/phrasing.md` has the label table and model comments.

## Reviewing your own change

Before marking a pull request ready, run sections 1 to 6 on your own diff as if it were someone else's, then write what you found into the description: the per-team guide, what was tested, what is left out. Notes left on your own diff did not go with easier reviews: over 200 lines, pull requests whose author opened threads on their own diff were approved in one round 33% of the time, against 38% without (126 and 800 pull requests in `clients`). `[measured]` If you leave them, address each to a named team about a specific file. `[judgment]`

## Judgment the numbers do not replace

- **The most useful review comment is usually about something absent:** the caller not updated, the client not built, the old data not considered. Look for what is missing before what is wrong.
- **Calibrate to the change.** Most pull requests here are small and fine. A reviewer who always finds something teaches authors to ignore reviews.
- **A fast approval is a claim.** If you approve in ten minutes, say what you relied on: the author's statement that files are unchanged, the tests, the flag.

For the general method of separating fact from inference and having claims checked by someone else, see the `engineering-judgement` skill (https://github.com/xylarshayu/engineering-judgement).
