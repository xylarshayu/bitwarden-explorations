# The architecture pages

Each file here is the source of one page. On GitHub the text and the links between pages work, and each figure or step-through diagram shows as a block of plain text. They are drawn in the rendered pages, which `node tools/build.mjs` writes to `site/`. The figures themselves are the SVG files in `figures/`.

The index page is [0-start-here.md](0-start-here.md). Every page says under its title which commits it was read at and how far it was checked.

`0-start-here.md` and this file are written by the build from `_hub.tpl.md` and the page list, so changes go there.

## Part 1: the whole, and how work ships

| Page | The question it answers |
|---|---|
| [1.0 The whole system on one page](1-0-the-whole.md) | What are all the parts, and how do they fit? |
| [1.1 What Bitwarden does, and the apps people use it through](1-1-product-and-surfaces.md) | What does Bitwarden do, which apps exist, and which repo holds what? |
| [1.2 The life of one secret: what the server can and cannot see](1-2-life-of-one-secret.md) | What can the server see, and what can it not? |
| [1.3 One action, end to end: log in, sync, unlock, edit, and the other device updates](1-3-one-action-end-to-end.md) | What happens, and where, when someone signs in, syncs, unlocks and saves an edit? |
| [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) | Which team owns a file, according to CODEOWNERS? |
| [1.5 How a change ships](1-5-how-a-change-ships.md) | How does a change get from a branch to users, and what decides when they see it? |
| [1.6 The mobile apps](1-6-mobile-apps.md) | How are the iPhone and Android apps built, and how does the SDK get into them? |
| [1.7 Glossary: Bitwarden's words, and the ones that mean two things](1-7-glossary.md) | What does this word mean here? |

## Part 2: the TypeScript clients

| Page | The question it answers |
|---|---|
| [2.0 The TypeScript clients: a map](2-0-clients-map.md) | What is in the clients repo, and which chapter covers what? |
| [2.1 The clients repository and its libraries](2-1-monorepo.md) | How much is plain TypeScript, Angular or Rust, and how are the same services put together in each app? |
| [2.2 The browser extension](2-2-browser-extension.md) | Which separate JavaScript worlds make up the extension, and what happens when the browser stops the background? |
| [2.3 The desktop app](2-3-desktop.md) | What does each of the two Electron processes own, and how does the extension unlock with the desktop app's fingerprint prompt? |
| [2.4 The web vault and the CLI](2-4-web-and-cli.md) | How do the two simplest clients work, and where do they keep things? |
| [2.5 State and storage](2-5-state-and-storage.md) | How do the clients name, read, write and wipe every stored value, and which store does each land in? |
| [2.6 How the processes talk to each other](2-6-how-processes-talk.md) | Which message system carries what, and who can address whom? |
| [2.7 Where a screen gets its data](2-7-where-a-screen-gets-its-data.md) | When an item appears on screen, which process decrypted it? |
| [2.8 Config and feature flags](2-8-config-and-feature-flags.md) | How does a feature flag travel from the server to an if statement, and how does a client know which server it belongs to? |
| [2.9 The SDK, seen from TypeScript](2-9-sdk-from-typescript.md) | How does the Rust SDK get into each client, and what runs in Rust today? |
| [2.10 Logging and Flight Recorder](2-10-logging-and-flight-recorder.md) | Where does a log line go in each client, and what is Flight Recorder? |

## Part 3: the Rust SDK

| Page | The question it answers |
|---|---|
| [3.0 The Rust SDK: a map](3-0-sdk-map.md) | What is the Rust SDK, what already runs in it, and how do its crates stack up? |
| [3.1 Reading Rust as a TypeScript person](3-1-reading-rust.md) | Which Rust idioms does the SDK lean on, seen from TypeScript? |
| [3.2 One Rust codebase, three languages](3-2-wasm-and-mobile.md) | How does one Rust codebase become a TypeScript package and a Swift and Kotlin library? |
| [3.3 Crypto and the key store](3-3-crypto-and-keys.md) | Where are the keys while the vault is unlocked, and how does code use a key without holding it? |
| [3.4 State, sync and the server API](3-4-state-sync-api.md) | Where does the SDK keep data, who runs sync, and how does an SDK call reach the server? |
| [3.5 IPC, the crate that lets Bitwarden apps talk to each other](3-5-ipc.md) | Which Bitwarden processes can message which, and what does the Rust IPC crate do? |
| [3.6 Logging and the Flight Recorder](3-6-flight-recorder.md) | How does the SDK log, and what does the Flight Recorder keep? |
| [3.7 Tests, and how a new SDK version reaches the apps](3-7-tests-and-shipping.md) | How is the SDK tested, and how does a merged SDK change reach the apps? |

## Part 4: the server

| Page | The question it answers |
|---|---|
| [4.0 The server: a map](4-0-server-map.md) | What services make up the server, and which page covers what? |
| [4.1 The server: the life of one request](4-1-request-life.md) | What happens to one request inside the server, and how do I read the C# that handles it? |
| [4.2 The server: data access and migrations](4-2-data-and-migrations.md) | How does the server reach its database, and why does one schema change touch so many files? |
| [4.3 The server: push and live notifications](4-3-push-and-notifications.md) | How does the server tell a user's other devices that something changed? |
| [4.4 The server: config and feature flags](4-4-config-and-flags.md) | What do the clients learn from the server before sign-in, and how is a feature flag defined on the server? |
| [4.5 The server: mail](4-5-mail.md) | How does the server build and send email? |
| [4.6 The server: cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) | What differs between Bitwarden's cloud, a self-hosted server and the commercially licensed code? |

<!-- Written by tools/build.mjs. Edit the script, not this file. -->
