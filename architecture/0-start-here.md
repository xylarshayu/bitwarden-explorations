---
title: "How Bitwarden is built: an index"
objective: Find your way around a set of notes on how Bitwarden's public code is built, from the whole system down to single files. This page has the map, short answers to six questions, and a list of every page with the question it answers.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
repo: ios https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e
repo: android https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284
---

<!-- chapter: Start here -->

This is the index of a set of notes on how Bitwarden's public code is built. Each page answers one question, opens with the short answer and a figure, and links to the code it describes. They are one new joiner's notes, not Bitwarden's documentation, and they can be wrong.

**The short version:**

- **The set has four parts (FACT):** part 1 is the whole system and how work ships. Part 2 is the four TypeScript apps. Part 3 is the Rust library inside every app, which Bitwarden calls the SDK. Part 4 is the server.
- **The parts follow the repos (FACT):** part 2 is the `clients` repo, part 3 is `sdk-internal`, part 4 is `server`. Part 1 crosses all of them and adds the two mobile repos.
- **Part 1 is the place to begin (INFERENCE):** its pages need no knowledge of Rust, C# or the product, and the other three parts assume its outline.
- **Six common questions have a short answer on this page (FACT):** who talks to whom between processes, where a screen gets its data, how much of the code is TypeScript, Angular or Rust, what the Platform team owns, what Flight Recorder is, and how much of the server the clients depend on directly.
- **The pages describe the code on 11 Dec 2026 (FACT):** the exact commits are in the last chapter. Code that merged later is not covered.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

```callout tone=warning title="How far to trust a page"
Every page says, under its title, which commits it was read at and one of three things:

- **read from code, not run:** written by reading source at those commits. Nothing was built or started to confirm it.
- **checked against a running build:** the behaviour it describes was also watched in a running app or server.
- **corrected by a maintainer:** someone who works on that code has read it and their corrections are in.

Corrections are welcome on any page, whatever it says.
```

**The map.** Each box is one part of the set, drawn where its code runs: the apps on top, the library they all load in the middle, the server at the bottom.

```figure src=figures/0-map.svg title="The four parts of this set, drawn as the system they describe"
The apps are on top, the Rust SDK they all load is in the middle, and the server is at the bottom. Part 1 is the frame around all of it.
```

**How to read the map:**

- **The frame is part 1.** It covers what the parts do together: the product, what the server can see, one action traced through every repo, teams, shipping, the mobile apps and a glossary.
- **The top row is the six apps.** Four are TypeScript and share one repo (part 2). The iPhone and Android apps have their own repos and one page, 1.6.
- **The middle box is the Rust SDK (part 3).** Every app loads it. It holds the code for keys and encryption, and a growing share of the other logic.
- **The bottom box is the server (part 4).** Every app reaches it over HTTPS, a web request that is encrypted on the way.

<!-- chapter: Three ways in -->

**The answer first:** pick a path. Three pages give the outline in 50 minutes. The page lists further down are for looking something up.

**If you have under an hour.** These three pages give the outline of everything else:

| Read | It gives you | About |
|---|---|---|
| [1.0 The whole system on one page](1-0-the-whole.md) | Every part in one picture, built up a layer at a time, and six ideas that explain most of the code | 16 minutes |
| [1.2 The life of one secret](1-2-life-of-one-secret.md) | What is locked on the device and what the server can read. This is the reason for most of the design | 19 minutes |
| [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) | Why the folders are named as they are, and how to tell which team owns a file | 17 minutes |

**If you care most about the layer under the TypeScript apps.**  Read these in order:

| Sitting | Pages | About |
|---|---|---|
| 1. The outline | [1.0](1-0-the-whole.md), [1.2](1-2-life-of-one-secret.md), [1.4](1-4-teams-and-ownership.md), [2.0](2-0-clients-map.md) | 65 minutes |
| 2. Where data lives and how it moves | [2.1](2-1-monorepo.md), [2.5](2-5-state-and-storage.md), [2.6](2-6-how-processes-talk.md), [2.7](2-7-where-a-screen-gets-its-data.md) | 55 minutes |
| 3. Flags, logging and the SDK seam | [2.8](2-8-config-and-feature-flags.md), [2.9](2-9-sdk-from-typescript.md), [2.10](2-10-logging-and-flight-recorder.md) | 50 minutes |
| 4. The Rust side of the same things | [3.0](3-0-sdk-map.md), [3.5](3-5-ipc.md), [3.6](3-6-flight-recorder.md) | 55 minutes |
| 5. Getting a change out | [1.5](1-5-how-a-change-ships.md), [3.7](3-7-tests-and-shipping.md) | 50 minutes |

