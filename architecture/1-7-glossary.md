---
title: "Glossary: Bitwarden's words, and the ones that mean two things"
objective: Look up a word you met in the code, a pull request or another page of this set. Each entry says what the word means here in one or two plain sentences and points to the page that explains it.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

This is page 1.7 of the set, the last page of part 1. It is a page to look things up in, not to read from top to bottom. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **Read the chapter "Words that mean two things" once (FACT):** "client", "cipher", "state", "sync", "notification", "Platform" and "IPC" each name more than one thing in this codebase, and most early confusion comes from them.
- **"Cipher" means a vault item (FACT):** it is not an encryption algorithm. The product says "item", the code says "cipher".
- **A name ending in `View` is readable, and a bare name is locked (FACT):** `CipherView` holds readable fields. `Cipher` holds the same fields in encrypted form. The same pattern is used for folders, Sends and collections.
- **Team names are also folder names (FACT):** team names appear as folders in the code repos, spelled in each repo's style: `key-management` in `clients`, `KeyManagement` on the server, crates such as `bitwarden-auth` in the SDK. A path usually tells you the owner.
- **The words are grouped by where you meet them:** the product, keys and locking, the TypeScript apps, the Rust SDK, the server, and shipping. A table of abbreviations is near the end.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
Every entry on this page is a FACT unless it says INFERENCE.
```

```figure src=figures/1-7-item-names.svg title="One vault item, and the name it has at each place"
The same item has a different class name depending on whether it is readable or locked, and on where it is. The names shown are the ones the TypeScript apps use. The SDK and the server reuse several of them.
```

**How to read the figure:**

- **`CipherView` is the readable form with every field.** It exists only while the vault is unlocked and is cleared on lock. One exception: a Manifest V3 extension can write short-lived state to local storage, encrypted with a key that lasts for the browser session.
- **`CipherListView` is a shorter readable form, used for lists and search.** It leaves out the password. It does include the name, the username, the web addresses and the secret behind one-time codes. In the TypeScript apps it also includes notes and the text of custom fields. The type comes from the SDK. TypeScript has no class of its own for it.
- **`Cipher` is the locked form the app works with.** In the older format each secret field is an `EncString`, which is Bitwarden's name for one encrypted value written as text. In a newer format all the secret fields are sealed together in one value, `data`.
- **`CipherData` is the locked form as plain strings.** It is what the TypeScript apps keep in storage.
- **`CipherRequest` and `CipherResponse` are the shapes sent to and from the server.** The server's own classes are `CipherRequestModel` and `CipherResponseModel`.
- **Sending and receiving take different paths.** For an import, the app builds a `CipherRequest` from each `Cipher`. An ordinary create or edit goes through the SDK instead, which builds its own request. What comes back from a sync, a list of `CipherResponse`, becomes `CipherData` and is stored.
- **On the server, `Cipher` is a table and a class.** One row is one item. Most of the locked fields sit together in one text column, `Data`. The cipher key has its own column, `Key`.
- **The SDK uses the same three names.** `Cipher`, `CipherView` and `CipherListView` are Rust structs in [`cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-vault/src/cipher/cipher.rs), and the SDK is what turns one into another.

