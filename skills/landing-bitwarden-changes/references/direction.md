# Where the code is going, and what to do about it in a pull request

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

Measured by counting patterns on `main` at the first of each month from November 2025 to December 2026 in `clients`, `sdk-internal` and `server` (heads of 11 December 2026: clients [707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84), sdk-internal [3bc960095e](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481), server [98d3ed2bdc](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890)). Counts come from text search, so they are close, not exact. The repositories' own rules files and skills say how to write each pattern; this page says which way to lean when the old and new both exist.

## Rule of thumb

- **New code:** use the pattern the count is moving toward.
- **Code you are changing anyway:** convert the part you touch if it is a few lines. Otherwise leave it and open a separate pull request.
- **Never fold a migration into a feature.** Three change-detection refactors over 1,500 lines were reverted in the year, and pull requests that moved code toward new patterns were approved in one round less often (26% against 48% in a hand-coded sample) because they are bigger and touch shared code.

## Clients

| Decision | Lean toward | Evidence over the window |
| --- | --- | --- |
| New Angular component | OnPush change detection, `input()` / `output()` signals, `@if` / `@for`, `inject()` | OnPush components 17 to 562. 49 of the last 50 new components are OnPush. Signal inputs 30% to 76% of inputs. Built-in control flow 11% to 80% of templates. |
| New file | No `@ts-strict-ignore` | Files with it 1,030 to 751. None of the last 50 new components added it. |
| Enum-like type | A const object plus a type | Hand-written enums 125 to 92; the lint rule is an error. |
| Logic on vault data, keys, crypto, sends | The Rust SDK, called through the SDK service | Files importing the SDK 92 to 282. 37 crates added. SDK migrations removed a net 47,695 lines of TypeScript. |
| Persisted state | The state provider with a user key definition, plus a migration when a key moves | 134 user key definitions and rising. 13 calls to the legacy state service remain. |
| Where a new file lives | A feature library, as narrow as possible | Feature libraries grew 3.7 times faster than `libs/common`. |
| Styling | Tailwind classes with the `tw-` prefix and the component library | Bootstrap classes in templates are at zero. |
| Text | The `i18n` pipe, English locale file only | 6,132 uses and rising. |
| Unit tests | Jest | 63 configurations, no other runner on `main`. |
| End-to-end tests | Playwright under `e2e/`, seeded through the seeder API | 0 to 90 files since October 2026. |
| Desktop native code and inter-process calls | Rust | The native module doubled to 190 files. |

Do not build on (each is marked deprecated in the code; 158 deprecated symbols in total, 75 marked in the window): the general `ApiService` (add a feature-scoped API service), `EncString` and `encryptString` (use the SDK types), `Utils.newGuid`, `PlatformUtilsService.showToast` (use the toast service), `BroadcasterService`.

## Server

| Decision | Lean toward | Evidence |
| --- | --- | --- |
| New endpoint | A minimal API in a feature library, with one method to add its services and one to map its endpoints | Endpoint maps 6 to 83. 14 feature libraries created since July 2026. |
| Service registration | `TryAdd*` overloads | Share 11% to 22%. |
| New caching | The fusion cache abstraction | Started; the older distributed cache interface is still growing too. |
| New file | No `#nullable disable` | 768 to 685, slowly. |
| SQL | The SQL style guide, both database tracks, idempotent migrations | Enforced in review: reviewers cite the guide line by line. |

## Accepted decision records the code has not followed yet

Bitwarden's architecture decision records are in the contributing docs. For these five, accepted status and `main` disagree at the commits above. In a pull request, follow what the code does, and say so if a reviewer cites the record.

| Record | Says | `main` shows | In a pull request |
| --- | --- | --- | --- |
| 0005, API service refactor | Stop adding to the general API service | Call sites up 39% (1,575 to 2,190) | New calls go in a feature-scoped service. Do not move existing ones in passing. |
| 0027, localization | Move to `@angular/localize` | No uses. The `i18n` pipe is up 55%. | Keep the `i18n` pipe. |
| 0030, package manager | Adopt pnpm | None of four repositories has moved | Use npm and the existing lock file. |
| 0032, server core project | Break up the core project | Core grew 41% while 14 libraries were created | New features go in a library. Expect neighbours still in core. |
| 0037, restricted dependencies | A ratchet: record every existing use of deprecated code and reject new ones | Accepted in September 2026. The analyzer it chooses for `server` is not on `main` | No shared tool to plug into yet. A migration still needs its own check against new uses. |

This is a statement about the code at those commits, not about the decisions. Work on any of them may be in progress where this reading cannot see it.

## What could not be established

- **Intent.** Counts show direction, not the reason or the schedule.
- **Exact call-site counts.** Text search cannot resolve types.
- **Mobile.** The mobile repositories were not read.