**If you have a day.** Read part 1 from 1.0 to 1.6. Then read the index page of each other part: [2.0](2-0-clients-map.md), [3.0](3-0-sdk-map.md) and [4.0](4-0-server-map.md). Each index says which of its chapters to read first. Keep the [glossary](1-7-glossary.md) open in another tab.

**Moving between pages (FACT).** Every page has links to the previous page, the next page and this index, in the bar at the top and again at the end. The button at the end of a page marks it as read. Read pages get a tick wherever they are linked, and this page counts them. The ticks are kept by the browser on this device only.

**If you are looking something up.** Use the chapter "Find a page by task" on this page, or the four page lists after it.

**Every page has the same shape (FACT):**

- **The first screen is the answer.** A page opens with "the short version", a list where each line makes sense alone.
- **The figure comes next.** Some figures are step-throughs: press Next and one part lights at a time, with a sentence about it.
- **The last chapters say how far to trust the page.** They list what was not checked, where Bitwarden's own docs and the code differ, and the commits that were read.

<!-- chapter: Six questions, answered short -->

**The answer first:** each question below has its short answer here and its evidence on the page linked under it.

**1. Which processes send messages to which?**

- **Inside one app there is a hub (FACT).** In the browser extension the hub is the background, the part of the extension with no window. In the desktop app it is the main process. A popup, or a web vault tab through the extension, can address only the extension's background.
- **Between apps the desktop app is the hub (FACT).** The extension and the CLI each start a small helper program, `desktop_proxy`, which connects to a socket the desktop app listens on. The extension and the CLI cannot reach each other.
- **Very little crosses between apps today (FACT).** The link between apps carries a version check, biometric unlock and shared unlock (not for the CLI). It carries no vault items. Biometric unlock and shared unlock do carry the user key, the key that opens an account's vault.
- **The same system is also used inside one app (FACT).** There it carries Flight Recorder log lines, from the popup to its background and from the desktop window to the main process, and in the desktop app also autotype requests from the window to the main process.
- **The code has three sets of names for two message systems (FACT).** `MessagingService` and `BroadcasterService` are old names for the current broadcast, `MessageSender` and `MessageListener`, which reaches every part of one app and gets no reply. The newer system, `IpcService` on top of the SDK's `bitwarden-ipc` crate, sends to one named receiver, can get a reply, and also works between apps. IPC means inter-process communication.
- **Many features use neither (FACT).** They use the browser's or Electron's own request and reply, because a broadcast cannot return an answer.

Evidence: [2.6 How the processes talk to each other](2-6-how-processes-talk.md) for the TypeScript side, [3.5 IPC](3-5-ipc.md) for the Rust crate.

**2. Does a screen get its data from its own process, or from another one?**

- **Three of the four TypeScript apps use their own process (FACT).** The web vault, the CLI and the desktop app's window each hold the locked items and decrypt them themselves.
- **The desktop app's main process never gets the decrypted list the window shows (FACT).** It stores the locked file. It gets readable data only for features of the operating system, such as autofill and the SSH agent.
- **The extension popup is the mixed case (FACT).** The popup is a complete app with its own copy of the SDK. But it asks the background for the list of vault items, which arrives already decrypted in an ordinary browser message.
- **Popup and background share storage (FACT).** Both read and write `chrome.storage.local` directly, so a value saved by one is seen by the other.

Evidence: [2.7 Where a screen gets its data](2-7-where-a-screen-gets-its-data.md).

**3. How much is plain TypeScript, how much is Angular, how much is Rust?**

- **The `clients` repo has about 550,000 lines of TypeScript outside tests (FACT).** 58% is in files that import nothing from Angular. 42% is in files that do.
- **Two large pieces have no Angular at all (FACT):** the shared library `libs/common`, and the CLI.
- **Rust is in two places (FACT).** About 37,000 lines sit inside the desktop app, in `desktop_native`. The SDK is about 327,000 lines in its own repo, of which about 67,000 are generated.

