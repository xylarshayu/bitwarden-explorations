# Feature flags: when, how, and how they end

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

The rules for defining and reading a flag are in Bitwarden's contributing docs ([feature flags](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/feature-flags.md), [version compatibility](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/version-compatibility.md)). This page adds what the flag history shows about using them well. Counts come from the flag definition files' git history in `clients` and `server`; figures before 2025 are lower bounds.

## What a flag is for here

- **Risk, not speed.** Flagged pull requests are larger (median 428 lines) and are not faster than unflagged ones of the same size. `[measured]` What a flag gives is a way to turn a mistake off without a revert. `[judgment]` The revert counts lean that way and do not prove it: of 38 reverts in `clients` whose content could be identified, 36 were of unflagged work, where about 33 would be expected from the share of work that carries no flag.
- **Merging unfinished work.** A feature behind a flag that is off can land in pieces over weeks. The largest effort in the window put 81 pull requests behind one flag over five months. `[measured]`
- **Old servers.** A self-hosted server reports every flag as off, so a flagged client feature stays dark until the server has it.
- **A second chance.** Two features that merged without a flag were reverted and then landed again behind a new one. `[examples]`

## The lifecycle, with what the history shows at each step

| Step | Do | History |
| --- | --- | --- |
| Add | Add the key to the server first, then to clients. Default off. | Server first for 79 of 128 flags, same day for 33, client first for 16. Median lead 15 days when the server leads. 126 of 128 defaults were off. |
| Build | Every pull request in the feature reads the same flag. The first one can be scaffolding only. | 52% of flags appear in only the pull request that adds them. 14% carry five or more. |
| Turn on | Remotely. Do not change the default in code. | No default changed after it was added, in 128 flags. |
| Remove | Remove the checks from clients first. Remove the server definition later, per the version window. | Clients removed first in 68 of 69 cases. 90% of client removals are one pull request, median 237 lines. |

## Flag-off must be the old behaviour

This is the property reviewers test and the one that fails.

- **State it.** One line in the description: "With the flag off, X behaves as before because Y."
- **Run it.** Start the client with the flag off and walk the affected screen. Then on.
- **Watch the edges.** Places where the off path breaks in practice `[examples]`: a default flipped in a local config file and committed; a shared component changed for the new path that the old path also uses; a migration of stored data that runs regardless of the flag; a new required field in a request that older servers reject.
- **Sensitive data with the flag off.** If the flag gates protection (encryption of a field, a new check), decide whether the data is protected with the flag off and say so.

## Not everything needs one

No flag for: a fix that restores intended behaviour, a refactor with no behaviour change, tests, docs, build and tooling. The written rule says to flag new work, and the history follows it per feature: most single pull requests carry no flag. When you leave one out on purpose, say why in one line (server#8521).

## Plan the end at the start

- **Lifetime.** Median 121 days in `clients`, 193 in `server`. Of 65 flags alive in `clients` at the end of the window, 44 were older than 90 days. `[measured]`
- **The gap.** Removal starts a median 98 days after the last feature pull request. `[measured]` Nothing in the process forces it, so open the removal ticket when the flag is added and link it from the first pull request.
- **Removal is real work.** In the multi-pull-request efforts read by hand, flag removals took 149 hours and 27% drew a change request, more than the feature slices. `[measured]`, over 22 efforts.
- **Removal equals turning it on.** The removal diff should delete the off path and nothing else. Reviewers check that nothing new rides along, and that no dead code is left that tools miss (unused translations, styles, test fixtures). `[examples]`
- **Remove per owning area.** A flag that spans teams comes out as one pull request per area (clients#25246, clients#25171, clients#25444, clients#25228, clients#25201, clients#25166).

## The version windows, in one place

From the version compatibility page linked above. Check it before any change to what crosses the wire or is stored.

- **Server and clients each support two major versions either side.** A major version ships about monthly.
- **Remove old behaviour three major versions after the last release that needs it.** That includes the server definition of a flag: three major versions after the last client release that checked it.
- **A new stored data format doubles the window.** Turn the flag on two major versions after the first client that can read it; remove the client check four after.
- **Clients ignore what they do not recognise.** Unknown response properties and enum values must not fail.

The window rules are too recent in their current form to measure against removals, so there is no evidence on this yet.

## Differences between the written rules and practice

| Written | History | Follow |
| --- | --- | --- |
| Flags must be short-lived | Median 121 days | Plan removal at the start, expect a quarter |
| Teams keep flags in their own collection in the definition file | 38 flags were added to the shared collection after that rule | The written rule for new flags |
| Flag new work | Followed per feature, not per pull request | Per feature |
