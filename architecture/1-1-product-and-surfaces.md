---
title: What Bitwarden does, and the apps people use it through
objective: Learn the product's own words before reading its code. What a vault holds, which products sit on top of it, which apps people use, which repo each app lives in, and how the cloud and self-hosted servers differ.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

This is page 1.1 of the set. It covers the product and its vocabulary, with pointers into the code. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **One account, two kinds of vault (FACT):** an account has an individual vault that only its owner can open, unless the owner grants a trusted contact emergency access, or an organization the owner belongs to uses account recovery to reset the owner's password. It can also join organizations, which are shared vaults for a family or a company.
- **Everything stored is an item, and the code calls an item a "cipher" (FACT):** logins, cards, identities, secure notes and SSH keys are all rows of one table, told apart by a type number.
- **Six apps, three codebases (FACT):** the web vault, browser extension, desktop app and command-line tool live in one TypeScript repo, `clients`. The iPhone and Android apps each have their own repo and their own language.
- **One Rust library sits inside all six (FACT):** `sdk-internal` holds the encryption and a growing share of the logic. Every app loads it.
- **One server, run two ways (FACT):** Bitwarden runs it as a cloud service in the US and the EU. Anyone can also run it themselves from the same code.
- **Paid features are in the same repos (FACT):** code under a `bitwarden_license` folder has a commercial licence. Everything else is open source.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

```figure src=figures/1-1-account.svg title="What one account can reach"
An account owns an individual vault and can join organizations. Folders are a personal way to group items, while collections decide who in an organization can reach which items.
```

**Three things the figure is careful about:**

- **Folders and collections are different things (FACT):** a folder belongs to one user and changes nothing about access. A collection belongs to an organization and is where access is granted.
- **An item has one owner (FACT):** either a user or an organization. Moving an item into an organization changes its owner, and changes which key locks it.
- **Your folders can hold shared items too (FACT):** the folder an item sits in is stored per user, so two members can file the same shared item in different folders.

<!-- chapter: What a vault holds -->

**The answer first:** a vault is a list of items. Each item has a type, some fields, and optional extras such as attachments. The server keeps all types in one table, `Cipher`, and the apps keep them in one model, `CipherView`.