The TypeScript files are in [`models/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/models), one folder for each form: `view`, `domain`, `data`, `request` and `response`. A sixth folder, `api`, holds the nested parts of a response, such as `CardApi`.

<!-- chapter: Words that mean two things -->

**The answer first:** these are the words where the plain English meaning, or the meaning in another codebase, will mislead you. Each row says which meanings exist and how to tell them apart.

| Word | Meaning one | Meaning two | How to tell |
|---|---|---|---|
| **client** | One of the apps. In `clients`, `ClientType` is `web`, `browser`, `desktop` or `cli` (the server's `ClientType` also has `Mobile`), and the repo of the TypeScript apps is named `clients`. | An object from the SDK that groups its functions, as in `PasswordManagerClient`. Several SDK types are named client. | "The clients" is the apps. "An SDK client" or "the client for this user" is the object. Page [3.0](3-0-sdk-map.md) lists the four main ones. |
| **cipher** | A vault item. This is the meaning nearly everywhere. | An encryption algorithm, in general cryptography writing. | In Bitwarden code, read "item" unless the file is inside the crypto crate. |
| **vault** | The items one person can reach. | "Web vault" is the name of the web app. "Vault" is also a team. | "The vault" is data. "The web vault" is an app. `team-vault-dev` is people. |
| **state** | The TypeScript apps' framework for stored values, reached through `StateProvider`. | In the SDK, `bitwarden-state` is a separate store. "Security state" is a signed value in newer accounts. | A TypeScript file means the framework. Page [2.5](2-5-state-and-storage.md) covers it. |
| **sync** | The TypeScript apps' full download of the vault, `GET /sync`, run by a sync service. | `bitwarden-sync`, a Rust crate with its own `SyncClient` and handlers that other crates plug into. | The download in the TypeScript apps is the TypeScript one. The WASM build does not expose the SDK's `SyncClient` at this commit, though the TypeScript sync does call one SDK sync handler, for keys. Page [3.4](3-4-state-sync-api.md) covers both. |
| **notification** | Push: the server telling apps that something changed. | The Notifications service (a server process), the Notification Center (messages a user reads in the app), and the extension's notification bar (the "save this login?" prompt in a web page). | Page [4.3](4-3-push-and-notifications.md) separates the first three. |
| **Platform** | The Platform team. | A folder name (`src/platform`, `libs/platform`). Also the ordinary meaning: the browser or operating system an app runs on. | A capital P with "team" or a handle means the people. Page [1.4](1-4-teams-and-ownership.md) lists what they own. |
| **IPC** | Electron's own messages between the desktop app's two processes. | "SDK IPC": addressed, encrypted messages between contexts and between apps, written in Rust in `bitwarden-ipc`. | `ipcMain` and `ipcRenderer` are Electron. `IpcService` is SDK IPC. Page [2.6](2-6-how-processes-talk.md) covers both. |
| **SDK** | `sdk-internal`, the Rust library inside Bitwarden's own apps. | `sdk-sm`, the public Secrets Manager SDK for other developers. | Unless Secrets Manager is the subject, it is `sdk-internal`. |
| **`bw`** | The command-line tool people install, a TypeScript app in `clients/apps/cli`. | A Rust crate in the SDK repo, used for testing the SDK. | Its location. The Rust crate's README describes it as "A testing CLI". The one users install is the TypeScript app. |
| **Send** | A product feature: a link that shares a text or a file. Capital S. | The ordinary verb. | `SendService`, `SendView` and the `sends` routes are the feature. |
| **device** | One installed copy of an app that has signed in. The extension and the desktop app on one laptop are two devices. | The physical machine. | The server's `Device` table and `DeviceType` use the first meaning. |
| **key** | An encryption key: master key, user key, cipher key, organization key. | In the state framework, a `KeyDefinition` names a stored value. It has nothing to do with encryption. | The folder: `key-management` and `crypto` are encryption, `state` is storage. |
| **environment** | Which server an app talks to: one of the cloud regions (`US`, `EU`, and `Gov` in the code's list) or a self-hosted address. | Build settings such as development or production. | `EnvironmentService` is the first. Page [2.8](2-8-config-and-feature-flags.md) covers it. |
| **internal** | In `sdk-internal`: written for Bitwarden's own apps. | Not private. The repo is public and open source. | |

<!-- chapter: Product words -->

**The answer first:** these are the words in the product itself. Page [1.1](1-1-product-and-surfaces.md) explains them with a figure.

| Word | What it means |
|---|---|
| **account** | One person's sign-in. It has an email, a master password (usually) and an individual vault, and it can join organizations. |
| **individual vault** | The items that belong to one account and that only that account can open. |
| **item** | One thing stored in a vault: a login, a card, an identity, a secure note or an SSH key. Bank account, driver's license and passport types exist in the code behind a feature flag. In code: cipher. |
| **folder** | One person's own way to group items. It changes nothing about who can see them. |
| **organization** | A shared vault with members, for a family or a company. An item belongs either to one user or to one organization. |
| **collection** | A group of items inside an organization. Access is granted to collections, not to single items. |
| **member** | A person in an organization. In code and in the database: `OrganizationUser`. |
| **Send** | A link that shares one text or one file with someone who has no account. |
| **attachment** | An encrypted file attached to an item. |
| **passkey** | A sign-in credential that replaces a password. In code: FIDO2 or WebAuthn. |
| **TOTP** | The secret behind six-digit authenticator codes, stored on a login item. |
| **Password Manager** | The main product: vaults, autofill, Send, the generator. |
| **Admin Console** | The part of the web vault where an organization's admins manage members, collections and policies. |
| **policy** | A rule an organization sets for its members, such as requiring two-step login. |
| **provider** | A company that manages several customer organizations through the Provider Portal. |
| **Secrets Manager** | A separate product for secrets used by servers and developers. |
| **Authenticator** | A standalone mobile app for six-digit codes, built from the mobile repos. |
| **PAM** | Privileged Access Management, a new product that puts collections behind access rules, such as an approval, and grants access for a limited time. |
| **emergency access** | Lets a trusted contact ask to view or take over a vault after a waiting period. |
| **cloud** | The servers Bitwarden runs. The apps' list of production regions has a US region, an EU region and a `Gov` region (`bitwarden-gov.com`). |
| **self-hosted** | The same server code run by someone else on their own machines. |
| **Bitwarden lite** | A small way to self-host. ADR 0035 in the contributing docs says it "runs nine processes on one box against an operator-supplied database". The `server` build triggers its image build in the `self-host` repo (workflow `build-bitwarden-lite.yml`), which was not read. |

<!-- chapter: Keys and locking -->

**The answer first:** every word here is a key or a state of the vault. Page [1.2](1-2-life-of-one-secret.md) follows one secret through all of them, and page [3.3](3-3-crypto-and-keys.md) covers the Rust code.

| Word | What it means |
|---|---|
| **master password** | The password a person types to unlock. It is never sent to the server. |
| **KDF** | Key derivation function. A deliberately slow calculation that turns the master password into a key. Bitwarden supports PBKDF2 and Argon2id. |
| **master key** | The key the KDF produces from the master password. It is held in memory only briefly. |
| **master password hash** | A hash made from the master key and sent at login as proof of the password. |
| **user key** | A random key, one for each account. It locks the cipher keys of the account's own items, and it locks directly any item that has no cipher key. Having it in memory is what "unlocked" means. |
| **cipher key** | A random key for one item, which locks that item's fields. Older items may not have one. For an item in an organization, the organization key locks the cipher key. |
| **organization key** | The key that locks an organization's items. Each member holds a copy, encrypted to that member's public key. |
| **wrap** | To encrypt one key with another. "The user key wraps the cipher key." |
| **EncString** | One encrypted value written as text, with a type number in front, such as `2.<iv>\|<data>\|<mac>`. |
| **key store** | The place in the SDK that holds unlocked keys in named slots, so that most code can use a key without touching its bytes. |
| **V1 and V2** | Two generations of account encryption. Both are live. New registrations through the SDK get V2. |
| **logged out** | The device holds none of the account's vault data. A trusted device keeps its device key, so the person can sign in again. |
| **locked** | The device holds the account's data in encrypted form, and the user key is not in memory. |
| **unlocked** | The user key is in memory, so items can be decrypted. |
| **PIN, biometrics** | Other ways to unlock. Each is a different way to get the same user key back into memory. |
| **vault timeout** | How long an unlocked vault stays unlocked without use, and whether it then locks or logs out. |
| **trusted device** | A way for an organization's members to unlock without a master password: the device holds a key of its own. Often shortened to TDE, trusted device encryption. |
| **Key Connector** | A small server a company runs itself, which holds a key so that its users need no master password. |
| **zero knowledge** | Bitwarden's name for the rule that the server can neither read vault data nor add to it or change it (security principle P01 in the docs). The server still knows things such as your email and how many items you have. |

<!-- chapter: Words in the TypeScript apps -->

**The answer first:** most of these name a place where code runs. Part 2 explains them, starting at the [clients map](2-0-clients-map.md).

| Word | What it means |
|---|---|
| **`clients`** | The repo that holds the web vault, the browser extension, the desktop app and the CLI. |
| **`apps/`, `libs/`** | In `clients`: `apps/` has one folder for each app, and `libs/` has the shared libraries, where most of the code is. |
| **`libs/common`** | The largest shared library: services and models with no Angular in them, used by every app. |
| **context** | One JavaScript runtime with its own memory: the extension's background, one popup, one browser tab, the desktop main process, the desktop renderer, one run of the CLI. |
| **background** | The extension's long-lived context. It runs sync, holds the push connection and fills pages. |
| **service worker** | What the background is under Manifest V3. The browser can stop it and start it again at any time. |
| **Manifest V3, Manifest V2** | Two versions of the browser extension format. Chrome, Edge and Opera builds use V3. Firefox and Safari builds use V2 by default; the build scripts also have V3 variants for them. |
| **popup** | The extension's window that opens from the toolbar. It is a full Angular app that exists only while it is open. |
| **content script** | Extension code that runs inside a web page. The in-page parts of autofill are made of these. |
| **main process** | In the desktop app: the Node.js process with access to the operating system. It owns windows and files. |
| **renderer** | In the desktop app: the window, which is a browser page. The vault logic runs here. |
| **`desktop_native`** | Rust code inside the desktop app for things only native code can do, such as biometrics and the SSH agent. It is separate from the SDK, but it uses a few SDK crates. |
| **native messaging** | The browser feature that lets an extension start a local program and exchange messages with it. It is how the extension reaches the desktop app. |
| **`desktop_proxy`** | The small program the browser starts for native messaging. It passes bytes between the extension and the desktop app. |
| **state** | The apps' framework for stored values. Each value has a definition that says its name, where it is stored and when it is cleared. |
| **`StateProvider`** | The object code asks for a stored value. |
| **`MessageSender`, `MessageListener`** | The broadcast message system inside one app. A message goes to every context of that app and gets no reply. |
| **`IpcService`** | The TypeScript side of SDK IPC, the newer message system that addresses one endpoint and can get a reply. |
| **`bit-web`, `bit-browser`, `bit-desktop`, `bit-cli`** | The commercial builds of the four apps, in `bitwarden_license`. Each wraps the open source app and adds to it. |
| **`LogService`** | The one logging interface in the TypeScript apps. The shared `ConsoleLogService` implements it, and the CLI and the desktop app add their own implementations. |
| **Flight Recorder** | A buffer of recent log events, read from the SDK, which the apps can export as a CSV file named `Bitwarden-diagnostic-report-<date>.csv`. Pages [2.10](2-10-logging-and-flight-recorder.md) and [3.6](3-6-flight-recorder.md) cover it. |

<!-- chapter: Words in the Rust SDK -->

**The answer first:** these come up as soon as you open `sdk-internal`. Part 3 explains them, starting at the [SDK map](3-0-sdk-map.md). Page [3.1](3-1-reading-rust.md) teaches enough Rust to read the code.

| Word | What it means |
|---|---|
| **`sdk-internal`** | The repo of the Rust library that every Bitwarden app loads. |
| **crate** | Rust's word for a package. The repo's workspace has 73: 66 under `crates/` and 7 under `bitwarden_license/`. A few support crates under `support/` sit outside the workspace. |
| **WebAssembly, WASM** | A binary format that browsers and Node run next to JavaScript. The SDK is compiled to it for the TypeScript apps. |
| **`@bitwarden/sdk-internal`** | The npm package that carries the WebAssembly build into `clients`. A commercial variant, `@bitwarden/commercial-sdk-internal`, sits beside it in `package.json`. |
| **UniFFI** | A tool from Mozilla that generates Swift and Kotlin code for calling a Rust library. It is how the mobile apps use the SDK. |
| **bindings** | Generated code that lets one language call another. The word is used for two things: the WASM and UniFFI layers, and the HTTP client generated from the server's API description. |
| **`bitwarden-wasm-internal`, `bitwarden-uniffi`** | The two crates that expose the SDK to other languages. |
| **`PasswordManagerClient`** | The object the TypeScript apps get from the SDK (the mobile apps get the UniFFI `Client`, which wraps the same facade). It hands out smaller objects for each area, such as `vault()` and `auth()`. |
| **sub-client** | One of those smaller objects. |
| **`PureCrypto`** | A set of plain crypto functions exported from the WASM build, used by TypeScript services such as `EncryptService`. |
| **`bitwarden-api-api`, `bitwarden-api-identity`** | HTTP clients for the server, generated from the server's API description and not written by hand. |
| **`bitwarden-ipc`** | The crate behind SDK IPC. |
| **test vectors** | Saved examples of encrypted formats, kept so that a change which would stop old data from decrypting fails a test. |

<!-- chapter: Words on the server -->

**The answer first:** the server is several small services over one database. Part 4 explains it, starting at the [server map](4-0-server-map.md).

| Word | What it means |
|---|---|
| **Identity** | The service that handles sign-in and issues tokens. |
| **Api** | The main service. Most of what an app does after sign-in goes through it: reading and saving items, sync, settings. |
| **Notifications** | The service that keeps connections open to apps, so it can tell them something changed. |
| **Events** | The service that receives audit events from apps, such as "this item was viewed", for an organization's event log. |
| **Icons** | The service that fetches website icons for the apps to show beside logins. |
| **Admin, Billing** | An administration portal for whoever runs the server, and the service that receives payment events. |
| **Sso, Scim** | Commercial services for company sign-in and for creating users automatically from a company directory. |
| **access token** | A signed string Identity issues at sign-in. The app sends it with every request to prove who it is. |
| **refresh token** | A longer-lived string the app uses to get a new access token without asking for the password again. |
| **`GET /sync`** | The request that returns the whole vault, still locked, in one response. |
| **`GET /config`** | The request that returns the server's version, its settings and the feature flag values. |
| **revision date** | A timestamp on each item and on each account. Apps compare it with their own copy to see whether they are out of date. |
| **push** | The server's message to an account's other devices that something changed. It carries ids, dates and small settings (a changed policy is sent whole), never vault data. A push from Notification Center also carries the title and body of its message. |
| **controller, service, repository** | The server's usual layers: a controller handles the HTTP request, a service holds the rules, a repository reads and writes the database. |
| **command, query** | The newer style on the server: one small class for each action that changes something (a command) or reads something (a query). |
| **stored procedure** | A named piece of SQL saved inside the database. On SQL Server, the server reads and writes through these. |
| **Dapper, EF Core** | The two C# libraries the server uses to reach the database: Dapper calls stored procedures on SQL Server, and EF Core builds SQL for the other databases. |
| **migration** | A script that changes an existing database from one schema to the next. |
| **`GlobalSettings`** | The server's settings object. `SelfHosted` is the setting that switches off the cloud-only parts. |

<!-- chapter: Words about teams and shipping -->

**The answer first:** these come up in pull requests and planning. Page [1.4](1-4-teams-and-ownership.md) covers the teams and page [1.5](1-5-how-a-change-ships.md) covers shipping.

| Word | What it means |
|---|---|
| **`CODEOWNERS`** | The file in each repo that maps paths to teams. On `main` in `clients` and `server`, a pull request needs an approving review from a code owner of the files it touches. That rule is a setting of the repo on GitHub, not something in the code. Page [1.5](1-5-how-a-change-ships.md) says how it was read. |
| **team handle** | A team's GitHub name, such as `team-platform-dev`. It is what you see asked for review on a pull request. |
| **feature flag** | A named switch that the server hands to the apps. New work merges switched off, and is switched on later. |
| **LaunchDarkly** | The outside service that holds the flag values for Bitwarden's cloud. Self-hosted servers do not ask it. |
| **`main`** | The branch all work merges into, in every repo. |
| **`rc`** | The release candidate branch, cut from `main` about once a month and tested before release. |
| **squash merge** | The only merge method that `main` allows in `clients` and `server`: the pull request becomes one commit. This is a setting of the repo on GitHub. |
| **`Enforce Label`** | A required check in `clients` and `server`. It fails until the pull request has exactly one label that starts with `t:`, which says what kind of change it is, unless the label `ignore-for-release` is on. It also fails while the label `hold` or `needs-qa` is on. The logic lives in a shared workflow in `bitwarden/gh-actions`, called at `main`. Page [1.5](1-5-how-a-change-ships.md) has the details. |
| **contributing docs** | Bitwarden's engineering documentation, from the `contributing-docs` repo, published at contributing.bitwarden.com. |
| **ADR** | Architecture decision record. A short, numbered, dated document in the contributing docs that records one decision and its reasons. |
| **EDD** | Evolutionary database design. The rule that a database change must keep the previous server release working, which usually means making it in more than one step. |
| **`bitwarden_license`** | The folder in `clients`, `server` and `sdk-internal` whose contents are under Bitwarden's own licence: the Bitwarden License in `clients` and `server`, the Bitwarden Software Development Kit License in `sdk-internal`. Outside it, the default is GPL v3 in `clients`, AGPL v3 in `server`, and a choice of GPL v3 or the SDK licence in `sdk-internal`, unless a file's header says otherwise. The mobile repos have no such folder. |
| **the SDK bump** | The pull request in `clients`, opened by a bot, that moves the apps to a newer SDK build. Its title starts "Update sdk-internal to". |
| **version** | Apps and server use the year, the month and a counter, as in `2026.11.3`. |

<!-- chapter: Abbreviations -->

**The answer first:** these are short forms you will see in flag names, branch names and folder names.

| Short | Long | Note |
|---|---|---|
| **AC** | Admin Console | A team and a product area |
| **KM** | Key Management | A team |
| **SM** | Secrets Manager | A product and a team |
| **PM** | Password Manager | Also the prefix of ticket numbers in flag names, as in `pm-30935-flight-recorder-ts-logging`. INFERENCE: the number is a ticket in Bitwarden's issue tracker. The same `PM-` numbers appear in commit titles. |
| **PAM** | Privileged Access Management | A product and a team |
| **DIRT** | Data Insights and Reporting | A team |
| **TDE** | Trusted device encryption | Unlocking with a key held by the device |
| **MP** | Master password | |
| **KDF** | Key derivation function | |
| **SSO** | Single sign-on | Company login through an identity provider |
| **SCIM** | System for Cross-domain Identity Management | A standard for creating and removing users automatically |
| **2FA** | Two-factor authentication | The product calls it "two-step login" |
| **TOTP** | Time-based one-time password | Six-digit codes |
| **FIDO2, WebAuthn** | The standards behind passkeys | |
| **MV2, MV3** | Manifest V2, Manifest V3 | Browser extension formats |
| **WASM** | WebAssembly | |
| **FFI** | Foreign function interface | Calling code written in one language from another |
| **IPC** | Inter-process communication | See "Words that mean two things" |
| **ADR** | Architecture decision record | |
| **EDD** | Evolutionary database design | |
| **JWT** | JSON Web Token | The format of the access token |
| **bwpm, bwa** | Password Manager, Authenticator | Code names for the two apps in the mobile repos' build files |

<!-- chapter: Sources and limits -->

**Where each chapter's entries come from (FACT):**

- **Product words, and keys and locking:** pages [1.1](1-1-product-and-surfaces.md) and [1.2](1-2-life-of-one-secret.md), and the code.
- **Words in the TypeScript apps, the SDK and the server:** the code, and parts 2, 3 and 4 of this set. Where those pages define a word, this page uses the same meaning.
- **Teams and shipping:** pages [1.4](1-4-teams-and-ownership.md) and [1.5](1-5-how-a-change-ships.md).

**Where the contributing docs and the code differ (FACT, both read):**

- **The docs have no general glossary.** There is a glossary for passkeys ([`glossary.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/deep-dives/passkeys/glossary.md)) and a page of security definitions ([`definitions.mdx`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/security/definitions.mdx)). The security definitions page defines 18 terms, among them user, client, vault data and protected data. Its "client" includes the mobile apps.

A second agent pass, with the source open, re-checked the claims against the code at the commits below. No app was built or started. The merge and review rules of `clients` and `server`, and the shared `Enforce Label` workflow, are GitHub settings and a workflow at `main`; they were read as they stood on 13 Dec 2026, not at a pinned commit.

**Not checked:**

- **How people at Bitwarden use these words in conversation.** Every entry comes from code, docs and public repos. Some short forms in the abbreviations table may be used differently in chat.
- **The meaning of the ticket prefix in flag names.** It is marked INFERENCE in the table.
- **Vault timeout** is described from the product's settings and the names in the code. Its code path was not traced for this page.

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

**Back to:** [1.0 The whole system on one page](1-0-the-whole.md), or the [index](0-start-here.md).