Evidence: [2.1 The clients repository and its libraries](2-1-monorepo.md), which draws the proportions. [3.0](3-0-sdk-map.md) has the SDK's side.

**4. What does the Platform team own in each repo?**

- **Platform is the team that owns what every other team builds on (FACT).** In Bitwarden's file of code owners, the team is `@bitwarden/team-platform-dev`.
- **In `clients`, Platform owns 7.7% of the source lines (FACT):** the state framework, messaging, the layer under each app (extension, desktop, web, CLI), logging, config, and the build setup.
- **In `sdk-internal`, Platform owns 17.2% and is the default owner (FACT):** the core crates, the bindings to TypeScript and to mobile, state, IPC, logging and sync.
- **In `server`, Platform owns 0.6% (FACT):** push, the database migrator, mail, and installing a self-hosted server.

Evidence: [1.4 Teams, and who owns what](1-4-teams-and-ownership.md), which lists the folders and how the numbers were counted.

**5. What is Flight Recorder?**

- **Flight Recorder keeps the last 1,000 log events in memory, inside the SDK (FACT).** Each running copy of the SDK keeps its own 1,000. A person with a problem can download them as a CSV file called a diagnostic report and send it to support. The web vault, the extension and the desktop app can download one. The CLI cannot.
- **Flight Recorder sends nothing on its own (FACT).** It is not telemetry. Nothing leaves the device unless the person downloads the file and shares it.
- **Part of it is behind a feature flag (FACT).** Events from Rust code are kept without the flag. Copying TypeScript log lines in, and forwarding events from the popup or the desktop window to the process that collects them, need the flag `pm-30935-flight-recorder-ts-logging`, which is off by default.
- **It is recent work, and still moving (FACT).** Collecting events across processes merged on 16 Nov 2026 in the SDK and on 8 Dec 2026 in the clients. A pull request that adds a line for each screen a person opens was an open draft on 11 Dec 2026.

Evidence: [2.10 Logging and Flight Recorder](2-10-logging-and-flight-recorder.md) for the apps, [3.6 Logging and the Flight Recorder](3-6-flight-recorder.md) for the Rust side.

**6. How much of the server do the clients depend on directly?**

- **An outline, and five contracts (INFERENCE).** The outline is which service does what. The contracts are the five places where the apps depend on exact server behaviour.
- **The five contracts (FACT that the apps depend on each one):** `GET /config`, which carries the feature flags. The token endpoint on Identity, which signs a person in. `GET /sync`, which returns the whole vault. Push, which tells an app that something changed. The headers every app sends to say what it is and which version.
- **The rest can be read when needed (INFERENCE).** `CODEOWNERS` gives the Platform team 0.6% of the server's source lines, so client-side platform work rarely changes server code. Work in an area that owns more of the server needs more of it.

Evidence: [1.4](1-4-teams-and-ownership.md), chapter "How much of the server you need". Page [4.0](4-0-server-map.md) has a chapter of the same name with a longer list.

<!-- chapter: Find a page by task -->

**The answer first:** find what you are about to do in the left column, and read the pages on its right in that order.

| You are about to | Read |
|---|---|
| Store a value, or read one that another service stored | [2.5 State and storage](2-5-state-and-storage.md) |
| Send a message from one process to another | [2.6 How the processes talk](2-6-how-processes-talk.md), then [3.5 IPC](3-5-ipc.md) |
| Find out why a screen shows stale or missing data | [2.7 Where a screen gets its data](2-7-where-a-screen-gets-its-data.md), then [1.3 One action, end to end](1-3-one-action-end-to-end.md) |
| Call the SDK from TypeScript | [2.9 The SDK, seen from TypeScript](2-9-sdk-from-typescript.md) |
| Read or change Rust in the SDK | [3.1 Reading Rust](3-1-reading-rust.md), then [3.0 The Rust SDK: a map](3-0-sdk-map.md) |
| Add a function to the SDK and use it in an app | [3.2 One Rust codebase, three languages](3-2-wasm-and-mobile.md), then [3.7 Tests and shipping](3-7-tests-and-shipping.md) |
| Put work behind a feature flag | [1.5 How a change ships](1-5-how-a-change-ships.md), then [2.8 Config and feature flags](2-8-config-and-feature-flags.md) and [4.4 Config and flags on the server](4-4-config-and-flags.md) |
| Add a log line, or read a diagnostic report | [2.10 Logging and Flight Recorder](2-10-logging-and-flight-recorder.md), then [3.6](3-6-flight-recorder.md) |
| Work in the browser extension | [2.2 The browser extension](2-2-browser-extension.md) |
| Work in the desktop app | [2.3 The desktop app](2-3-desktop.md) |
| Work in the web vault or the CLI | [2.4 The web vault and the CLI](2-4-web-and-cli.md) |
| Touch keys, locking or encryption | [1.2 The life of one secret](1-2-life-of-one-secret.md), then [3.3 Crypto and the key store](3-3-crypto-and-keys.md) |
| Follow a request into the server | [4.1 The life of one request](4-1-request-life.md) |
| Change a database table | [4.2 Data access and migrations](4-2-data-and-migrations.md) |
| Understand how other devices hear about a change | [4.3 Push and live notifications](4-3-push-and-notifications.md) |
| Find who reviews a file | [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) |
| Get a pull request merged and released | [1.5 How a change ships](1-5-how-a-change-ships.md) |
| Look up a word | [1.7 Glossary](1-7-glossary.md) |

