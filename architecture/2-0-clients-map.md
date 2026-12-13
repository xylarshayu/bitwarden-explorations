---
title: "The TypeScript clients: a map"
objective: The one-page picture of the clients repository (web vault, browser extension, desktop app, CLI), short answers to the four big questions about it, and the way into the ten chapters that explain each part.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 of the set. [Start here](0-start-here.md) is the front door, [part 1](1-0-the-whole.md) is the whole system, [part 3](3-0-sdk-map.md) is the Rust SDK and [part 4](4-0-server-map.md) is the server.

- **One repository, four apps.** `bitwarden/clients` builds the web vault, the browser extension, the desktop app and the command-line tool (CLI). The mobile apps are separate repositories and are not in this part.
- **The apps are thin; the libraries are the product.** The four apps draw on 44 library folders under `libs/` (a few of them are build and test tooling). An app mostly decides how to store things, how to show things, and how to put the shared services together.
- **Count JavaScript contexts, not apps.** A context is one JavaScript runtime with its own memory. The extension has a background, a popup, content scripts inside web pages and a few small helper pages. The desktop app has a main process and a renderer. The web vault is one tab. The CLI is one process per command. Almost every question about this code gets easier once you ask "which context is this running in?"
- **Each context that needs the SDK loads its own copy.** The SDK is Bitwarden's Rust code compiled to WebAssembly. Six kinds of context load it: the extension's background and popup, the desktop's main process and renderer, the web tab and the CLI process. Content scripts and the extension's helper pages do not. Copies share no memory. What contexts share is storage and messages.
- **Contexts of one app share storage and talk by message.** There are two message systems under three sets of names. Only the newer one, the SDK-based IPC, crosses from one app to another. The web vault also sends a few older commands to the extension through a content script.
- **The logic is plain TypeScript, the screens are Angular, most of the secrets work is Rust.** By lines, 58% of the TypeScript is in files that import nothing from Angular.
- **The Platform team (`@bitwarden/team-platform-dev` in `CODEOWNERS`) owns the ground the other teams build on.** State and storage, messaging and IPC, config and feature flags, SDK loading, logging and Flight Recorder, and sync. Most of the files where each app creates its services have no owner in `CODEOWNERS`; the web vault's belongs to Platform.

```figure src=figures/2-0-map.svg title="Four apps, six contexts that load the SDK, one set of libraries"
Each solid box in the top row is a separate runtime. An arrow means "is built from" (top to middle), "calls" (middle to SDK) or "sends HTTPS requests to" (to the server). Content scripts do not load the SDK. The desktop's native Rust code does not load the SDK's WebAssembly, but it depends directly on three SDK crates (`bitwarden-crypto`, `bitwarden-random`, `bitwarden-sensitive-value`), which pull in seven more, all pinned in its `Cargo.toml` to an sdk-internal commit of their own.
```

<!-- chapter: Four questions, answered -->

These are the questions this part was written to answer. Each answer is the short form; the chapter named after it has the figure and the evidence.

### 1. Who talks to whom over IPC? Hub and spoke, or equals?

**Hub and spoke, twice.**

