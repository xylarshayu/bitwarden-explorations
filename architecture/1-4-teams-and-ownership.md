---
title: Teams, and who owns what
objective: Find out which team owns a file, what the Platform team owns in each repo, what nobody owns, and how much of the server someone working on the client side needs to know.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
repo: ios https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e
repo: android https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284
---

<!-- chapter: Start here -->

This is page 1.4 of the set. It covers ownership: which team reviews which code. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **One file per repo decides who reviews a change (FACT):** `.github/CODEOWNERS` maps paths to teams. GitHub asks the owning team of each changed path to review, and the contributing docs say these reviews are required before merge.
- **Teams are named for product areas (FACT):** Auth, Vault, Key Management, Autofill, Tools, Admin Console, Billing and others. Folders in each repo often use the same names.
- **Platform owns the parts every other team builds on (FACT):** state and storage, messaging between processes, loading the SDK, the web app's startup code, and the build.
- **Platform's share is very different in each repo (FACT):** 7.7% of source lines in `clients`, 17.2% in `sdk-internal`, 0.6% in `server` (lines in files Platform co-owns with another team are included).
- **In the SDK, Platform is the default owner (FACT):** a file with no other rule belongs to Platform. In `clients` and `server` there is no default, so a file with no rule has no owner.
- **A lot of central code has no owner (FACT):** about one file in ten in `clients` and more than one in five in `server`, including the files where the apps register their services.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

```figure src=figures/1-4-platform.svg title="What the Platform team owns in each repo"
Each bar is one repo's source lines, and the dark part is the share that Platform owns. The boxes under it name three main areas of that share.
```

**How the numbers were counted (FACT):** every tracked file in each repo was matched against that repo's `CODEOWNERS` using GitHub's rules. "Source lines" counts lines in TypeScript, HTML, Rust, C#, SQL, style sheets and Markdown. Lines in files that Platform co-owns with another team count toward Platform. The server's total is inflated by generated database migration code, which is why Platform's share there looks even smaller than it is.

<!-- chapter: How ownership works -->

