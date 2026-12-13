---
title: The whole system on one page
objective: "See every moving part of Bitwarden in one picture: six apps, the code they are built from, the Rust library inside all of them, and the server. Then learn the six ideas that explain most of the code, and find the page that goes deeper on each."
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
repo: ios https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e
repo: android https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284
---

<!-- chapter: Start here -->

This is page 1.0 of the set, the index of part 1, "The whole, and how work ships". It gives the outline. The seven pages under it fill it in. The pages of all four parts are listed on the [index](0-start-here.md).

**The short version:**

- **Six apps, three codebases, one shared library, one server (FACT):** four apps are TypeScript in one repo. Two are native mobile apps in their own repos. A Rust library, the SDK, is loaded by all six. One server, written in C#, is behind them.
- **Secrets are locked on the device (FACT):** names, usernames, passwords and notes are encrypted before they leave an app. The server stores what it is sent and holds no key that opens it.
- **An ordinary session uses three server services for its data (FACT):** Identity for signing in, Api for everything after that, and Notifications to tell your other devices that something changed. With default settings the apps also load website icons from a fourth service, Icons.
- **One app is often several programs (FACT):** the browser extension has a background and a popup. The desktop app has a main process and a window. Each one has its own memory and loads its own copy of the SDK.
- **Logic is moving from TypeScript into Rust (FACT):** today the work on keys and vault items runs in the SDK. Screens, stored state, sync and sign-in are still TypeScript.
- **Code often ships switched off (FACT):** unfinished work can merge to `main` behind a feature flag, go out in a release, and be switched on later.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

**A step-through: the whole system, built up one layer at a time.** The top half is what runs on a person's device. The lower half is the server. Each step lights the part it is about.

```stepper figure=figures/1-0-whole.svg title="Every part of Bitwarden, one layer at a time"
counter: lang | Written in
counter: repo | Repo
code: ts-apps clients apps | one folder for each of the four apps
code: libs clients libs/common/src | the largest shared library
code: mobile ios BitwardenShared | the iPhone app's main code
code: native android app/src/main | the Android app's main code
code: sdk sdk-internal crates/bitwarden-pm/src/lib.rs | the client object every app gets
code: identity server src/Identity | the sign-in service
code: api server src/Api | the main service
code: notifications server src/Notifications | the service that pushes to apps
code: db server src/Sql/dbo | tables and stored procedures
# Six apps
parts: ts-apps mobile
key: People use Bitwarden through six apps, and each one is a complete client that can sign in, unlock a vault and show it.
set: lang=TypeScript / Swift / Kotlin, repo=clients / ios / android
The web vault, the browser extension, the desktop app and the command-line tool (CLI) are TypeScript. The iPhone app is Swift and the Android app is Kotlin. Page 1.1 describes each app and what people use it for.
# Four of them are built from one set of libraries
parts: ts-apps libs
key: The four TypeScript apps are thin shells over shared libraries, so most code you change is used by all four.
set: lang=TypeScript, repo=clients
The `clients` repo has 4 app folders and 44 library folders. An app mostly decides how to store things, how to show things, and how to put the shared services together. Screens are Angular. The services under them are plain TypeScript. Part 2 covers this repo.
# The phone apps have their own code
parts: mobile native
key: The iPhone and Android apps share no source code with the TypeScript apps, or with each other.
set: lang=Swift / Kotlin, repo=ios / android
They do their own HTTP, their own storage and their own sync. They are built alike, in the same layers under different names. Page 1.6 covers them.
# One Rust library is inside all six
parts: sdk ts-apps libs mobile native
key: The SDK is the one piece of code that every app runs, which is why keys and encryption live there.
set: lang=Rust, repo=sdk-internal
The TypeScript apps load it as WebAssembly, a binary format that browsers and Node run next to JavaScript. The phone apps load it as a native library. Today it does the work on keys and on vault items. Part 3 covers it.
# Signing in goes to Identity
parts: e-login identity e-id-db db
key: Identity checks the sign-in and answers with an access token and the account's user key, still locked.
set: lang=C#, repo=server
The master password is never sent. The app sends a hash made from it. The access token is a signed string that the app then sends with every later request. The arrows in the figure leave the device as a whole: in the TypeScript apps this request is sent by TypeScript, not by the SDK. Page 1.3 follows it.
# Everything else goes to Api, already locked
parts: e-https api e-api-db db
key: Api stores and returns vault data that was encrypted on the device, and it never holds a key that opens it.
set: lang=C#, repo=server
`GET /sync` returns the whole vault in locked form. `PUT /ciphers/{id}` saves one item. ("Cipher" is the code's word for a vault item.) In the TypeScript apps the sync request is sent by TypeScript and the save is sent by the SDK. Page 1.2 shows what the server can and cannot read.
# The server tells your other devices that something changed
parts: api e-api-notif notifications e-push e-phone
key: After a save, Api sends a short message two ways, and each device that gets it then fetches the change itself.
set: lang=C#, repo=server
The message carries ids and a date, and no vault data. The first way is through Notifications, which holds an open connection to the web vault, the extension and the desktop app. A Manifest V3 extension can get Web Push from the browser instead, when the server offers it. The second way is for phones: Api hands the message to a push service outside the server, and it arrives through Apple or Google. Page 4.3 covers both.
# What the picture leaves out
parts: ts-apps libs mobile native sdk identity api notifications db
key: The figure shows the parts one ordinary session uses for its data, and leaves out the rest.
set: lang=five languages, repo=five repos
The five languages are TypeScript, Swift, Kotlin, Rust and C#. Not drawn: the Icons service, which serves the website icons in a vault list, the Events, Admin and Billing services, single sign-on, the service that holds feature flag values, email, and the link between the extension and the desktop app on one computer. The chapter "How the parts connect" lists those links.
```

