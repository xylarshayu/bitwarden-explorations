---
title: The clients repository and its libraries
objective: What is in the clients repository, how much of it is plain TypeScript, Angular or Rust, and how the same service classes are put together differently in each app.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.1. [Back to the map of the clients](2-0-clients-map.md).

- **One repository holds four apps and 44 library folders.** The apps are the web vault, the browser extension, the desktop app and the command-line tool (CLI). They share almost all their logic through the folders under `libs/`.
- **The logic is plain TypeScript. Angular is only the screens.** `libs/common`, the largest shared library, has no Angular in it at all. Neither does the CLI. By lines, about 58% of the TypeScript is in files that import nothing from Angular.
- **Rust appears in two places.** The desktop app has its own Rust code for operating-system features (37,000 lines, in this repository). The SDK is a much larger body of Rust in another repository; it arrives here as an npm package of WebAssembly.
- **The same service classes are put together in seven places.** Angular puts them together for the three apps with screens. The browser background, the CLI and the desktop main process each do it by hand, with a long list of `new` calls.
- **The Platform team's code is being moved out of `libs/common` into small libraries.** The old import paths still work, because the old files now re-export from the new libraries. Much of the code still imports from the old paths.

```figure src=figures/2-1-proportions.svg title="How much is plain TypeScript, Angular and Rust"
Lines of source in each part of the clients repository, with the SDK repository below for scale. Measured for this page; the method and the exact numbers are in the chapter "The numbers".
```

<!-- chapter: What is in the repository -->

```figure src=figures/2-1-layers.svg title="What may import what"
In this picture a higher row imports from lower rows. Lint rules forbid some upward imports (libraries importing apps or licensed code, libs/common importing Angular and a list of other libraries), but the rows leak: 38 files in libs/common/src import from feature libraries above it. The small base libs do not import libs/common today, but no lint rule forbids it.
```

```filetree
. apps/ -- the four apps; each is built and shipped separately
.   web/ -- the web vault: one Angular app in a browser tab
.   browser/ -- the browser extension: background, popup, and scripts injected into pages
.   desktop/ -- the Electron app: main process, renderer, and the Rust in desktop_native/
.   cli/ -- the bw command: one Node.js program
. libs/ -- 44 folders of shared code
.   common/ -- shared services, models and API calls, one folder per team; no Angular
.   angular/ -- shared Angular code, including the shared list of providers
.   components/ -- the design system: Angular components
.   state/ storage-core/ logging/ messaging/ scheduling/ -- small libraries owned by Platform
.   vault/ auth/ key-management/ tools/ importer/ billing/ ... -- feature code, owned by the feature teams
. bitwarden_license/ -- code under the Bitwarden License: the commercial builds (bit-web, bit-browser, bit-desktop, bit-cli) and licensed libraries
. e2e/ -- end-to-end tests that drive the real apps with Playwright
. scripts/ -- repository tooling
. package.json -- the workspace list, the root scripts, and the pinned SDK version
. tsconfig.base.json -- the @bitwarden/* import aliases for apps and libraries; open it to find where an import leads
. eslint.config.mjs -- the import rules between apps, libs and Angular
. .github/CODEOWNERS -- which team owns which folder
```

- **The open-source apps never import licensed code.** A lint rule forbids `apps/` and `libs/` from importing `bitwarden_license/`. The commercial builds go the other way: each `bit-*` project takes the matching app's build and wraps it. For example, the licensed browser background creates the open-source `MainBackground` and adds services to it.
- **The commercial builds swap the SDK package.** Their build configuration replaces every import of `@bitwarden/sdk-internal` with `@bitwarden/commercial-sdk-internal`.
- **The apps do not use libraries as built packages.** An import such as `@bitwarden/state` is an alias that points straight at the library's source folder (see [`tsconfig.base.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/tsconfig.base.json)). Each app's bundler compiles that source along with the app. Nx can build some libraries on their own, but the app builds do not use that output.

<!-- chapter: The numbers -->

Measured at the commit named at the end of this page. "Source" means `.ts` files that are not tests, stories or type declarations. A file counts as Angular if it imports anything from `@angular/`.