<!-- chapter: Part 1: the whole, and how work ships -->

**The answer first:** part 1 explains how the parts fit together and how a change reaches users. It needs no Rust and no C#.

| Page | The question it answers | About |
|---|---|---|
| [1.0 The whole system on one page](1-0-the-whole.md) | What are all the parts, and how do they fit? | 16 min |
| [1.1 What Bitwarden does, and the apps people use it through](1-1-product-and-surfaces.md) | What does Bitwarden do, which apps exist, and which repo holds what? | 13 min |
| [1.2 The life of one secret: what the server can and cannot see](1-2-life-of-one-secret.md) | What can the server see, and what can it not? | 19 min |
| [1.3 One action, end to end: log in, sync, unlock, edit, and the other device updates](1-3-one-action-end-to-end.md) | What happens, and where, when someone signs in, syncs, unlocks and saves an edit? | 26 min |
| [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) | Which team owns a file, according to CODEOWNERS? | 17 min |
| [1.5 How a change ships](1-5-how-a-change-ships.md) | How does a change get from a branch to users, and what decides when they see it? | 24 min |
| [1.6 The mobile apps](1-6-mobile-apps.md) | How are the iPhone and Android apps built, and how does the SDK get into them? | 12 min |
| [1.7 Glossary: Bitwarden's words, and the ones that mean two things](1-7-glossary.md) | What does this word mean here? | 21 min |

<!-- chapter: Part 2: the TypeScript clients -->

**The answer first:** part 2 covers the `clients` repo: the web vault, the browser extension, the desktop app and the CLI, and the libraries they share.

| Page | The question it answers | About |
|---|---|---|
| [2.0 The TypeScript clients: a map](2-0-clients-map.md) | What is in the clients repo, and which chapter covers what? | 12 min |
| [2.1 The clients repository and its libraries](2-1-monorepo.md) | How much is plain TypeScript, Angular or Rust, and how are the same services put together in each app? | 12 min |
| [2.2 The browser extension](2-2-browser-extension.md) | Which separate JavaScript worlds make up the extension, and what happens when the browser stops the background? | 13 min |
| [2.3 The desktop app](2-3-desktop.md) | What does each of the two Electron processes own, and how does the extension unlock with the desktop app's fingerprint prompt? | 18 min |
| [2.4 The web vault and the CLI](2-4-web-and-cli.md) | How do the two simplest clients work, and where do they keep things? | 13 min |
| [2.5 State and storage](2-5-state-and-storage.md) | How do the clients name, read, write and wipe every stored value, and which store does each land in? | 15 min |
| [2.6 How the processes talk to each other](2-6-how-processes-talk.md) | Which message system carries what, and who can address whom? | 17 min |
| [2.7 Where a screen gets its data](2-7-where-a-screen-gets-its-data.md) | When an item appears on screen, which process decrypted it? | 13 min |
| [2.8 Config and feature flags](2-8-config-and-feature-flags.md) | How does a feature flag travel from the server to an if statement, and how does a client know which server it belongs to? | 13 min |
| [2.9 The SDK, seen from TypeScript](2-9-sdk-from-typescript.md) | How does the Rust SDK get into each client, and what runs in Rust today? | 21 min |
| [2.10 Logging and Flight Recorder](2-10-logging-and-flight-recorder.md) | Where does a log line go in each client, and what is Flight Recorder? | 17 min |

<!-- chapter: Part 3: the Rust SDK -->

**The answer first:** part 3 covers the `sdk-internal` repo, the Rust library that every app loads. It is written for a reader who knows TypeScript and has not written Rust.

| Page | The question it answers | About |
|---|---|---|
| [3.0 The Rust SDK: a map](3-0-sdk-map.md) | What is the Rust SDK, what already runs in it, and how do its crates stack up? | 15 min |
| [3.1 Reading Rust as a TypeScript person](3-1-reading-rust.md) | Which Rust idioms does the SDK lean on, seen from TypeScript? | 12 min |
| [3.2 One Rust codebase, three languages](3-2-wasm-and-mobile.md) | How does one Rust codebase become a TypeScript package and a Swift and Kotlin library? | 18 min |
| [3.3 Crypto and the key store](3-3-crypto-and-keys.md) | Where are the keys while the vault is unlocked, and how does code use a key without holding it? | 19 min |
| [3.4 State, sync and the server API](3-4-state-sync-api.md) | Where does the SDK keep data, who runs sync, and how does an SDK call reach the server? | 15 min |
| [3.5 IPC, the crate that lets Bitwarden apps talk to each other](3-5-ipc.md) | Which Bitwarden processes can message which, and what does the Rust IPC crate do? | 23 min |
| [3.6 Logging and the Flight Recorder](3-6-flight-recorder.md) | How does the SDK log, and what does the Flight Recorder keep? | 15 min |
| [3.7 Tests, and how a new SDK version reaches the apps](3-7-tests-and-shipping.md) | How is the SDK tested, and how does a merged SDK change reach the apps? | 25 min |

<!-- chapter: Part 4: the server -->

**The answer first:** part 4 covers the `server` repo, written in C#. It is written for a reader who works on the apps and needs to follow a request to the other side.

| Page | The question it answers | About |
|---|---|---|
| [4.0 The server: a map](4-0-server-map.md) | What services make up the server, and which page covers what? | 26 min |
| [4.1 The server: the life of one request](4-1-request-life.md) | What happens to one request inside the server, and how do I read the C# that handles it? | 29 min |
| [4.2 The server: data access and migrations](4-2-data-and-migrations.md) | How does the server reach its database, and why does one schema change touch so many files? | 25 min |
| [4.3 The server: push and live notifications](4-3-push-and-notifications.md) | How does the server tell a user's other devices that something changed? | 20 min |
| [4.4 The server: config and feature flags](4-4-config-and-flags.md) | What do the clients learn from the server before sign-in, and how is a feature flag defined on the server? | 23 min |
| [4.5 The server: mail](4-5-mail.md) | How does the server build and send email? | 18 min |
| [4.6 The server: cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) | What differs between Bitwarden's cloud, a self-hosted server and the commercially licensed code? | 25 min |

<!-- chapter: How these pages were made -->

**The answer first:** the pages are drafted with AI agents that I run on my own machines at home. The agents read Bitwarden's public source and its public contributing docs, and nothing else. I am reading through them and correcting as I learn the code. Nothing from inside the company is added.

**How the claims were checked (FACT):**

- **Each draft had a second pass.** A separate agent, with the source open at the commits below, re-checked the claims and the figures against the code, and the draft was corrected.
- **A second pass is not a test.** Unless a page says "checked against a running build", nothing on it was built or run.
- **The contributing docs were read first, the code second.** The docs say what Bitwarden intends. The code says what is true at that commit. Where the two differ, the page says so near its end.

**What the set does not cover (FACT):**

- **Bitwarden's private repos.** How the cloud service is deployed, and how feature flags are switched on for real users, is not in public code.
- **Most product features.** The pages explain how the code is organised, not every feature built with it.
- **The mobile apps in depth.** They have one page, 1.6.
- **Anything after 11 Dec 2026.**

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `ios` | `85c534c658` | 11 Dec 2026 |
| `android` | `de421f91fa` | 11 Dec 2026 |

**Next:** [1.0 The whole system on one page](1-0-the-whole.md).

<!-- Written by tools/build.mjs from _hub.tpl.md. Edit the template, not this file. -->