- **Inside one app there is a hub.** In the extension it is the background. On desktop it is the main process. A popup can address only its own background. A web vault tab can address the extension's background, through a content script, and nothing else. That path exists only on Manifest V3 builds with the flag `content-script-ipc-channel-framework` on, and the flag is off by default.
- **Between the extension, the CLI and the desktop app, the desktop app is the hub.** The extension and the CLI each connect through a small helper program, `desktop_proxy`, which connects to a socket the desktop main process listens on. The CLI does this at the start of every command. The extension and the CLI cannot reach each other. Safari is the exception: its extension opens no SDK IPC link to the desktop app at all, and its own native (Swift) handler answers biometric requests itself.
- **The extension's background is in turn the hub for the web vault.** A web tab never reaches the desktop app directly.
- **The "connection hubs" in the SDK's `endpoint.rs` are grouped differently from the relays in the TypeScript.** That file sorts the six kinds of context into three groups. "Host endpoints" are `BrowserBackground` and `Cli`. Its comments call them "connection hubs" and say a host is "one that manages connections for other endpoints". They are addressed as `Own` (the sender's own one) or by a numbered `Id`. "Leaf endpoints" are `Web` and `BrowserForeground`. "Singleton endpoints" are `DesktopMain` and `DesktopRenderer`. FACT for the grouping and the quotes. INFERENCE from the TypeScript transports: the grouping fits the extension's background. The CLI's transport connects to nothing but the desktop, and the desktop main process, grouped as a singleton, is the context that relays messages between the renderer and the extension or CLI.
- **Is the link between hubs a link between equals?** Not when it is opened: the extension or CLI always dials and the desktop only listens. Once open, either side can send, and what each may ask depends on the feature. Shared unlock treats the two sides as peers. Biometric unlock has a clear asker and a clear answerer.
- **Very little rides on it yet.** A version check, biometric unlock, shared unlock, Flight Recorder log lines, and autotype requests inside the desktop app (one in use, on Windows, only with the flag `windows-desktop-autotype-ga` on and `windows-desktop-autotype` off; both are off by default). No vault items. It does carry the user key, in biometric unlock replies and shared unlock messages.

Read [page 2.6, how processes talk](2-6-how-processes-talk.md). The Rust side of the same thing is in [part 3, IPC](3-5-ipc.md).

### 2. Does a screen get its data from its own process, or from a hub?

**From its own process, with one exception.**

- **Desktop, web and CLI: its own process.** On desktop that means the renderer. The main process keeps the file on disk and runs native features. It never receives the decrypted list the screens use. It is handed plaintext for native features only: for example the user key for biometric unlock and, when OS autofill is on, the id, username and one web address of every login that can be filled, plus passkey details, and, for the SSH agent, the private keys of SSH key items.
- **The extension popup is the mixed case.** The popup is a complete client with its own SDK copy: it can unlock, decrypt one item, save an edit and call the server. But the vault list comes from the background, already decrypted, in answer to one message. Each entry includes the item's notes, not only its name.
- **That message is not SDK IPC.** It is a plain `chrome.runtime.sendMessage`.
- **In the extension, no single context owns the stored data.** Popup and background both read and write `chrome.storage.local` directly. On Manifest V3 builds (Chrome, Edge, Opera) they also share `chrome.storage.session`, where the user key is kept, and only a few large in-memory values are kept by the background and served over a port. On Manifest V2 builds (Firefox and Safari by default) all in-memory state lives in the background and the popup reaches it over a port.

Read [page 2.7, where a screen gets its data](2-7-where-a-screen-gets-its-data.md) and [page 2.5, state and storage](2-5-state-and-storage.md).

### 3. How much is plain TypeScript, how much Angular, how much Rust?

