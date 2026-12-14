# How review comments are worded here

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

From 782 reviewer sentences recorded while reading 581 pull requests, plus the contributing docs' own guidance ([code review](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/code-review.md)). The model comments below are written for this page in the house style. They are not quotations.

## Labels

The contributing docs define these, and they are in real use. Of the 782 sampled sentences, about a quarter opened with one.

| Label | Meaning (from the docs) | Seen in sample | Blocks merge? |
| --- | --- | --- | --- |
| ❓ `:question:` | Question | 54 | Until answered |
| ⛏ `:pick:` | Minor nitpick | 37 | No |
| ⚠️ `:warning:` / ❌ `:x:` | Significant concern that should be addressed | 38 | Yes |
| 🎨 `:art:` | Suggestion or improvement | 24 | No |
| 👍 `:+1:` | Excellent work | 20 | No |
| 🤔 `:thinking:` / 💭 `:thought_balloon:` | Open for discussion | 10 | No |
| ♻️ `:recycle:` / 🌱 `:seedling:` | Future work or technical debt | 9 | No |
| 📝 `:memo:` / ℹ️ `:information_source:` | Note | 2 | No |

Word prefixes are also common (55 of 782): `nit:`, `suggestion:`, `question:`, `issue:`, `thought:`, and `(non-blocking)` or `(optional)` after any of them. The review bot uses `CRITICAL`, `IMPORTANT`, `SUGGESTED`, `DEBT` and `QUESTION`.

Use one scheme per review. What matters is that the author can tell from the first word whether the comment blocks.

## What the sentences look like

| Feature | Share of sampled sentences |
| --- | --- |
| Contains a question | 23% |
| Uses "we" or "our" | 21% |
| Thanks or praises | 16% |
| States a personal view ("I think", "I'd") | 7% |
| Says "please" | 5% |
| Uses "must" or "need to" | 3% |
| Points to a follow-up or ticket | 3% |

Short, direct, collegial. Imperatives are rare and reserved for rules ("X should be on its own line" in SQL review). Most asks are a question or a "we should".

## Model comments

**A blocking concern, with the reason and the way out**

> ⚠️ With the flag off this still runs the new migration, so existing installs would get the new key format before any client can read it. Can the migration check the flag, or move to the pull request that turns it on?

**A question that is a real question**

> ❓ Has this response field been on the server for three major versions? If not, older self-hosted servers will not send it and this reads as `undefined`.

**A placement ask on shared code**

> ⚠️ This is only called from the desktop main process, so it should live in the desktop app, not in `libs/common`. We try to keep shared libraries to what a second client needs.

**A direction ask, small**

> ⛏ New templates use `@if` here instead of `*ngIf`.

**A direction ask, large, steering to a split**

> 🎨 Converting this component to OnPush is welcome, but it roughly doubles the diff and changes how every input updates. Could it be its own pull request after this one? Happy to review it right away.

**Pointing to an existing helper**

> 🎨 We have a derive for this on the client struct, so the manual implementation can go.

**Asking for the test the description implies**

> ❓ The description says behaviour is unchanged with the flag off. Is there a test that runs this path with the flag off? I could not find one.

**A scoped approval**

> Platform changes look good. I have not reviewed the vault component changes; leaving those to their owners.

**An approval with remarks open**

> Looks good. Two optional notes inline, both ⛏, neither needs another round.

**An approval that says what it relied on**

> Approving on the basis that the files under `legacy/` are moved unchanged, as the description says. I read the three new files line by line.

**Changes requested, with the exit stated**

> One thing to sort out before this merges: the permission check is in the component, so the CLI and API skip it. Moving it into the command handler would get my approval. The rest are small and optional.

**Endorsing a bot finding**

> The bot's note on the cache not being cleared on account switch looks right to me. Could you either clear it in the logout handler or explain why it is safe?

**Dismissing a bot finding, so the record shows a decision**

> The bot's point about the header value does not apply: that value is generated in this crate and never read from the wire. Fine as is.

**Raising shape before lines**

> Before I go line by line: this touches three teams' code and is about 900 lines. Could the shared interface change come first on its own? It has no behaviour change and we could approve it today. If it has to stay together, a note on which files each team should read would help.

**Declining a contribution kindly**

> Thank you for this. We cannot take it as it stands: exposing whether a match exists would let a compromised page learn which sites a user has credentials for. If there is a way to get the same result without that signal, we would be glad to look again.

## What authors are asked to cut

Recurring asks that are cheap to check before posting a review or opening a pull request:

- **Comments that narrate history** ("previously this did X") or explain how the change was produced.
- **Comments on self-explanatory methods.**
- **Unused code kept "for later".**
- **Edits to locale files other than English.**
- **New code in a shared library that only one client uses.**
- **A second pattern where a house pattern exists** (a hand-rolled helper beside an existing one).

## Tone toward newer authors

The docs ask reviewers to consider the author's experience: more background and concrete suggestions for someone new to the codebase, more general guidance for someone experienced. In the year's data, pull requests from authors on their first five pull requests in the repository were approved in one round at least as often as others (71% against 60%).