**The answer first:** you do not ask a team for permission. You open a pull request, GitHub reads `CODEOWNERS`, and each owning team is added as a reviewer. The contributing docs say [these reviews are required](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/index.md#L119-L120) before a change is merged.

```diagram title="From a changed file to a required review"
flowchart LR
  A["You open a pull request"] --> B["GitHub matches each changed file against CODEOWNERS"]
  B --> C["The last matching line wins"]
  C --> D["Each owning team is asked to review"]
  D --> E["Merge once the required reviews are in"]
```

**The rules that surprise people (FACT, GitHub's documented behaviour and the files themselves):**

- **The last matching line wins, not the most specific.** A team folder listed late in the file beats a broad rule listed early. In the server, `src/Sql/**` belongs to the database team, but a later `**/AdminConsole` line gives the SQL files in an `AdminConsole` folder to the Admin Console team.
- **A line with no team removes the owner.** English text strings, lock files and one enum on the server have such lines. For the lock files and the enum, a comment next to the line gives the reason (dependency updates, and an enum anyone may edit).
- **Matching is case-sensitive.** Nine of the server's Billing patterns are written in lower case (`**/*stripe*`) and the C# file names are in capitals (`StripeController.cs`). At this commit eight of the nine match no tracked file, and `**/*payment*` matches five lower-case test data files. The Billing code is still owned through the later `**/Billing` folder rule.
- **Some files have two owners.** Both are asked to review. Every Dockerfile line lists `team-appsec` plus a second handle: `team-build-tooling` in `clients` and `sdk-internal`, and `dept-shot` on the server.

**What the contributing docs promise (FACT, [`code-review.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/code-review.md)):**

- **Opening the pull request is the only notice needed.** You do not have to message the owning team.
- **A reviewing team responds within two business days,** with a review, a date for one, or a request to split the pull request.
- **Each team has scheduled review reminders in a dedicated chat channel.**

**Where to look (FACT):**

| Repo | File | Default owner |
|---|---|---|
| `clients` | [`CODEOWNERS`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/CODEOWNERS) | None |
| `sdk-internal` | [`CODEOWNERS`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/CODEOWNERS) | Platform |
| `server` | [`CODEOWNERS`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/CODEOWNERS) | None |
| `contributing-docs` | [`CODEOWNERS`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/.github/CODEOWNERS) | `tech-leads` |

<!-- chapter: The teams -->

**The answer first:** the `CODEOWNERS` files name product teams after areas, plus a few groups that own cross-cutting files. The handle is what you see on a pull request.

The docs do not describe what each team does. The "works on" column is an INFERENCE from the paths each team owns, except where a comment in `CODEOWNERS` says it.

**Product teams:**

| Team | Handle | Works on |
|---|---|---|
| **Platform** | `team-platform-dev` | The shared base: state, storage, messaging, SDK loading and bindings, web app startup, build and CI. On the server: push, mail, installations. |
| **Auth** | `team-auth-dev` | Login, single sign-on, two-step login, registration, the Identity service |
| **Key Management** | `team-key-management-dev` | Encryption, keys, unlock by PIN or biometrics, key rotation |
| **Vault** | `team-vault-dev` | Items, folders and the vault screens |
| **Autofill** | `team-autofill-dev` | Filling forms in the browser: the scripts in web pages and the inline menu |
| **Tools** | `team-tools-dev` | Send, the generator, import and export |
| **Admin Console** | `team-admin-console-dev` | Organizations, members, collections, policies |
| **Billing** | `team-billing-dev` | Subscriptions, payments, pricing |
| **Provider** | `team-provider-business-unit-portals-dev` | The portal for service providers who manage customer organizations |
| **Secrets Manager** | `team-secrets-manager-dev` | The Secrets Manager product |
| **PAM** | `team-pam-dev` | Privileged Access Management |
| **DIRT** | `team-data-insights-and-reporting-dev` | "Data Insights and Reporting": reports and event logs |
| **UI Foundation** | `team-ui-foundation` | The component library, Storybook, global styles |
| **Desktop Native** | `team-desktop-native-dev` | Desktop-only native features: autotype, the SSH agent (co-owned with `wg-ssh-keys`), the DuckDuckGo integration |
| **Passkeys** | `team-skunkworks` and `team-passkeys-dev` | The desktop app as a system passkey provider on macOS and Windows. Both handles are on every line. |

**Groups that own cross-cutting files:**

| Handle | Owns |
|---|---|
| `tech-leads` | Every `CODEOWNERS` file. The default for the docs repo. Co-owns the `.claude` folder in all four repos. |
| `dept-architecture` | The architecture docs. On the server, co-owns `util/RustSdk` and the `CurrentUser` library. |
| `dept-dbops` | The server's SQL schema, migration scripts and database migration projects (the file's comment: "Database Operations for database changes") |
| `team-appsec` | Co-owns every Dockerfile. In the docs repo, co-owns the security docs. |
| `team-build-tooling`, `team-release-tooling` | Docker files outside the server, and release and publish workflows |
| `dept-shot` | The server's Dockerfiles and, with Platform, the self-host installer `util/Setup` |
| `team-sdk-sme` | The small Rust project inside the server, `util/RustSdk` |
| `team-ai-sme` | The `.claude` folder in every repo and the AI review workflows (the file's comment: "Claude related files") |

**How team names show up in folders (FACT):** a team's code sits in a folder with its name at several depths. In `clients`, Auth owns `libs/auth`, `libs/common/src/auth`, and an `auth` folder inside each app. On the server the same idea is written as one rule, `**/Auth`. This is why "which team?" can usually be answered from the path alone.

<!-- chapter: Platform in clients -->

**The answer first:** in `clients`, Platform owns 1,541 files (one of them a workflow shared with `team-ai-sme`) and about 95,500 source lines. Three teams have more lines: Tools, Vault and Autofill.

**What Platform owns, largest first (FACT, counts from [`CODEOWNERS`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/CODEOWNERS)):**

| Area | Path | Source lines | What it does |
|---|---|---:|---|
| **Shared platform services** | `libs/common/src/platform` | 31,000 | Services every app uses: server config and feature flags, environments, sync, loading the SDK, IPC, server notifications, translations |
| **The state framework** | `libs/state`, `libs/state-internal` | 25,500 | How every team defines, stores and observes its data, per account. About three quarters of these lines are migrations of old stored data |
| **The extension's platform layer** | `apps/browser/src/platform` | 16,400 | Browser-specific versions of the shared services: storage, messaging, the offscreen document, popup plumbing |
| **The desktop app's platform layer** | `apps/desktop/src/platform` | 5,400 | Electron-specific versions: main-process services, the preload script, storage on disk |
| **Desktop native, default** | `apps/desktop/desktop_native` | 4,100 | The Rust crates no other team has claimed: `core`, `napi`, `objc` and `proxy`, apart from the subfolders other teams claim |
| **Web app shell** | `apps/web/src/app/core`, `shared`, `platform` | 3,400 | The web vault's startup and its single-instance services |
| **Logging** | `libs/logging`, `libs/logging-angular` | 2,300 | The log service, and a wrapper around the SDK's Flight Recorder log with an export |
| **CLI platform layer** | `apps/cli/src/platform` | 1,800 | Node versions of the shared services |
| **Small shared libraries** | `libs/messaging`, `managed-settings`, `scheduling`, `storage-core`, `platform` and seven others (test utilities, serialization, `guid`, `client-type`, `eslint`) | 3,400 | Messaging between parts of one app, settings forced by a company's device management, background timers |

**What Platform owns that is not product code (FACT):**

- **Translations:** 258 translated files (195 `messages.json` files, and 63 `copy.resx` files that hold the extension's store listing). The English originals are left with no owner, so any team can add a string.
- **Build config:** every `tsconfig.json`, `jest.config.js` and `project.json`, plus `nx.json`. A comment says this is "for the time being", until the move to Nx is done.
- **CI:** 20 workflows (one shared with the AI tooling group), including the builds for all four apps, lint, test, and the workflow that updates the SDK version.

```filetree
clients/
  apps/
    browser/src/platform/ -- Platform. The extension's storage, messaging and background plumbing.
    desktop/src/platform/ -- Platform. Main-process and renderer services.
    desktop/desktop_native/ -- Platform by default. Six other handles own folders inside it.
    cli/src/platform/ -- Platform
    web/src/app/core/ -- Platform. Web startup.
  libs/
    common/src/platform/ -- Platform. The biggest single area.
    state/ -- Platform. The state framework.
    messaging/ logging/ storage-core/ scheduling/ -- Platform
    components/ -- UI Foundation, not Platform
    key-management/ -- Key Management, not Platform
  .github/workflows/ -- Platform owns build, lint and test
```

**Where Platform's folder contains another team's code (FACT):**

- **Inside `desktop_native`:** biometrics, secure memory and process isolation are Key Management's, the Chromium importer is Tools', autotype is Desktop Native's, the SSH agent is Desktop Native's together with `wg-ssh-keys`, and the passkey crates belong to the two passkey handles.
- **Inside `apps/browser/src/platform`:** the popup layout folder belongs to UI Foundation.

Pages [2.6](2-6-how-processes-talk.md) and [2.7](2-7-where-a-screen-gets-its-data.md) explain the messaging and state code named here.

<!-- chapter: Platform in the SDK -->

**The answer first:** in `sdk-internal`, the first rule gives every file to Platform. Later lines give crates to other teams. Platform keeps the shared crates, and any file no later line assigns.

**The three stages, as the file describes them (FACT, [`CODEOWNERS`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/CODEOWNERS)):**

1. **Platform owns it fully,** for teams that have not yet onboarded.
2. **Platform and the team own it together,** while a team onboards into SDK development. The Secrets Manager crate and the Tools folder of `bw` have joint lines.
3. **The team owns it fully.** Crates owned by Vault, Auth, Key Management, Tools, Admin Console, PAM and Desktop Native alone have this form.

**Some of the crates Platform owns (FACT for ownership, descriptions from each crate's own README or source):**

| Crate | What it does |
|---|---|
| `bitwarden-core` | The base `Client` object that feature crates attach to. Its key management folder belongs to Key Management. |
| `bitwarden-pm` | Puts the feature crates together into the one client that apps use |
| `bitwarden-wasm-internal` | The WebAssembly build for the TypeScript apps. It holds bindings, no logic. |
| `bitwarden-uniffi` | The build for the mobile apps, through a tool called UniFFI |
| `bitwarden-state` | Stored state inside the SDK: a key-value store behind typed repositories |
| `bitwarden-ipc` | Messages between processes and apps, with an encrypted channel |
| `bitwarden-logging` | Flight Recorder: captures and exports diagnostic logs |
| `bitwarden-sync` | A central sync that other crates can hook into |
| `bitwarden-threading`, `bitwarden-error`, `bitwarden-ffi` | Helpers for crossing the boundary between Rust and the host language |
| `bitwarden-encoding` | Base64 encoding and decoding |
| `bitwarden-server-communication-config` | Settings for getting through a company's own network layer, such as a load balancer that needs a cookie |
| `bitwarden-managed-settings` | Reads settings forced by a company's device management |
| `bitwarden-fido` | The FIDO2 (passkey) implementation. No line names another team, so the default rule applies. |
| `bw` | A command-line tool for testing the SDK. Auth, Key Management and Vault own their folders inside it, Tools shares its folder with Platform, and the `admin_console` folder is Platform's. |

**Two rules that reach into other teams' crates (FACT):**

- **Every `uniffi.toml` belongs to Platform.** The comment says this avoids needing every team's review when all of them change at once.
- **The generated API crate has no owner.** 748 of the 751 files in `bitwarden-api-api` have no owner (the other three stay with Platform), and the comment says the API is shared between teams.

Page [3.0](3-0-sdk-map.md) has a figure of crate ownership in the SDK.

<!-- chapter: Platform on the server -->

**The answer first:** Platform owns 150 files on the server. They cover push, mail, installations and the database migration tool. Most server code belongs to the feature teams.

| Area | Path | What it does |
|---|---|---|
| **Push** | `src/Core/Platform/Push` | Sends a small "something changed" message to a user's devices |
| **Push registration** | `src/Core/Platform/PushRegistration` | Registers devices to receive push |
| **Installations** | `src/Core/Platform/Installations` | Records of self-hosted servers |
| **Mail** | `src/Core/Platform/Mail`, `src/Libraries/MailDelivery` | Builds and sends email through SMTP or a mail service |
| **Migrator** | `util/Migrator` | The program that applies database scripts. The scripts themselves belong to the database team. |
| **Self-host installer** | `util/Setup` | Generates the files a self-hoster runs. Shared with `dept-shot`. |
| **CI** | `.github/workflows` | Build and test workflows |

**How the rule is written (FACT, [`CODEOWNERS`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/CODEOWNERS)):** one line, `**/*Platform*`, gives Platform every folder or file with "Platform" in its name. That is how one rule covers `src/Core/Platform`, `src/Api/Platform` and the matching test folders.

**Server code that sounds like Platform's and is not (FACT: no rule matches these):**

- **The Notifications service** (`src/Notifications`), which holds the live connections that push travels over
- **The Icons service** and the shared web startup code in `src/SharedWeb`
- **The config endpoint** (`src/Api/Controllers/ConfigController.cs`) and the list of feature flag names (`src/Core/Constants.cs`)
- **Server settings** (`src/Core/Settings`)

<!-- chapter: How much of the server you need -->

**The answer first (INFERENCE):** for work on the layer under the TypeScript apps you need the server's outline and five of its contracts. You can leave the rest until a task sends you there.

This chapter is a judgement, built from the facts on this page and on page [1.3](1-3-one-action-end-to-end.md). It is not something Bitwarden's docs say.

**Why the answer is "little" (FACT behind the inference):**

- **Platform owns 0.6% of the server's source lines.** A change elsewhere on the server is reviewed by another team.
- **The server cannot read vault data.** The contributing docs state this as a security principle, ["Servers are zero knowledge"](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/security/principles/01-servers-are-zero-knowledge.mdx). Decryption happens on the device.
- **Part of the client's server access is generated code.** The SDK's `bitwarden-api-api` crate is generated from the server's API description. The TypeScript apps also call the server through the hand-written `api.service.ts`.

**The five contracts worth knowing:**

| Contract | Why it matters on the client side | Where it is covered |
|---|---|---|
| **`GET /config`** | Carries feature flag values, the server version and which push method to use. Client config services, owned by Platform, read it. | Page [1.5](1-5-how-a-change-ships.md) |
| **The token endpoint** on Identity | Every app logs in and refreshes through it. Storing tokens and logging in belong to Auth. The refresh call is in `api.service.ts`, which has no owner. | Page [1.3](1-3-one-action-end-to-end.md), Act 1 |
| **`GET /sync`** | One call returns the whole encrypted vault. Sync is a Platform service on the client. | Page [1.3](1-3-one-action-end-to-end.md), Act 2 |
| **Push** | The server tells apps to refresh. Platform owns both ends: the push code on the server and the notification services on the client. | Page [4.3](4-3-push-and-notifications.md) |
| **The two extra headers** on every request | `Bitwarden-Client-Name` and `Bitwarden-Client-Version` let the server tell apps and versions apart. | Page [1.1](1-1-product-and-surfaces.md) |

**What you can skip at first (INFERENCE):**

- **The database layer.** Two data access implementations and hundreds of stored procedures, owned by the database team and the feature teams.
- **Billing, the admin portal, single sign-on, SCIM.** Other teams' products.
- **How each feature's controller checks permissions.** It matters when you debug a 403, not before.

**One C# skill is worth having early (INFERENCE):** reading a controller and its request and response models, to confirm what a client call sends and gets back. Page [4.0](4-0-server-map.md) is the place to start.

<!-- chapter: Who to ask -->

**The answer first:** find the area in the left column. The paths are examples, one per repo, to show the folder naming.

| Area | Team | In `clients` | In `sdk-internal` | In `server` |
|---|---|---|---|---|
| Login, two-step, single sign-on | Auth | `libs/auth` | `crates/bitwarden-auth` | `src/Identity`, `src/Core/Auth` |
| Keys, encryption, unlock | Key Management | `libs/key-management`, `libs/unlock` | `crates/bitwarden-crypto` | `src/Core/KeyManagement` |
| Items and folders | Vault | `libs/vault` | `crates/bitwarden-vault` | `src/Core/Vault` |
| Autofill in the browser | Autofill | `apps/browser/src/autofill` | none | almost none |
| Send, generator, import, export | Tools | `libs/tools`, `libs/importer` | `crates/bitwarden-send`, `bitwarden-generators` | `src/Core/Tools` |
| Organizations, members, policies | Admin Console | `libs/admin-console` | `crates/bitwarden-organizations` | `src/Core/AdminConsole` |
| Subscriptions and payment | Billing | `libs/billing` | none | `src/Billing`, `src/Core/Billing` |
| Reports and event logs | DIRT | `libs/dirt` | none | `src/Events`, `src/Core/Dirt` |
| State and storage | Platform | `libs/state` | `crates/bitwarden-state` | none |
| Messaging, IPC, push | Platform | `libs/messaging`, `libs/common/src/platform/ipc` | `crates/bitwarden-ipc` | `src/Core/Platform/Push` |
| SDK loading and bindings | Platform | `libs/common/src/platform/services/sdk` | `crates/bitwarden-wasm-internal`, `bitwarden-uniffi` | none |
| Components and styles | UI Foundation | `libs/components` | none | none |
| Database schema | Database operations | none | none | `src/Sql`, `util/Migrator/DbScripts` |

<!-- chapter: Code with no owner -->

**The answer first:** some files are given an empty owner line, and a comment next to most of those lines says why. Many more files match no rule at all.

**Given an empty owner line (FACT):**

- **Lock files and package manifests** in every repo. In `clients` and `sdk-internal` the comment says this allows dependency updates; the server's comment reads "Multiple owners - DO NOT REMOVE (BRE)". The contributing docs say that for shared repos [each dependency's responsible team is set in the Renovate config](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/dependencies/index.md#L234-L239).
- **English text strings** in `clients`, under a `## Locales ##` heading with no further comment.
- **The generated API crate** in the SDK, and the SDK's shared end-to-end tests and test vectors.
- **`PushType.cs`** on the server, the list of push message kinds. Each entry names its own team in an attribute.

**No rule matches (FACT):**

| Repo | Files with no rule | Examples |
|---|---:|---|
| `clients` | 984 of 10,599 | `apps/browser/src/background/main.background.ts`, where the extension's background builds every service. `libs/angular/src/services/jslib-services.module.ts`, where the Angular apps register theirs. `libs/common/src/services/api.service.ts`. The feature flag list. 58 of the 90 files in `e2e`. |
| `server` | 1,942 of 9,075 | The Notifications and Icons services, the test data seeder, most of Secrets Manager's server code, 441 of the 2,075 files in `src/Core` |
| `sdk-internal` | 0 | The default rule catches everything. 846 files are then un-assigned on purpose by empty-owner lines: the generated API crate, the shared end-to-end tests and test vectors, and the root lock files |

- **Some central files have no owner (FACT).** The three files named above (two that register services, and the API client) are each over a thousand lines long.
- **The docs name this problem for the server (FACT).** An architecture decision record, [`0032-break-up-core.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0032-break-up-core.md), says a "significant portion" of `Core` "has accumulated without clear ownership" and decides that new code goes into feature-scoped projects under `src/Libraries`.
- **A change that touches only unowned files (INFERENCE):** `CODEOWNERS` adds no team as a reviewer. Whether an approval is still required depends on the repo's branch settings, which are not public.

<!-- chapter: The mobile repos -->

**The answer first:** in the iOS and Android repos the default owner is one mobile team handle. A split by feature team is written in their `CODEOWNERS` files but every line of it is commented out.

- **Default owner (FACT):** `team-ios` in `bitwarden/ios`, `team-android` in `bitwarden/android`. The `.github` folder belongs to `dept-development-mobile`, and Docker files and the `.claude` folder have their own lines.
- **Platform owns nothing there at these commits (FACT):** the Platform lines exist only as comments. In iOS they name the app target, the notification and share extensions, and the `Platform` folders.
- **The folders follow the team names (FACT):** both apps are organised mainly into `Auth`, `Autofill`, `Platform`, `Tools` and `Vault`. iOS also has `Billing` folders, and Android has `data/billing`, `credentials` and `tiles` packages. The iOS docs say those folders "align with the CODEOWNERS file".

Page [1.6](1-6-mobile-apps.md) covers the mobile apps.

<!-- chapter: Sources and limits -->

**Where the contributing docs and the code differ (FACT, both read):**

- **Mobile folder ownership:** the docs say the mobile top-level folders align with `CODEOWNERS`. At these commits the team lines that name those folders are commented out, and the default rule names one mobile team handle.
- **Lines that match no file:** `CODEOWNERS` in `clients` and `server` each have a few lines that match no tracked file at these commits. One example on the server is `.github/workflows/cleanup-after-pr.yml`.

**Not checked:**

- **GitHub's settings:** whether branch rules require a code owner's review, and who is in each team. These are not public.
- **Comments at the end of a rule line:** the server file puts `# comment` after some rules. The counts assume GitHub ignores that text.
- **The Renovate config** that assigns a team to each dependency.
- **Line counts** include comments and blank lines, and include generated files unless `CODEOWNERS` removes their owner.

**How the counts were made:** a script applied GitHub's documented matching rules to `git ls-files` in each repo. It is `tools/codeowners-share.py` in this repository, and running it on the three checkouts gives the file and line counts on this page. A second agent pass, with the source open, re-checked the other claims against the code at that commit. No app was built or started.

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `ios` | `85c534c658` | 11 Dec 2026, read through GitHub on 13 Dec 2026 |
| `android` | `de421f91fa` | 11 Dec 2026, read through GitHub on 13 Dec 2026 |

**Next:** [1.5 How a change ships](1-5-how-a-change-ships.md).