**Item types (FACT, [`cipher-type.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/enums/cipher-type.ts)):**

| Number | Name in code | What it is |
|---|---|---|
| 1 | `Login` | A saved sign-in: username, password, web addresses, a one-time-code seed, passkeys |
| 2 | `SecureNote` | Free text |
| 3 | `Card` | A payment card |
| 4 | `Identity` | Personal details used to fill forms: name, address, ID numbers |
| 5 | `SshKey` | An SSH key pair. The desktop app can serve it to `ssh` as an agent. |
| 6 | `BankAccount` | A bank account. New, behind a feature flag that is off by default. |
| 7 | `DriversLicense` | A driver's licence. New, behind the same flag. |
| 8 | `Passport` | A passport. New, behind the same flag. |

The same eight numbers appear in the server and in the Rust SDK. The flag is `pm-32009-new-item-types`.

**The other things in a vault, one line each (FACT):**

| Thing | What it is |
|---|---|
| **Folder** | A personal group of items. Only its owner sees it. |
| **Organization** | A shared vault with members. Roles are Owner, Admin, User and Custom. |
| **Collection** | A group of items inside an organization. Members and groups are given access to collections, not to single items. |
| **Send** | A link that shares one text, one file or one vault item with someone who has no account. |
| **Attachment** | An encrypted file attached to an item |
| **Passkey** | A sign-in credential that replaces a password. Bitwarden stores it on a Login item and can answer a website's passkey request. In code: FIDO2 or WebAuthn. |
| **TOTP** | The secret behind authenticator codes. Stored on a Login item. The app computes the codes. |
| **Generator** | Makes passwords, passphrases and usernames, including email aliases through outside forwarding services |
| **Emergency access** | Lets a trusted contact ask to view or take over a vault after a waiting period |
| **Vault health reports** | Reports over the items you can see: weak, reused and exposed passwords, unsecured websites, missing two-step login, and similar. The exposed-password check sends only the first five characters of a password hash to an outside service. |
| **Import and export** | Reads vault files from other password managers, and writes Bitwarden's own |

- **Trash and archive are dates (FACT):** `deletedDate` and `archivedDate` are fields of `CipherView` in [`cipher.view.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/models/view/cipher.view.ts). A deleted item is an item with a date set, until it is purged. The deleted date belongs to the item. The archived date is stored per user on the server, so one member archiving a shared item does not archive it for the others.
- **Each item can carry its own key (FACT):** the optional `key` field. Page [1.2](1-2-life-of-one-secret.md) follows it.

<!-- chapter: The products built on the vault -->

**The answer first:** Password Manager is the main product and most of the code. The others reuse its accounts, organizations and encryption.

| Product | What it is | Where most of its code is |
|---|---|---|
| **Password Manager** | Individual and shared vaults, autofill, Send, the generator | Everywhere: all three code repos and both mobile repos |
| **Admin Console** | Where an organization's admins manage members, groups, collections, policies and event logs | Web vault only |
| **Provider Portal** | Lets a managed service provider run many customer organizations | Web vault only, commercial licence |
| **Secrets Manager** | Secrets for servers and developers: projects, secrets, machine accounts | Web vault for the screens. A separate repo, `sdk-sm`, for its `bws` command-line tool. |
| **Single sign-on and SCIM** | Company login through an identity provider, and automatic user provisioning | Server services under `bitwarden_license`, plus setup screens in the commercial web vault. The single sign-on sign-in flow itself is open source code shared by the apps |
| **Privileged Access Management** | Time-limited access to a shared item, with approval when a rule asks for it, and rotation of the credential. New, behind a flag. | All three code repos, mostly commercial licence |
| **Authenticator** | A standalone app for one-time codes | Inside the two mobile repos |

**Products that are separate and not in these repos (FACT from repo listings, not read):**

- **Passwordless.dev:** a passkey service for other developers' sites. Its own server and SDK repos.
- **Key Connector:** a small service a company runs itself, so that its users can unlock without a master password.
- **Directory Connector:** a tool that copies users and groups from a company directory into an organization.

<!-- chapter: The apps -->

**The answer first:** people reach Bitwarden through six apps. Four are built from the `clients` repo and share most of their TypeScript. Two are native mobile apps in their own repos. All six load the same Rust SDK.

| App | Who uses it | Built with | Code |
|---|---|---|---|
| **Web vault** | Everyone. The Admin Console, billing pages and vault health reports are here. | Angular | `clients/apps/web` |
| **Browser extension** | People filling logins in a browser | Angular for its pages, plain TypeScript for its background and the scripts it puts into web pages | `clients/apps/browser` |
| **Desktop app** | People who want fingerprint unlock, an SSH agent, or a passkey provider on their computer | Electron and Angular, with native modules in Rust | `clients/apps/desktop` |
| **CLI** (`bw`) | People who script, and automation | Plain TypeScript on Node. No Angular. | `clients/apps/cli` |
| **iPhone and iPad app** | Phone users | Swift | `bitwarden/ios` |
| **Android app** | Phone users | Kotlin | `bitwarden/android` |

**Things worth knowing about each (FACT):**

- **The extension is two builds in one folder.** Chrome, Edge and Opera builds use Manifest V3, the newer extension format, where the background is a service worker. Firefox and Safari builds use Manifest V2 by default, where the background is a hidden page (the build scripts also have Manifest V3 variants for both). Page [2.2](2-2-browser-extension.md) covers this.
- **The desktop app has a second Rust codebase.** `apps/desktop/desktop_native` is a Rust workspace of its own, for things only native code can do: biometrics, the SSH agent, typing into other windows, and a small helper program that connects the browser extension to the desktop app. It is separate from the SDK.
- **The CLI can also be a local web server.** `bw serve` starts an HTTP API for scripts, on `localhost:8087` by default.
- **The mobile apps contain two products.** Each mobile repo builds both Password Manager and Authenticator. Page [1.6](1-6-mobile-apps.md) covers them.

**How the code names an app (FACT):**

| Name | Values | What it answers |
|---|---|---|
| `ClientType` | `web`, `browser`, `desktop`, `cli` in the clients repo. The server's own list adds `Mobile` and `All`. | Which family of app is this? |
| `DeviceType` | 28 numbered values, such as `ChromeExtension`, `MacOsDesktop`, `LinuxCLI`, `iOS` | Exactly which build on which platform? |

Requests from the four apps in `clients` carry both, in headers: `Device-Type` holds the number and `Bitwarden-Client-Name` holds the family name. A third header, `Bitwarden-Client-Version`, holds the app's version. Server code often maps `Device-Type` to a family itself (`DeviceTypes.ToClientType`). The list of your devices is saved at sign-in, from the sign-in request. The enums are in [`index.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/client-type/src/index.ts) and [`device-type.enum.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/device-type.enum.ts), and on the server in [`DeviceType.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/Clients/DeviceType.cs).

<!-- chapter: Which repo holds what -->

**The answer first:** four repos hold most of what this set covers. `clients` holds four apps and the shared TypeScript. `sdk-internal` holds the Rust library. `server` holds every server-side service. `contributing-docs` holds the engineering docs.

<!-- tabs:start -->
<!-- tab: clients -->

```filetree
clients/ -- TypeScript monorepo. Open source (GPL) unless under bitwarden_license.
  apps/ -- the four apps that ship
    web/ -- the web vault, Angular
    browser/ -- the browser extension, both manifest versions, and the Safari wrapper
    desktop/ -- the Electron app
      desktop_native/ -- a separate Rust workspace for native features
    cli/ -- the bw command-line tool
  libs/ -- 44 folders of shared code (50 Nx projects). Most of the code is here.
    common/ -- the largest: services, models and state shared by every app
    angular/ -- Angular-only shared code
    components/ -- the design system's building blocks
    platform/ -- the Platform team's public API, per its README
    state/ -- the stored-state framework
    vault/ auth/ key-management/ tools/ -- one folder per product area
  bitwarden_license/ -- commercial code: an overlay for each app, plus Secrets Manager and PAM
  e2e/ -- Playwright end-to-end tests, first added in October 2026
  package.json nx.json -- one set of dependencies for the whole repo, built with Nx
```

Page [2.1](2-1-monorepo.md) goes through this repo properly, including how much of it is Angular and how much is plain TypeScript.

<!-- tab: sdk-internal -->

```filetree
sdk-internal/ -- Rust workspace. The library inside every app.
  crates/ -- 66 crates. A crate is Rust's word for a package.
    bitwarden-crypto/ -- keys and encryption
    bitwarden-core/ -- the client object, login state, HTTP setup
    bitwarden-vault/ -- items: encrypt, decrypt, create, edit
    bitwarden-api-api/ -- HTTP client generated from the server's API description
    bitwarden-wasm-internal/ -- the build for TypeScript apps (WebAssembly)
    bitwarden-uniffi/ -- the build for the mobile apps
    bw/ -- a command-line tool used for testing the SDK
  bitwarden_license/ -- commercial crates: Secrets Manager, PAM
  e2e/ -- tests that run through the Kotlin, Swift and WebAssembly builds
  test-vectors/ -- saved examples of encrypted formats, so old data keeps decrypting
  Cargo.toml -- the workspace definition
```

Page [3.0](3-0-sdk-map.md) is the map of this repo.

<!-- tab: server -->

```filetree
server/ -- C# on .NET. Open source (AGPL) unless under bitwarden_license.
  src/ -- the services and their shared code
    Api/ -- the main REST API
    Identity/ -- login and tokens
    Notifications/ -- keeps connections open to push changes to apps
    Events/ EventsProcessor/ -- receives and stores audit events
    Icons/ -- fetches website icons
    Admin/ Billing/ -- internal portal, and payment webhooks
    Core/ -- shared logic used by all of the above
    Infrastructure.Dapper/ Infrastructure.EntityFramework/ -- two data layers: stored procedures for SQL Server, an ORM for the other databases
    Sql/ -- the SQL Server schema: tables and stored procedures
    Libraries/ -- newer small libraries being split out of Core
  bitwarden_license/ -- commercial services: single sign-on, SCIM, PAM
  util/ -- tools and helper images: database migrations, the self-host installer (Setup), Nginx, a seeder for test data
  test/ -- unit and integration tests, one project per service
  dev/ -- files for running the server locally
  AppHost/ -- starts the whole local stack with one command (.NET Aspire)
```

Page [4.0](4-0-server-map.md) is the map of this repo.

<!-- tab: contributing-docs -->

```filetree
contributing-docs/ -- the source of contributing.bitwarden.com
  docs/
    getting-started/ -- how to set up each repo
    architecture/ -- how things are meant to be built
      adr/ -- architecture decision records: numbered, dated decisions
      deep-dives/ -- longer explanations of single features
      clients/ sdk/ server/ mobile-clients/ -- one section per codebase
      security/ cryptography/ -- principles, definitions, requirements
    contributing/ -- process: pull requests, code style, testing, feature flags
```

Read these docs for intent. Where a doc and the code disagree, the code is what runs today. Each page in this set lists the disagreements it found.

<!-- tabs:end -->

**Other public repos you will see named (FACT from the public repo list, 13 Dec 2026, not read):**

| Repo | What it is |
|---|---|
| `ios`, `android` | The mobile apps |
| `sdk-swift` | The Swift package the iOS app gets the SDK from |
| `sdk-sm` | The public Secrets Manager SDK and `bws` tool |
| `self-host` | Install scripts and the single-container "Bitwarden lite" image |
| `helm-charts` | Kubernetes deployment |
| `gh-actions` | Shared CI steps used by every repo's workflows |
| `key-connector`, `directory-connector` | The two company-run tools named earlier |

<!-- chapter: Open source and commercial code -->

**The answer first:** each code repo is open source by default and has one folder, `bitwarden_license`, under a commercial licence. The build can include or leave out that folder, so every app has two flavours.

| Repo | Default licence | Under `bitwarden_license` |
|---|---|---|
| `clients` | GPL 3.0 | An overlay for each app (`bit-web`, `bit-browser`, `bit-desktop`, `bit-cli`), shared `bit-common`, Secrets Manager, PAM |
| `server` | AGPL 3.0 | `Commercial.Core`, single sign-on, SCIM, PAM services |
| `sdk-internal` | GPL 3.0 or the Bitwarden SDK licence, your choice | Secrets Manager, PAM and other commercial crates |

- **Open source code must not import commercial code (FACT):** the dependency runs one way. In `clients`, a lint rule stops `libs` from importing `bitwarden_license` code. In the SDK, a marker crate makes the build fail if a commercial crate leaks into a build made with the non-commercial check (`--cfg bitwarden_ensure_non_commercial`).
- **CI builds both flavours of every app (FACT):** the build scripts have a `bit` variant for each app, and the build workflows run both. The web vault for Bitwarden's cloud is built only from the commercial flavour ([`build-web.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/build-web.yml)). INFERENCE: the other apps reach the stores as the commercial flavour too. Which flavour is submitted is not in the public repos.
- **Two npm packages carry the SDK (FACT):** `@bitwarden/sdk-internal` and `@bitwarden/commercial-sdk-internal`, both pinned in [`package.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/package.json).

<!-- chapter: Cloud regions and self-hosting -->

**The answer first:** an app needs eight web addresses to talk to a cloud server. For Bitwarden's cloud they are built in, one set per region. For a self-hosted server the user types one base address and the app derives the rest, or the user sets addresses one by one.

**The addresses of the US cloud (FACT, [`default-environment.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/default-environment.service.ts)):**