| What | Lines | Share |
|---|---|---|
| TypeScript in files that import nothing from Angular | 317,023 | 58% of the TypeScript |
| TypeScript in files that import Angular | 232,598 | 42% of the TypeScript |
| Rust inside this repository (the desktop app's native code) | 37,115 | |
| Rust in the SDK repository, which reaches these clients mainly as WebAssembly | 326,688, of which 67,200 are the two generated API crates (`bitwarden-api-api`, `bitwarden-api-identity`) | |

The TypeScript rows count non-test `.ts` files (no specs, stories or type declarations) in `apps/`, `libs/` and `bitwarden_license/`. Three small folders (`e2e/`, `scripts/`, `.storybook/`) are left out. The Rust rows count every tracked `.rs` file, tests included. Other generated Rust (for example about 7,900 lines of protobuf code in the Keeper importer) is not in the 67,200.

- **`libs/common` and the CLI contain no Angular at all.** The same service classes run in the background, the CLI and the desktop main process with no framework around them.
- **Most of the work on secrets runs in the SDK's Rust today.** Keys, encrypting and decrypting vault items, the vault item server calls, unlock, key rotation, generators. Passkeys are an exception: they are created and signed in TypeScript with the browser's own crypto. Screens, state, sync, the login flow up to its key step, config and autofill are TypeScript.

Read [page 2.1, the monorepo](2-1-monorepo.md) for the counts and [page 2.9, the SDK from TypeScript](2-9-sdk-from-typescript.md) for the Rust and TypeScript split.

### 4. What is Flight Recorder?

**A record of the last 1,000 log events, kept in memory inside the SDK, that a user of the extension, the desktop app or the web vault can download as a CSV and send to support.** The CLI keeps a record but cannot export it.

- **It is not telemetry.** No client code sends it to a server. It leaves the device only as the CSV the user downloads.
- **Rust events and TypeScript log lines share one buffer per context.**
- **One context per app collects for the others,** over the SDK-based IPC: the extension's background and the desktop's main process. That is what [sdk-internal #1614](https://github.com/bitwarden/sdk-internal/pull/1614) and [clients #24805](https://github.com/bitwarden/clients/pull/24805) added.
- **Part of it is behind a flag that is off by default.** Copying TypeScript lines in and forwarding between contexts need `pm-30935-flight-recorder-ts-logging`.
- **[clients #25458](https://github.com/bitwarden/clients/pull/25458) was an open draft in December 2026.** It would add a line for each screen the user navigates to.

Read [page 2.10, logging and Flight Recorder](2-10-logging-and-flight-recorder.md). The Rust crate is covered in [part 3, Flight Recorder](3-6-flight-recorder.md).

<!-- chapter: The ten chapters -->

Each chapter opens with a short version and a figure, and stands alone. This order goes from the ground up; pages 2.6, 2.7 and 2.10 answer questions 1, 2 and 4 most directly, and chapters 1 and 9 answer question 3.

| Chapter | What it answers | Its main figure |
|---|---|---|
| [1. The monorepo](2-1-monorepo.md) | What is in the repository, what may import what, how big each part is, and the seven places where services are created | Proportions of TypeScript, Angular and Rust |
| [2. The browser extension](2-2-browser-extension.md) | The extension's contexts, Manifest V2 and V3, and how autofill gets a password into a page | One autofill, step by step |
| [3. The desktop app](2-3-desktop.md) | Main process and renderer, the native Rust code, biometrics, and native messaging to the extension | The extension unlocking with the desktop's biometric prompt, step by step |
| [4. Web vault and CLI](2-4-web-and-cli.md) | How a single tab and a single short-lived process each run the same services | A CLI session surviving from one process to the next |
| [5. State and storage](2-5-state-and-storage.md) | How every value is named, where it is kept in each app, and how two contexts see one update | One update written in the popup and seen in the background |
| [6. How processes talk](2-6-how-processes-talk.md) | The message systems, who can address whom, and the link between apps | Who can address whom over SDK IPC |
| [7. Where a screen gets its data](2-7-where-a-screen-gets-its-data.md) | One list, one item and one save, traced in the popup and on desktop | The popup's list, item and save |
| [8. Config and feature flags](2-8-config-and-feature-flags.md) | What the server tells a client, how a flag reaches an `if`, and how a client knows its server | One flag from the rules to an `if` statement |
| [9. The SDK from TypeScript](2-9-sdk-from-typescript.md) | How the WebAssembly is loaded, how SDK clients are built and replaced, and what is Rust versus TypeScript today | The life of one account's SDK client |
| [10. Logging and Flight Recorder](2-10-logging-and-flight-recorder.md) | Where a log line goes, and how the recorder gathers lines from several contexts | One log line from the call to the CSV |

**If there is time for only three:** page 2.6, then 2.5, then 2.9. Those three are the seams between contexts.

<!-- chapter: Words used in this part -->

| Word | Meaning here |
|---|---|
| Context | One JavaScript runtime with its own memory: the extension's background, one popup, one content script in a page, one browser tab, the desktop main process, the desktop renderer, one CLI run |
| Background | The extension's long-lived context. A service worker under Manifest V3, a hidden page under Manifest V2. |
| Popup | The extension's window that opens from the toolbar. A full Angular app that exists only while open. |
| Content script | Extension code injected into a web page. It can see the page and can message the background. |
| Main process, renderer | The two halves of an Electron app. Main is Node.js with access to the operating system. The renderer is the window, a browser page. |
| Cipher | The code's word for one vault item: a login, card, identity, secure note or SSH key. Bank account, driver's licence and passport types also exist, behind a flag that is off by default. |
| State | The clients' own framework for saved values. Every value has a named definition and a storage location. |
| SDK | Bitwarden's shared Rust code. For these clients it is mainly WebAssembly in an npm package. The desktop's native code also compiles a few SDK crates directly (three direct dependencies). |
| SDK client | An object from the SDK that groups its functions. One global client, and at most one per logged-in account. |
| IPC | Messages between contexts. "SDK IPC" is the newest system, written in Rust in the SDK. |
| Feature flag | A named value the server sends to turn a feature on or off |
| Lock, unlock | Locked: the vault is on the device but the key to decrypt it is not in memory. Unlocking produces the key, most often from a master password, PIN or biometrics. A passkey, Key Connector, shared unlock from another app, or a saved never-lock key can also do it. |

<!-- chapter: Where is what -->

On GitHub: [bitwarden/clients at 707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84). Three files to open first, one per kind of app: [`main.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/main.background.ts), [`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts) and [`service-container.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts).

```filetree
. apps/
.   browser/src/ -- the extension
.     background/main.background.ts -- everything the background creates; the place to start
.     popup/ -- the popup's Angular app
.     autofill/ -- content scripts and the autofill logic, the largest code folder
.     platform/ -- the extension's own storage, messaging and IPC pieces
.   desktop/src/ -- the Electron app
.     main.ts -- everything the main process creates
.     app/ -- the renderer's Angular app
.     platform/ -- preload scripts, storage, IPC
.   desktop/desktop_native/ -- the desktop's Rust: biometrics, SSH agent, autotype, desktop_proxy
.   web/src/app/ -- the web vault
.   cli/src/ -- the bw command
.     service-container/service-container.ts -- everything the CLI creates
. libs/
.   common/src/ -- shared services, models and server calls; no Angular
.     platform/ -- most of the older Platform code: config, sync, SDK loading, IPC, notifications
.   angular/src/services/jslib-services.module.ts -- the shared list of providers for the three apps with screens
.   state/ state-internal/ storage-core/ -- the state framework
.   messaging/ -- MessageSender and MessageListener
.   logging/ logging-angular/ -- LogService and the Flight Recorder bridge
.   components/ -- the design system
.   vault/ auth/ key-management/ tools/ ... -- feature code owned by the feature teams
. bitwarden_license/ -- the commercial builds and licensed features
. package.json -- workspaces, scripts and the pinned SDK version
. tsconfig.base.json -- where the repository's own @bitwarden/* imports lead
. .github/CODEOWNERS -- which team owns which folder
```

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, server `98d3ed2bdc`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026. Each chapter repeats the commits it used.

**How to read the claims.** Everything in this part is FACT (read in the code at those commits) unless marked INFERENCE. Counts of lines, files and call sites come from text searches at those commits and are stated with the rule used.

**How it was checked.** A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not read or not verified, across the whole part.**

- **Nothing was run.** No app was built or started for this part. Every statement about behaviour comes from reading code.
- **The mobile apps.** They are separate repositories.
- **What production serves.** Flag defaults are the ones written in the client code. Which flags Bitwarden's servers turn on was not checked.
- **Chapter 9 measured an older SDK build.** Package sizes and type counts there are from build 1321 of `@bitwarden/sdk-internal`; `package.json` pins 1332.
- **Safari.** The Safari extension's native wrapper was not read beyond what the TypeScript shows.
- **Each chapter's own list.** Every chapter ends with the items it did not check.