| Area | Source files | Lines | Files that import Angular | Lines in those files |
|---|---|---|---|---|
| `apps/web` | 635 | 72,797 | 445 | 65,743 |
| `apps/browser` | 627 | 91,057 | 165 | 22,680 |
| `apps/desktop` | 232 | 24,011 | 70 | 11,182 |
| `apps/cli` | 95 | 12,423 | 0 | 0 |
| `libs` (all 44) | 3,115 | 272,838 | 696 | 89,273 |
| of which `libs/common` | 1,064 | 77,275 | 0 | 0 |
| `bitwarden_license` | 725 | 76,495 | 307 | 43,720 |
| **Total of the areas above** | **5,429** | **549,621** | **1,683 (31%)** | **232,598 (42%)** |
| Rust in `apps/desktop/desktop_native` | 190 | 37,115 | | |
| Rust in the SDK repository | 1,946 | 326,688 | | |

- **The split is by layer, not by app.** Screens, routing and the provider lists are Angular. Services, models, state, API calls, sync and the calls into the SDK are plain TypeScript.
- **The total leaves out three small folders.** `e2e/`, `scripts/` and `.storybook/` add 95 more files and 8,121 lines by the same filter, none of them Angular. Most of those are the end-to-end tests and their helpers, which the filter keeps because they are named `.e2e.ts`.
- **The browser extension is mostly not Angular.** Only the popup is an Angular app. The background and the scripts injected into pages are plain TypeScript. In Manifest V3 builds, where the background is built on its own, the build fails if the string `@angular` appears in the background's output ([`angular-check.js`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/webpack/angular-check.js)).
- **About a fifth of the SDK's Rust is generated.** 67,200 of its lines are API clients generated from the server's API description.
- **Test code is nearly as large as source code.** In the same areas, `.spec.ts` and `.test.ts` files add 1,887 files and 507,181 lines. They are left out of the TypeScript numbers above. The Rust numbers count every `.rs` file, so they include Rust's tests.
- **What these numbers do not say.** Lines are not effort or importance, they include comments and blank lines, and HTML templates are not counted. They also do not say how much logic has moved from TypeScript into the SDK; [page 2.9](2-9-sdk-from-typescript.md) covers that.

The commands, for anyone who wants to repeat the count from the root of the clients repository:

```code lang=sh
D=apps/web   # or any other folder
SRC=$(git ls-files "$D/*.ts" | grep -vE "\.(d|spec|test|stories)\.ts$")
echo "$SRC" | wc -l                                   # source files
echo "$SRC" | xargs cat | wc -l                       # lines
echo "$SRC" | xargs grep -lE 'from "@angular/' | wc -l   # files that import Angular
git ls-files 'apps/desktop/desktop_native/*.rs' | xargs cat | wc -l   # Rust
```

<!-- chapter: How services are put together -->

A service here is a class such as `ConfigService` or `CipherService` that other code asks for by type. Most are written once, in plain TypeScript, and used by every app. What differs per app is who creates the instances and hands them to each other.

```figure src=figures/2-1-roots.svg title="Seven places create the services"
Three contexts with screens let Angular create services from provider lists: one shared list, plus a list per app that adds to it or replaces entries. Three contexts without screens create every service by hand.
```

**The convention: an abstract class is the name, a second class is the implementation.** `abstract class ConfigService` declares the methods. `class DefaultConfigService implements ConfigService` does the work. Callers ask for `ConfigService`. Platform-specific versions are named for the platform: `Browser...`, `Electron...`, `Web...`, `Cli...`. The reason for abstract classes instead of interfaces is that Angular needs something that exists at run time to look a service up by, and a TypeScript interface does not.

Angular's way, in the shared list [`jslib-services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/angular/src/services/jslib-services.module.ts):

```code lang=ts file=libs/angular/src/services/jslib-services.module.ts
  safeProvider({
    provide: DefaultConfigService,
    useClass: DefaultConfigService,
    deps: [
      ConfigApiServiceAbstraction,
      EnvironmentService,
      LogService,
      StateProvider,
      AuthServiceAbstraction,
      SdkService,
    ],
  }),
  safeProvider({
    provide: ConfigService,
    useExisting: DefaultConfigService,
  }),
```