<!-- chapter: Six ideas that explain most of the code -->

**The answer first:** if you hold these six ideas, most files you open will make sense. Each has its own page.

## 1. Secrets are locked on the device

- **The server stores locked values (FACT):** every name, username, password, note and web address reaches the server already encrypted.
- **Keys form a chain (FACT):** an item is locked by its own key. That key is locked by the account's user key. The user key is locked by a key rebuilt from the master password each time you unlock.
- **The chain has variations (FACT):** for an item that belongs to an organization, the organization's key takes the user key's place. An older item may have no key of its own and is then locked by the user key directly. Some accounts unlock without a master password.
- **The server still knows the shape of a vault (FACT):** your email, how many items you have, each item's type and dates.

Read page [1.2, the life of one secret](1-2-life-of-one-secret.md).

## 2. One Rust library is inside every app

- **All six apps load `sdk-internal` (FACT):** it is the only code they share.
- **The stated goal is to move nearly everything into it (FACT):** the contributing docs say "everything except presentational logic belongs in the SDK" ([`index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/sdk/index.md)).
- **The code is partway there (FACT):** in the TypeScript apps, keys, encrypting and decrypting items, saving an item to the server and unlocking run in Rust. Screens, stored state, sync, sign-in, config and autofill run in TypeScript.

Read page [3.0, the SDK map](3-0-sdk-map.md), and page [2.9, the SDK seen from TypeScript](2-9-sdk-from-typescript.md) for the split.

## 3. One app is several runtimes

- **Count runtimes, not apps (FACT):** the code's word for one JavaScript runtime with its own memory is a context. The extension has a background and a popup, plus scripts inside web pages. The desktop app has a main process and a renderer, which is its window.
- **Each context loads its own copy of the SDK (FACT):** copies share no memory. Contexts stay in step through shared storage and messages.
- **So the first question about any client code is where it runs (INFERENCE):** the same service class can behave differently in the popup and in the background.

Read page [2.0, the clients map](2-0-clients-map.md), then [2.6, how the processes talk](2-6-how-processes-talk.md) and [2.7, where a screen gets its data](2-7-where-a-screen-gets-its-data.md).

## 4. The server stores, checks access and sends hints

- **It is several small services over one database (FACT):** Identity, Api and Notifications are the three a session uses for its data.
- **It cannot do work on vault contents (FACT):** it checks who you are and what you may touch, and stores what it is sent.
- **It tells devices that something changed, not what (FACT):** a push about a vault change carries ids. The device then fetches the change with an ordinary request.

Read page [1.3, one action end to end](1-3-one-action-end-to-end.md), and part 4 starting at the [server map](4-0-server-map.md).

## 5. Shipping the code and switching it on are separate

- **Unfinished work can merge behind a feature flag (FACT):** a flag is a named switch that the server hands to the apps. The contributing docs ask each team to decide per feature whether to use one, and allow a long-lived feature branch when a flag is not possible.
- **The repos release at different times (FACT):** the server, each of the four TypeScript apps, the SDK and the two mobile apps all have their own versions. Old and new have to work together.
- **Self-hosted servers do not get flags switched on for them (FACT):** the contributing docs say flags are off there unless set in local configuration, and a feature reaches self-hosted installations when the flag is removed from the code.

Read page [1.5, how a change ships](1-5-how-a-change-ships.md).

## 6. Folders are named for teams

- **One file in each repo says who owns what (FACT):** `.github/CODEOWNERS` maps paths to teams.
- **Team names repeat as folder names (FACT):** names such as `auth`, `vault` and `platform` appear at several depths in each code repo, in that repo's casing (`Auth`, `KeyManagement` on the server). `key-management` is a folder name in `clients` and, as `key_management`, in the SDK, but not in the Android repo.
- **Platform owns the base the other teams build on (FACT):** state and storage, messaging, loading the SDK, the config service that reads feature flags, logging, and the web vault's startup code. The files where the extension, the CLI and the desktop app put their services together match no line in `CODEOWNERS`.

Read page [1.4, teams and who owns what](1-4-teams-and-ownership.md).

<!-- chapter: The parts, with sizes -->

**The answer first:** the TypeScript in `clients` is the largest body of hand-written code. The SDK is more than half its size counting generated code, and a little under half without it.

| Part | Language | Repo | Size | Start at |
|---|---|---|---|---|
| **Web vault, browser extension, desktop app, CLI, and their shared libraries** | TypeScript. Angular for the screens. | `clients` | About 550,000 lines of `.ts` outside tests | [2.0](2-0-clients-map.md) |
| **The desktop app's native code** | Rust | `clients`, in `apps/desktop/desktop_native` | About 37,000 lines | [2.3](2-3-desktop.md) |
| **The SDK** | Rust | `sdk-internal` | About 327,000 lines in 73 crates. About 67,000 of those lines are generated. | [3.0](3-0-sdk-map.md) |
| **The server** | C#, with SQL | `server` | About 232,000 lines of C# under `src/` and `bitwarden_license/src/`, and about 126,000 lines of SQL | [4.0](4-0-server-map.md) |
| **The iPhone app** | Swift | `ios` | About 164,000 lines outside tests, for the whole repo, which also holds the Authenticator app | [1.6](1-6-mobile-apps.md) |
| **The Android app** | Kotlin | `android` | About 218,000 lines outside tests, for the whole repo, which also holds the Authenticator app | [1.6](1-6-mobile-apps.md) |
| **The engineering docs** | Markdown | `contributing-docs` | | The site contributing.bitwarden.com |

**How the sizes were counted (FACT):**

- **The `clients` and SDK numbers come from page [2.1](2-1-monorepo.md),** which gives the method and the split by app.
- **The server number** counts every `.cs` file under `src/` and `bitwarden_license/src/`, so it leaves out the test projects and the `util/` folder (database migrations, the seeder and other tools). The SQL number counts every `.sql` file in the repo, which includes both the schema and the migration scripts.
- **The mobile numbers are rougher.** They count `.swift` and `.kt` files after leaving out test folders and, on iOS, files whose names mark them as tests, mocks or fixtures. Both repos also hold the Bitwarden Authenticator app, and its code is included.
- **Lines are not effort.** They include comments and blank lines. Use them for scale only.

<!-- chapter: How the parts connect -->

**The answer first:** an app talks to the server over HTTPS and hears back over a push connection. Inside an app, TypeScript calls the SDK as an ordinary function call. Apps on one computer can also talk to each other, through the desktop app.

| From | To | How | What travels | Read |
|---|---|---|---|---|
| **An app** | Identity | HTTPS | Sign-in, and renewing the access token | [1.3](1-3-one-action-end-to-end.md) |
| **An app** | Api | HTTPS, JSON | Everything else. Vault data only in locked form. | [1.3](1-3-one-action-end-to-end.md), [4.1](4-1-request-life.md) |
| **Notifications** | The web vault, the extension, the desktop app | A WebSocket that the app opens and keeps open. A Manifest V3 extension can get Web Push from the browser instead, when the server offers it. | "Something changed", with ids | [4.3](4-3-push-and-notifications.md) |
| **Api** | The phone apps | A push service outside the server, then Apple's or Google's | The same kind of message | [4.3](4-3-push-and-notifications.md) |
| **TypeScript** | The SDK | A function call into WebAssembly, in the same context | Readable items in and locked items out, and the reverse | [2.9](2-9-sdk-from-typescript.md), [3.2](3-2-wasm-and-mobile.md) |
| **The SDK** | TypeScript | Objects that TypeScript hands the SDK when it builds a client | Stored records, the user key, the access token. (Flag values go the other way: TypeScript passes them in.) | [2.9](2-9-sdk-from-typescript.md) |
| **Swift or Kotlin** | The SDK | A function call through generated bindings | The same calls as on the TypeScript side | [1.6](1-6-mobile-apps.md), [3.2](3-2-wasm-and-mobile.md) |
| **The extension's popup** | The extension's background | The browser's own messaging between extension pages | For example, the decrypted vault list | [2.7](2-7-where-a-screen-gets-its-data.md) |
| **The desktop app's window** | The desktop app's main process | Electron's messaging between its two processes | Reads and writes of the file on disk, operating system features | [2.3](2-3-desktop.md) |
| **The extension, or the CLI** | The desktop app | A small helper program the desktop app ships, then SDK IPC | Unlocking with the desktop app's biometric prompt, and a few other things. No vault items. | [2.6](2-6-how-processes-talk.md), [3.5](3-5-ipc.md) |

- **Two devices of one account have no direct link (FACT):** a change reaches the other device through the server, as a push followed by a fetch.
- **The SDK makes HTTP requests of its own (FACT):** it does not go through TypeScript's HTTP code. For those requests it asks TypeScript only for the access token, through a token provider handed to it when the client is built.
- **All rows are FACT** as read on the pages named in the last column. This table is a summary of those pages and adds nothing to them.

<!-- chapter: The pages in this part -->

**The answer first:** read 1.1 to 1.3 in order. They are the product, the encryption model and one session followed through every repo. Read the others when you need them.

| Page | The question it answers | Its main figure |
|---|---|---|
| [1.1 The product and its apps](1-1-product-and-surfaces.md) | What does Bitwarden do, which apps exist, and which repo holds what? | What one account can reach |
| [1.2 The life of one secret](1-2-life-of-one-secret.md) | What can the server see, and what can it not? | One password, from the form to the database and back, step by step |
| [1.3 One action, end to end](1-3-one-action-end-to-end.md) | What happens, in which process and which repo, when someone signs in, syncs, unlocks and saves an edit? | One session traced across the device and the server, step by step |
| [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) | Which team owns a file, and what does Platform own in each repo? | Platform's share of each repo |
| [1.5 How a change ships](1-5-how-a-change-ships.md) | How does a change get from a branch to users, and what decides when they see it? | One flagged change from branch to users, step by step |
| [1.6 The mobile apps](1-6-mobile-apps.md) | How are the iPhone and Android apps built, and how does the SDK get into them? | Saving an item in both apps, side by side |
| [1.7 Glossary](1-7-glossary.md) | What does this word mean here? | One item and its name at each place |

**Two questions that part 1 answers directly:**

- **What does the Platform team own in each repo?** Page [1.4](1-4-teams-and-ownership.md) has a chapter for each repo, with counts taken from `CODEOWNERS`.
- **How much of the server does someone working on the client side need to know?** Page [1.4](1-4-teams-and-ownership.md), chapter "How much of the server you need". The short answer is the outline and five contracts. It is marked there as a judgement, not a fact.

The other questions people ask first (who talks to whom between processes, where a screen gets its data, how much is TypeScript and how much is Rust, and what Flight Recorder is) are answered in parts 2 and 3. The [index](0-start-here.md) gives the short answer to each and links the page.

<!-- chapter: Sources and limits -->

**Where this page's claims come from (FACT):**

- **This page is a summary.** Each claim is made, with its evidence, on the page linked beside it. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.
- **The sizes** for the server and the mobile repos were counted for this page, as described under the table.

**Where the contributing docs and the code differ (FACT, both read):**

- **The goal and the present state of the SDK.** The docs state the goal that everything except presentational logic belongs in the SDK. In the TypeScript apps at these commits, sync, sign-in, stored state and config are still TypeScript. Page [2.9](2-9-sdk-from-typescript.md) lists both sides.

**Not checked:**

- **Nothing was built or run for this page.** Every claim comes from reading source.
- **How Bitwarden deploys its cloud.** The deployment code is not in the repos read for this page.
- **The mobile line counts** depend on file naming rules and may be off by a few percent.

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `ios` | `85c534c658` | 11 Dec 2026 |
| `android` | `de421f91fa` | 11 Dec 2026 |

**Next:** [1.1 The product and its apps](1-1-product-and-surfaces.md).