| Purpose | Address | Server project behind it |
|---|---|---|
| Web vault | `vault.bitwarden.com` | Static files of `apps/web` |
| API | `api.bitwarden.com` | `Api` |
| Login | `identity.bitwarden.com` | `Identity` |
| Push | `notifications.bitwarden.com` | `Notifications` |
| Audit events | `events.bitwarden.com` | `Events` |
| Website icons | `icons.bitwarden.net` | `Icons` |
| Send links | `send.bitwarden.com` | The web vault |
| User provisioning (SCIM) | `scim.bitwarden.com` | `Scim`, commercial |

- **There are three built-in regions (FACT):** US (`bitwarden.com`), EU (`bitwarden.eu`) and a US government region (`bitwarden-gov.com`) that is hidden behind a feature flag. INFERENCE: an account lives in one region, because each region is a separate set of servers and no code to move an account between them was found.
- **Self-hosted uses paths, not hostnames (FACT):** from a base address such as `https://vault.example.com`, the app uses `/api`, `/identity`, `/notifications`, `/events` and `/icons`.
- **The server is one image per service (FACT):** the server's CI builds a container image for each server project in the table, plus helpers such as Nginx, Setup and the database. The web vault image is built by the `clients` repo's CI. Self-hosters run the images together with a generated Docker Compose file, or use "Bitwarden lite", which runs the services on one box (ADR 0035 mentions it. The image itself is in the `self-host` repo, which was not read).
- **The same server code behaves differently when self-hosted (FACT):** a setting, `SelfHosted`, switches off cloud-only parts. Two that matter to client work: push goes straight to Notifications over HTTP with no queue (push to phones can be relayed through Bitwarden's cloud when configured), and feature flags cannot be fetched from the flag service. Page [1.5](1-5-how-a-change-ships.md) explains what that means for shipping a feature.

<!-- chapter: Version numbers -->

**The answer first:** apps and server use the date as the version: year, month, then a counter. The SDK does not.

| Thing | Version at the commits read | Where it is set |
|---|---|---|
| Web vault | 2026.11.3 | `apps/web/package.json` |
| Browser extension | 2026.11.1 | `apps/browser/package.json` and both manifests |
| Desktop | 2026.12.0 | `apps/desktop/package.json` |
| CLI | 2026.11.2 | `apps/cli/package.json` |
| Server | 2026.11.3 | `Directory.Build.props` |
| SDK, as the apps consume it | `0.2.0-main.1332` | The root `package.json` of `clients` |

- **Each app has its own version (FACT):** the four apps in `clients` are released separately, so their numbers drift apart within a month.
- **The SDK version is a build counter:** every push to the SDK's main branch triggers a task that publishes a new npm package (FACT, `build-wasm-internal.yml`; the publish task itself runs outside this repo). The last number goes up with each publish (INFERENCE from the version strings. The numbering is set in a private repo). Page [1.5](1-5-how-a-change-ships.md) follows how that number reaches the apps.

<!-- chapter: Sources and limits -->

**Where the written docs and the code differ (FACT, both read):**

- **Item types:** the note `docs/cipher-types.md` inside `clients` says the type numbers run from 1 to 5. The code has 8.
- **What `bitwarden_license` holds in clients:** the docs' clients overview describes it as the commercial version of the web vault. The code has commercial overlays for all four apps.

**Not checked:**

- **The contents of other repos:** `sdk-sm`, `self-host`, `helm-charts`, `key-connector`, `directory-connector` and the Passwordless.dev repos were listed, not read.
- **Which flavour is published to app stores:** the claim that shipped apps are the commercial flavour is an inference from build scripts.
- **Whether Send of a vault item and item archive are behind feature flags.**
- **The EU and government region addresses** were read from the same file as the US ones but are not listed here.

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

**Next:** [1.2 The life of one secret](1-2-life-of-one-secret.md).
