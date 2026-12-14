# Sequencing: what goes first, and in what order the rest follows

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

Figures come from 22 multi-pull-request efforts read by hand (286 pull requests, 271 merged) unless another source is named. `evidence.md` says how the efforts were chosen and how each pull request was given a step type.

## The default order

1. **Baseline.** The number to improve and the count of work, with the command. Its own pull request when the measurement needs code (a benchmark, a trace), otherwise the opening of the plan.
2. **Scaffold.** Types, interfaces, the new library or the new build target, used by nothing. Says "nothing uses this yet".
3. **Gate.** The check that stops new uses of the old thing (see the main file, decision 5).
4. **Producer.** The server endpoint, the SDK function, the database column in its tolerant form. Merged and, where it matters, released.
5. **Flag key.** On the server first, default off. Often two lines.
6. **Consumer steps, one owning team each.** Opened together off `main`, each naming the producer pull request and its place in the series.
7. **Turn on.** Remotely for a flag; one small default flip for tooling. Never bundled with a consumer step.
8. **Remove the old path.** Per owning team for large surfaces, one pull request for small ones. For a flag, clients first, the server definition after the version window.
9. **Close out.** Remove the shims and the gate's exception list, update the docs and the decision record, post the final number against the baseline.

Not every effort has every step. An effort with no user-visible switch (a refactor, a library, CI) usually skips 5 and 7: nine of the 15 ticket-based efforts used no flag, and six of those were of that kind.

## What each step type cost

| Step type | Merged | Median lines | Median hours | Change requested |
| --- | --- | --- | --- | --- |
| Scaffold or interface | 17 | 660 | 22 | 0% |
| Flag added | 11 | 2 | 17 | 18% |
| Mechanical migration step, one team | 27 | 110 | 46 | 0% |
| Follow-up fix | 22 | 194 | 22 | 5% |
| Vertical slice (one end-to-end piece of behaviour) | 133 | 424 | 99 | 23% |
| Wire up or enable | 10 | 164 | 92 | 20% |
| Tests or benchmark first | 8 | 313 | 106 | 0% |
| SDK side first | 8 | 315 | 115 | 12% |
| Remove flag or old path | 15 | 355 | 149 | 27% |
| Preparation refactor inside the effort | 5 | 1,642 | 162 | 40% |

- **Reading the table.** `[measured]` The fast, uncontested steps are the ones that add without changing behaviour or swap one thing for another one-for-one. The slow, contested ones switch behaviour on, take the old path out, or reshape existing code on the way.
- **Caveat.** Most vertical slices in the flag-based efforts were labelled by rule (title and phase), not by hand. Rows with fewer than ten pull requests are indications only.
- **What to do with it.** Put the review-heavy steps where reviewers have time, keep them small, and do not attach them to anything else. A preparation refactor that the effort needs is its own early pull request with its own justification, not a rider.

## Choosing the cut

Ask in this order.

1. **Can it be cut by owning team?** For anything mechanical, yes. One team per pull request, plus one first pull request for files no team owns or that every team shares. `[measured]` 32 of 38 such pull requests across four migrations were approved in one round. (The table above types 27 of them as migration steps; the 38 also count the per-team cleanup pull requests of the same migrations.)
2. **Can it be cut by layer?** Producer, then flag, then consumer. `[measured]` 13 of 13 efforts that crossed repositories went in that order.
3. **Can it be cut by surface?** One screen, one client, one command at a time behind the same flag. `[examples]` One flag-based effort changed from one large pull request per platform to small ones per surface and said so in its description.
4. **What is left that cannot be cut?** A step that only makes sense whole (an atomic rename the compiler enforces, a lockfile conversion). Keep it mechanical, generate it with a script that reviewers can re-run, and say which parts are generated.

Cuts that did not work `[examples]`: by symbol across teams (the one abandoned plan); everything at once (four efforts, none merged as planned within two weeks); a deep stack where each child needs its parent (stacked pull requests took 168 hours against 64).

## Batches

- **Shared wiring first.** `[examples]` clients#22368 landed the shared wiring in 8 hours. The per-team pull requests were opened within minutes of each other, each with the same one-sentence description of the series and a promise that the temporary shims would go. Two small pull requests then removed the shims (clients#22578, clients#22579), each in about an hour.
- **Same template, small differences.** `[examples]` A second migration used a before and after table and the phrases "one-for-one attribute swap" and "behaviour does not change" in every adoption pull request, after a scaffold that said nothing used the new traits yet (sdk-internal#1581, 4 hours), and ended with one larger flip (sdk-internal#1758). Twelve of 13 adoption pull requests were approved in one round.
- **Expect one slow team.** `[measured]` Merge time within a batch ranged 8 to 192 hours in one migration and 4 to 409 in another. The batch ends when the slowest owner reviews. Opening everything at once is what lets the others finish; it does not speed up any single pull request (70 against 59 hours).
- **Say who can ignore it.** `[examples]` "Other teams can ignore this pull request" and "these can merge in any order" removed questions before they were asked.

## Many small pull requests against one large

For work of the same total size in `clients`, the parts of a planned split merged faster each than a single pull request did (medians 83 against 120 hours for work over 50 lines), and at 201 to 500 total lines drew a change request about a third as often (7% against 20%). `[measured]` Three limits: each size band holds only 4 to 14 split tickets, so read the direction and not the digits; the total review time summed over the parts was higher (234 against 120 hours, counting overlap twice); and over 1,000 total lines the advantage in rounds and change requests disappears. Splitting buys easier reviews and safer merges, not less total work.

## Cross-repository order in detail

- **Producer first, by days not weeks.** `[measured]` Gaps from the first producer merge to the first client behaviour merge ranged from minutes to 21 days, median 2.7.
- **The consumer names the producer.** `[examples]` "Requires server #N", "Server flag: #N". Every consumer pull request read did this.
- **SDK changes arrive in clients as a version bump** opened by automation. A client pull request that needs a new SDK function waits for the bump that carries it; say so in its description and keep it a draft until then.
- **A breaking SDK change needs every consumer, mobile included.** `[examples]` One SDK change was dropped from an effort because it needed support on another platform first. Prefer adding next to the old and removing later.

## A fast effort, for contrast

One feature effort merged 13 pull requests in 2.4 days at a median of 13.5 hours each. `[examples]` What it did: the server flag first; descriptions that said what was and was not gated; a reviewer-requested refactor moved to named follow-ups instead of being done in place; cherry-picks to the release branch planned from the start. Urgency helped, but the shape is the same as the default order above.