The same service by hand, in the browser background [`main.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/main.background.ts):

```code lang=ts file=apps/browser/src/background/main.background.ts
    this.configService = new DefaultConfigService(
      this.configApiService,
      this.environmentService,
      this.logService,
      this.stateProvider,
      this.authService,
      this.sdkService,
    );
```

- **`safeProvider` is a type check and nothing else.** It returns its argument unchanged. Its types make the compiler check that the `deps` list matches the constructor, which plain Angular providers do not check.
- **Services do not use Angular's decorators.** Because the same class must also work where there is no Angular, shared services carry no `@Injectable`. Dependencies are listed in the provider instead.
- **Order matters in the hand-built places.** In `MainBackground` a service can only be passed to services created after it. Adding a dependency sometimes means moving lines.
- **Adding a service to shared code usually means touching several places.** The shared Angular list, the browser background and the CLI each need it, and the desktop main process too if main uses it.
- **The popup and the background each get their own instance of everything.** The popup's providers create their own objects rather than taking the background's. They stay in step through shared storage and messages ([page 2.5](2-5-state-and-storage.md), [page 2.6](2-6-how-processes-talk.md)).
- **The desktop main process is the odd one.** It builds only a small subset. It has no `ConfigService`: a comment in [`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts#L586-L589) says "Main has no ConfigService, so it reads the configs the renderer stored."

| Context | File | Size | How |
|---|---|---|---|
| Shared by web, popup and desktop renderer | [`jslib-services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/angular/src/services/jslib-services.module.ts) | 2,246 lines | 219 `safeProvider` entries |
| Web tab | [`core.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/app/core/core.module.ts) | 676 lines | 65 entries of its own |
| Browser popup | [`services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/popup/services/services.module.ts) | 987 lines | 93 entries of its own |
| Desktop renderer | [`services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/app/services/services.module.ts) | 877 lines | 77 entries of its own |
| Browser background | [`main.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/main.background.ts) | 2,480 lines | 178 `new` assignments |
| CLI | [`service-container.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts) | 1,308 lines | 128 `new` assignments |
| Desktop main process | [`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts) | 600 lines | 49 `new` assignments |

How the last column was counted: `safeProvider` entries are occurrences of `safeProvider(`. `new` assignments are lines containing `= new `, which is more than the number of services, because some of those lines create other objects.

<!-- chapter: The Platform libraries -->

The `.github/CODEOWNERS` file assigns these folders under `libs/` to the Platform team (`@bitwarden/team-platform-dev`).

| Library | What it holds |
|---|---|
| `libs/state`, `libs/state-internal`, `libs/state-test-utils` | The state framework: how every service stores and reads its data ([page 2.5](2-5-state-and-storage.md)) |
| `libs/storage-core`, `libs/storage-test-utils` | The storage interfaces that each app implements for its own kind of storage |
| `libs/logging`, `libs/logging-angular` | `LogService` and the Flight Recorder hook ([page 2.10](2-10-logging-and-flight-recorder.md)) |
| `libs/messaging` | `MessageSender` and `MessageListener` ([page 2.6](2-6-how-processes-talk.md)) |
| `libs/scheduling` | `TaskSchedulerService`: named timers, with one default implementation; the browser extension adds its own, built on extension alarms, in `apps/browser` |
| `libs/managed-settings` | Settings forced by an organization's device management |
| `libs/serialization`, `libs/guid`, `libs/client-type`, `libs/core-test-utils` | Very small helpers, a few lines to a few dozen each |
| `libs/platform` | Described as the team's public API; five small source files, about 110 lines |
| `libs/eslint` | The repository's own lint rules (except `libs/eslint/components`, which CODEOWNERS gives to `@bitwarden/team-ui-foundation`) |
| `libs/common/src/platform`, `libs/angular/src/platform` | The bulk of older Platform code: config, environment, sync, server notifications, SDK loading, IPC |
| `libs/common/spec`, `libs/common/src/state-migrations` | Shared test helpers for `libs/common`, and the state migrations |

- **Most of the small libraries appeared in mid 2025** (by the date of their first commit), and `scheduling`, `managed-settings` and `logging-angular` in 2026. The state, storage, logging, messaging, scheduling, serialization, guid and client-type libraries import neither `libs/common` nor Angular, so they sit at the bottom of the figure above. `libs/logging-angular` and `libs/platform` do import `libs/common`.
- **Old paths are kept alive by one-line files.** For example `libs/common/src/platform/abstractions/log.service.ts` now contains only `export { LogService } from "@bitwarden/logging";`.
- **Many callers have not moved.** Counting files, tests included, that import each path by its `@bitwarden/...` name (relative imports inside `libs/common` are not counted): logging 610 by the old path and 259 by the new one; messaging 177 old and 15 new; state 148 old and 174 new. With tests left out, state is level (108 old, 109 new) and the other two keep the same shape.
- **`libs/common` is still growing.** It had 796 source files at the start of December 2024 and has 1,047 at this commit (counting only its `src` folder, where the table above counts the whole library). By folder over the same period, `platform/` went from 168 files to 150 and `state-migrations/` from 72 to 3, while `auth/` (133 to 239), `vault/` (101 to 158), `tools/` (71 to 116) and `key-management/` (2 to 74) grew.
- **`MessagingService` is now only a second name.** The file [`messaging.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/abstractions/messaging.service.ts) re-exports `MessageSender` under the old name.

<!-- chapter: Build, tools and tests -->

- **npm workspaces tie it together.** One `package-lock.json` at the root covers the workspaces (there is no pnpm lock file). The workspace list in `package.json` is `apps/*`, `e2e`, the desktop's Rust `napi` package and `libs/**/*`; the `bitwarden_license/` projects are not on it.
- **Each app has its own webpack build.** Web is one configuration: the Angular app plus a few small connector pages (SSO, WebAuthn, Duo redirect and others). The browser extension depends on the manifest version. For Manifest V3 (Chrome, Edge, Opera, and the `mv3` variants of Firefox and Safari) the popup and page scripts are one configuration and the background another. Manifest V2 builds, the default for Firefox and Safari, put the background in the same configuration as the popup. Desktop builds three bundles: main, preload and renderer. The CLI builds one Node bundle and packs it into a single executable.
- **Nx is present but not yet the release path.** Every app and most libraries have a `project.json`, and pull requests run Nx's "affected" checks. The repository's own note says: "the Nx implementation is a work in progress. CI still uses the old npm builds".
- **TypeScript strictness is per file.** The base configuration has `"strict": false`. A plugin applies strict checks to every file that does not start with `// @ts-strict-ignore`, and 748 files still do.
- **Import rules live in `eslint.config.mjs`.** Libraries may not import apps. `libs/common` may not import Angular, and a list of 13 other `@bitwarden/*` libraries is forbidden to it. That second rule leaks: 38 files in `libs/common/src` import feature libraries anyway (mostly key-management, admin-console, auth and unlock), some behind a lint suppression and some from libraries the list does not name. Code in `apps/browser` outside a `popup` folder may not import Angular; four files outside `popup` folders do, each behind a lint suppression. A comment above the per-library lists (for `libs/common`, `libs/shared`, `libs/auth` and others) calls them "Bandaids for keeping existing circular dependencies from getting worse". There is no Nx module-boundary rule (`@nx/enforce-module-boundaries`) in the repository, although many `project.json` files carry `scope:` and `type:` tags.
- **Unit tests run on Jest.** One root configuration lists 60 projects. Fakes for state and storage live in `libs/state-test-utils` and `libs/storage-test-utils`.
- **End-to-end tests are new.** The `e2e/` folder was first committed on 15 Oct 2026. It drives the web vault, the extension and the desktop app with Playwright, logging into a configured server, and has a `shared` suite of tests that use two apps at once.

Running an app locally, as examples (from the root): `npm run debug:desktop`, `npm run debug:browser`, `npm run debug:cli`. The web vault is started from `apps/web` with `npm run build:oss:watch`. These commands were read from `package.json`, not run for this page.

Versions pinned in `package.json` at this commit: Angular 21.2.17, Electron 45.5.0, TypeScript 5.9.3, Nx 23.3.0, `@bitwarden/sdk-internal` 0.2.0-main.1332.

<!-- chapter: Where is what -->

On GitHub: [`apps/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/), [`libs/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/), [`bitwarden_license/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/bitwarden_license/).

```filetree
. package.json -- workspaces, root scripts, pinned versions
. tsconfig.base.json -- import aliases for every library and app
. eslint.config.mjs -- import boundaries
. nx.json -- Nx plugins; each project has its own project.json
. jest.config.js -- the list of test projects
. .github/CODEOWNERS -- team ownership by folder
. libs/common/src/ -- shared plain TypeScript, by team: vault/, auth/, platform/, key-management/ ...
.   platform/abstractions/ -- abstract service classes, and the one-line files that point at new libraries
.   platform/services/ -- the default implementations of config, environment and SDK loading
.   platform/sync/ -- sync with the server
.   enums/device-type.enum.ts -- the device types sent to the server
. libs/angular/src/services/jslib-services.module.ts -- the shared Angular provider list
. libs/ui/common/src/di/safe-provider.ts -- the type-checked provider helper
. libs/client-type/src/index.ts -- the four client types: web, browser, desktop, cli
. apps/web/src/app/core/core.module.ts -- web's providers
. apps/browser/src/popup/services/services.module.ts -- the popup's providers
. apps/browser/src/background/main.background.ts -- the background's services, built by hand
. apps/browser/webpack.base.js -- the browser build: one configuration for Manifest V2, two for Manifest V3
. apps/browser/webpack/angular-check.js -- fails the build if Angular reaches the background
. apps/desktop/src/main.ts -- the desktop main process's services
. apps/desktop/src/app/services/services.module.ts -- the desktop renderer's providers
. apps/desktop/desktop_native/ -- all the Rust in this repository
. apps/cli/src/service-container/service-container.ts -- the CLI's services
. bitwarden_license/bit-browser/src/background/main.background.ts -- how a commercial build wraps the open-source one
. docs/using-nx-to-build-projects.md -- the repository's own note on Nx
```

<!-- chapter: Docs versus code -->

- **The clients architecture page lists four libraries.** [Clients architecture](https://contributing.bitwarden.com/architecture/clients/) names Common, Angular, Components and Node. The code has 44 library folders. The page itself describes Node as deprecated, and `libs/node` holds one small source file.
- **The dependency injection page matches the code in its approach and differs in two details.** [Dependency injection](https://contributing.bitwarden.com/architecture/clients/dependency-injection) describes abstract classes as service names and the hand-built contexts, which matches the code. It says `bw.ts` contains all DI for the CLI; at this commit `bw.ts` creates a `ServiceContainer`, and the services are built in `service-container.ts`. It describes `[name]-service.factory.ts` files in the browser that "will be removed in the near future"; no such files exist at this commit.
- **Getting-started pages prefer Nx commands; release builds use npm scripts.** The getting-started pages for all four clients show `npx nx serve` commands under "Nx commands are preferred". The build workflows under `.github/workflows` call the npm scripts (for example `npm run dist:...` in `build-cli.yml`).
- **The docs say `libs/common` is being broken up.** ADR 0032 ("Break up the Core project", a server ADR) says `libs/common` "is still being gradually decomposed into feature-scoped libraries". At this commit Platform code has moved out, and by file count `libs/common/src` is still growing.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code or counted with the commands shown) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was built or run.** The build and run commands were read from `package.json` and the workflow files.
- **How Angular resolves a provider that appears in both the shared list and an app's list.** The page says the app's entry replaces the shared one; that is how Angular modules behave, not something tested here.
- **Whether a lint rule stops one app importing another.** None was found in `eslint.config.mjs`; the search was not exhaustive.
- **The `bit-desktop` and `bit-pam` projects.** They were not read.
