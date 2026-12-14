# Rollout: clients and servers that update at different speeds

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

The rules on this page are Bitwarden's own, from the public contributing docs at commit `07fbe909cc`: [version compatibility](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/version-compatibility.md), [feature flags](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/feature-flags.md), [evolutionary database design](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/database-migrations/edd.mdx) and [API deprecation](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/server/apis/deprecation.md). Read those for the detail and the exact wording. This page turns them into planning steps and adds what the history shows. How a change physically ships is described in [how a change ships](https://github.com/xylarshayu/bitwarden-explorations/blob/main/architecture/1-5-how-a-change-ships.md).

## Who is running what

| Part | Updates | Consequence for a plan |
| --- | --- | --- |
| Cloud server | First; always on the latest version | Sees every client version in its window at once |
| Web app | Deployed alongside the server, cloud and self-hosted | Not counted among the clients that can lag a server change |
| Browser extension, desktop, CLI | Through stores and package managers, days to weeks later, and only when the user updates | Old versions keep calling the new server |
| Mobile apps | Separate repositories and store review | Consume the same server and SDK; not visible in this skill's data, so ask |
| Self-hosted server | On the operator's schedule | Can be two major versions behind its users' clients, and reports every flag as off |
| SDK | As a version bump in each consumer | A change exists for a client only after that client's bump merges |

## The windows as a calendar

A major version ships about monthly. Call the release that first contains your change N.

| Change | Earliest | Why |
| --- | --- | --- |
| Server adds an endpoint or optional field | N | Additive. Old clients ignore it. |
| Client starts using it | N, behind a flag that the server controls | Servers back to N-2 do not have it; a self-hosted server leaves the flag off |
| Client stops supporting servers without it | N+3 | Two-version window plus one |
| Server removes an endpoint or field old clients used | Three major versions after the last client release that used it | Count per client, take the latest |
| Clients start writing a new stored or transmitted format | N+2, where N is the first release that can read it | Every client in the window must be able to read it first |
| Clients drop the reading path for the old format | N+4 | The doubled window. `[judgment]` And only once existing data has been rewritten or can still be read some other way. |
| Server removes a flag definition | Three major versions after the last client release that checked it | Old clients still ask for it |

- **Work from release tags, not from the calendar.** `[written]` The docs are explicit that the tag is the source of truth for which release contains a change. A merge the day after a release branch is cut is in the next version, a month later.
- **A skipped version stretches the calendar.** `[written]` The window counts versions that shipped.
- **Unknown values must not break a client.** `[written]` New response properties and new enum values have to be ignored safely by clients that do not know them. Plan the tolerant reader before the new writer.

## Database changes

`[written]` The schema must always work with the previous server release, so that deploys have no downtime and a bad release can be rolled back.

| Phase | Ships with | Does |
| --- | --- | --- |
| Initial migration | Release N | Adds the new shape next to the old, nullable or defaulted, with stored procedures that accept both. Fast, no heavy work. |
| Transition migration | Between N and N+1, in the background | Moves data in batches. No schema change. |
| Final migration | Release N+1 | Removes what only release N-1 needed. |

So a rename, a split or a new required column takes at least two releases, and the plan should name which release each migration rides on. Every migration must be safe to run more than once.

## Flags in a rollout

- **Server first, default off, never flipped in code.** `[measured]` The server had the key first or the same day in 112 of 128 flags; 126 of 128 defaults were off; none changed later.
- **Turning on is remote and per environment.** It is not a pull request, so it leaves no trace in the repository. Record the date in the tracking ticket, because the removal clock starts there.
- **Removal is the release to self-hosted users.** `[written]` Their servers never turn a flag on. A feature that sits behind a flag for two quarters has not reached them for two quarters.
- **Order of removal.** `[measured]` Clients removed their checks first in 68 of 69 cases; the server definition follows after the window.
- **Median life.** `[measured]` 121 days in `clients`, 193 in `server`.

## Public API changes

`[written]` A deprecated endpoint is marked in the OpenAPI document, names its replacement, and carries `Deprecation` and `Sunset` headers. The sunset date must be real and must not pass without removal or a published extension. If the plan removes or changes an API that others call, the deprecation notice is a step with a date, and the removal is a later step.

## What to check, by kind of change

| Kind | Check before promising a date |
| --- | --- |
| New feature behind a flag | Flag-off equals old behaviour on every client; server key first; removal owner and target release |
| Change to stored or transmitted data | Reader in N, writer in N+2; what an N-2 client does with the new data; what happens to existing data; export, import and sync paths |
| Server API change | Every client that calls it, mobile included; the last release of each that needs the old shape |
| Database change | Which phase rides on which release; rollback to the previous release still works |
| SDK change | Additive or breaking; which consumers must move together; the version bump that carries it |
| Build, packaging or dependency change | Every artifact that ships: store bundles, installers, the CLI package, container images, the second build; signing; a source build that must reproduce; cache keys in workflows |
| Removal of anything | The window; a search of all consumers; a way to detect a caller you missed |

## Release timing

- **Do not land a behaviour switch just before a release branch is cut.** `[examples]` Six of the 60 reverts in the year gave timing as the reason: the change merged before a cut and should have waited.
- **A fix for a release branch is a small new pull request.** `[measured]` Median 38 lines. If a step of the plan may need a hotfix, keep it small enough to pick across.
- **Leave time between turning on and removing.** `[measured]` In the efforts read, removal came 7 to 162 days after the last behaviour change. The short ones were small surfaces with one owner.
