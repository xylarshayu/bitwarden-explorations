---
title: "3.0 The Rust SDK: a map"
objective: What the Rust SDK is, why it exists, what already runs in it, how its 73 crates stack up, who owns which part, and which of the seven pages under this one to read first.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
status: read from code, not run
---

[← Back to the start page](0-start-here.md)

Part 3 of the set. This page is the map. The seven pages under it each go deep on one area, and the last chapter here says which to read first.

```callout tone=info title="The short version"
- **The SDK is one Rust codebase that every Bitwarden app loads.** The repository is `sdk-internal`. The web vault, browser extension, desktop app and CLI load it as a WebAssembly module from an npm package. The iOS and Android apps load it as a native library. **[FACT]**
- **Its job is to hold the logic that must be the same everywhere.** Today that is mostly cryptography, vault item handling, and the newer features. The stated goal is "everything except presentational logic". **[FACT]** for the quote, see chapter 2.
- **It is 73 crates and about 327,000 lines of Rust.** A crate is Rust's unit of packaging, like an npm package. One fifth of those lines are generated from the server's API description. **[FACT]**
- **Platform is the default owner of the whole repository.** Platform owns the plumbing: the two binding crates, the `Client` that everything hangs off, state, IPC (messaging between app processes), logging and the build. Key Management owns more lines than any other team, because it owns the crypto. **[FACT]**
- **Much of the app still runs in TypeScript.** The sync loop (apart from its crypto step), vault export, most importers, passkeys and autofill have not moved on the TypeScript apps. Chapter 3 lists both sides. **[FACT]**
```

**How to read the labels.** A statement on these pages is something read directly in the code or docs at the commits listed in the last chapter, unless it is marked **[INFERENCE]**, which means it was reasoned from what was read. Where a point was not checked, the page says so.

<!-- chapter: 1. The stack in one picture -->

## Five levels, top to bottom

A call from an app enters at the top and travels down. Each level may use the levels under it and is not supposed to use the levels above it.

```stepper figure=figures/3-0-crate-map.svg title="The crate map, level by level"
code: bindings crates/bitwarden-wasm-internal/src/client.rs | the JS class TypeScript sees
code: bindings crates/bitwarden-uniffi/src/lib.rs | the Swift and Kotlin class
code: pm crates/bitwarden-pm/src/lib.rs | the list of sub-clients
code: features crates/bitwarden-vault/src/vault_client.rs | one feature's entry point
code: core crates/bitwarden-core/src/client/client.rs | the Client struct
code: foundation crates/bitwarden-crypto/src/lib.rs | crypto and the key store

# Bindings: where another language touches Rust
parts: bindings
key: A binding crate turns Rust types and functions into something another language can call. There are two, one for TypeScript and one for Swift and Kotlin.

`bitwarden-wasm-internal` compiles to WebAssembly (WASM), a binary format that browsers and Node run next to JavaScript. It is what the npm package `@bitwarden/sdk-internal` contains. `bitwarden-uniffi` builds a native library for iOS and Android, using Mozilla's UniFFI tool to generate the Swift and Kotlin side.

Both are owned by Platform. Page 3.2 follows one call through the WASM binding.

# Application interface: one object per user
parts: pm
key: `bitwarden-pm` gathers the features into one facade, `PasswordManagerClient`, and both bindings wrap that same object.

A facade here is a single object that hands out smaller objects, called sub-clients: `client.vault()`, `client.auth()`, `client.sends()`, `client.generator()` and about 23 more. An app makes one client per signed-in user.

The docs call this level "application interfaces". There is a second one for Secrets Manager, `bitwarden-sm`, which no binding in this repository uses.

# Features: one crate per domain
parts: features
key: A feature crate holds the logic for one product area, and is usually owned by the team that owns that area.

Examples: `bitwarden-vault` (Vault team), `bitwarden-auth` (Auth), `bitwarden-send`, `bitwarden-importers`, `bitwarden-exporters` and `bitwarden-generators` (Tools), `bitwarden-policies` (Admin Console), `bitwarden-user-crypto-management` (Key Management).

Each one adds its sub-client to the client. That is how a level above can stay small: the feature brings its own entry point.

# Core: the Client that everything shares
parts: core
key: `bitwarden-core` defines `Client`, one shared container that gives every feature its keys, its HTTP access and its storage.

A feature is meant to get these from the `Client` rather than open its own connection or keep its own keys. The repository's own notes call `Client` a dependency-injection container and say "Do not add features here".

Next to it sit the API crates. Two of them, `bitwarden-api-api` and `bitwarden-api-identity`, are generated from the server's OpenAPI description, and they are how Rust code calls the server. Page 3.4 covers them.

# Foundation: crypto, storage, messaging, helpers
parts: foundation
key: The bottom level knows nothing about accounts or vaults. It is the crypto library, the storage layer, the IPC library and small helpers.

`bitwarden-crypto` holds the key store (the cylinder in the picture) and every encryption format. `bitwarden-state` is storage. `bitwarden-ipc` is messaging between processes. The rest are helpers for errors, threads, random numbers and encoding.

Key Management owns the crypto crates, `bitwarden-random` and `bitwarden-sensitive-value`. Platform owns most of the others.

# The rule, and how well it holds
parts: bindings pm features core foundation
key: Dependencies are meant to point down only. Mostly they do, and the exceptions are few enough to list.

Chapter 4 lists the exceptions found in the code: feature crates that use each other, and a crypto function set that lives inside the WASM binding.
```

**Two names for the same stack.** The contributing docs name four categories: bindings, application interfaces, features, and core and utility. The repository's own notes for AI tools name four layers: foundation, core, features (with `bitwarden-pm` folded in) and bindings. The picture uses five levels so that both sets of names fit. Sources: [`sdk/crate-structure.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/crate-structure.md) and [`.claude/CLAUDE.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.claude/CLAUDE.md).

<!-- chapter: 2. Why there is a Rust SDK -->

## The stated reasons

- **One implementation for every client.** The docs say the SDK "serves as the single source of truth for core business logic" and that the aim is "to write as much code as possible once in the SDK and have it consumed by all clients". Source: [`sdk/index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/index.md).
- **Everything but the UI.** The same page states the guiding principle in bold: "everything except presentational logic belongs in the SDK".
- **Safer handling of keys.** The crypto guide says new code that touches crypto must be written in the SDK, for two reasons: it "has better memory safety guarantees and prevents key material from being left behind in memory", and newer, safer APIs "can only be consumed by Rust code". Source: [`cryptography/crypto-guide.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/cryptography/crypto-guide.md).

No architecture decision record (ADR) in the contributing docs records the choice of Rust itself. **[INFERENCE]** The choice was inherited: the repository began as the public Secrets Manager SDK, which was already Rust.

## How it got here

| When | What happened |
|---|---|
| 9 Sep 2022 | First commit: "Secrets Manager SDK Beta Release". |
| 10 Aug 2023 | Kotlin and Swift bindings added, a year before the binding the TypeScript apps use. |
| 4 Oct 2024 | `bitwarden-wasm-internal` created, the binding the TypeScript apps use. |
| Oct 2024 | The repository split in two: `sdk-internal` (this one) and the public `sdk-sm`. |
| 2026 | 927 commits up to 11 Dec, against 398 in all of 2025. |

## Who loads it

| Consumer | How it loads the SDK |
|---|---|
| Web vault, browser extension, desktop app, CLI | The npm package `@bitwarden/sdk-internal`, a WASM module. Bitwarden-licensed builds use `@bitwarden/commercial-sdk-internal`. |
| iOS app | A Swift package built from `bitwarden-uniffi`. |
| Android app | A Maven package built from `bitwarden-uniffi`. |
| Server (test data only) | The server's Seeder tool links `bitwarden-crypto` and `bitwarden-organization-crypto`, pinned to an older sdk-internal commit, through `util/RustSdk`, to create encrypted test data. |
| Desktop app's native module | `clients/apps/desktop/desktop_native` links `bitwarden-crypto`, `bitwarden-random` and `bitwarden-sensitive-value` directly from git, pinned to an older sdk-internal commit. |

**The licence line.** The 66 crates under `crates/` are licensed GPL-3.0-only or the Bitwarden SDK licence, at the user's choice. The 7 crates under `bitwarden_license/` are under the Bitwarden SDK licence only. A small crate, `bitwarden-commercial-marker`, makes the build fail if one of those crates is compiled into a build marked non-commercial (the `bitwarden_ensure_non_commercial` cfg flag).

<!-- chapter: 3. What runs in Rust today -->

## On the TypeScript apps

This is the answer to "how much is Rust" from the client side. In the `clients` repository, 286 of about 5,800 TypeScript files outside the `.spec.ts` tests import from `@bitwarden/sdk-internal`. Nearly half of those (136) are in `libs/common`.

| Runs in Rust today | Still TypeScript only |
|---|---|
| Decrypting and encrypting vault items | The sync loop (fetching `/sync` and storing the result). It hands the crypto part of the response to the SDK's crypto sync handler. |
| Creating and editing vault items, including the server call | Vault export |
| Unlocking: turning a password or PIN into the user key, and loading the user key into the SDK for every unlock method (with biometrics, the TypeScript side obtains the key and hands it over) | Most of the importers (KeePass KDBX, the direct 1Password import and SSH keys go through Rust) |
| TOTP codes, password and passphrase generation | Passkeys (FIDO2). The Rust crate exists, and of the two bindings only the mobile one exposes it |
| Key rotation and changing the KDF (key derivation function) settings | Username generation and email forwarders |
| Low-level crypto for older TypeScript code (`PureCrypto`) | Autofill in the browser extension |
| Send access, organisation invite links, registration | All UI, routing and platform integration |
| IPC between the apps, and the Flight Recorder (an in-memory buffer of recent log events) | |

Notes on the table:

- **"Runs in Rust" means the work happens inside the WASM module.** The TypeScript service still exists. It calls the SDK and adapts the result.
- **Some moves sit behind feature flags.** Account recovery, emergency access and password prelogin each have a flag in the clients' flag list. The rows above are ones where no such flag was found on the call path.
- **The Rust side has more than the TypeScript apps use.** The mobile binding exposes both `bitwarden-exporters` and `bitwarden-fido`. The WASM binding exposes `exporters()` too, but the TypeScript apps keep their own code for export and for passkeys.
- **Rust can read feature flags.** TypeScript forwards the server's flag values into the SDK, so a flag can switch behaviour inside Rust too.

**What this looks like in TypeScript**

```code lang=ts file=libs/common/src/vault/services/default-cipher-encryption.service.ts hl=5-6
@note line=3: `userClient$` gives the SDK client for one user. It emits while the user is logged in, and the client may be locked or unlocked.
@note line=5: `using` frees the reference when the block ends. The client is a Rust object, so JavaScript's garbage collector cannot be trusted to free it in time.
@note line=6: This line crosses into Rust. `vault()` and `ciphers()` are sub-clients, and `decrypt` runs in WASM.
@note line=12: A failed decrypt is logged, then the stream completes empty, so `firstValueFrom` rejects with RxJS's `EmptyError` instead of the original error.
async decrypt(cipher: Cipher, userId: UserId): Promise<CipherView> {
  return firstValueFrom(
    this.sdkService.userClient$(userId).pipe(
      concatMap(async (sdk) => {
        using ref = sdk.take();
        const sdkCipherView = await ref.value.vault().ciphers().decrypt(cipher.toSdkCipher());

        const clientCipherView = CipherView.fromSdkCipherView(sdkCipherView)!;

        return clientCipherView;
      }),
      catchError((error: unknown) => {
        this.logService.error(`Failed to decrypt cipher ${error}`);
        return EMPTY;
      }),
    ),
  );
}
```

The method is copied whole from [`services/default-cipher-encryption.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/vault/services/default-cipher-encryption.service.ts#L108-L125).

<!-- chapter: 4. Where is what -->

## The repository

```filetree
. sdk-internal/
.   crates/ -- 66 crates, GPL-3.0-only or Bitwarden SDK licence
.     bitwarden-wasm-internal/ -- binding for TypeScript; becomes the npm package
.     bitwarden-uniffi/ -- binding for Swift and Kotlin
.     bitwarden-pm/ -- PasswordManagerClient, the facade both bindings wrap
.     bitwarden-core/ -- Client, the shared container; src/key_management belongs to Key Management
.     bitwarden-vault/ -- vault items (ciphers), folders, TOTP; the largest hand-written feature crate
.     bitwarden-auth/ -- login, registration, tokens
.     bitwarden-crypto/ -- key store, encryption formats; largest hand-written crate
.     bitwarden-state/ -- storage: repositories and persisted values
.     bitwarden-sync/ -- a sync framework the TypeScript apps do not use yet
.     bitwarden-ipc/ -- messaging between processes
.     bitwarden-logging/ -- log setup and the Flight Recorder buffer
.     bitwarden-api-api/ -- generated server bindings, 64,793 lines; the generated source has no code owner
.     bitwarden-ffi/ -- macros that write the WASM and UniFFI glue
.     bw/ -- a Rust test CLI; not the CLI that ships
.   bitwarden_license/ -- 7 crates, Bitwarden SDK licence only
.     bitwarden-commercial-marker/ -- the build-time guard against licence mixing
.     bitwarden-pam/ -- Privileged Access Management features
.     bitwarden-sm/ -- Secrets Manager client
.   e2e/ -- end-to-end tests: wasm, kotlin, swift
.   protocols/ -- formal models of two protocols (Verifpal)
.   support/ -- API binding generation scripts, a protobuf script, custom lints
.   test-vectors/ -- fixed cryptographic test vectors, committed to the repository
.   .github/workflows/ -- build, test, publish
.   .github/CODEOWNERS -- who reviews what
```

Folder: [`sdk-internal/crates/`](https://github.com/bitwarden/sdk-internal/tree/3bc96009/crates). Every crate has its own `Cargo.toml` (the same role as `package.json`) and a `src/lib.rs` (the same role as `index.ts`).

## The 73 crates by kind

| Kind | Count | Examples |
|---|---|---|
| Bindings | 2 | `bitwarden-wasm-internal`, `bitwarden-uniffi` |
| Application interfaces | 2 | `bitwarden-pm`, `bitwarden-sm` |
| Features | about 33 | `bitwarden-vault`, `bitwarden-auth`, `bitwarden-send`, `bitwarden-importers`, `bitwarden-pam` |
| Core | 1 | `bitwarden-core` |
| Crypto foundation | 6 | `bitwarden-crypto`, `bitwarden-crypto-primitives`, `bitwarden-random` |
| Platform foundation and helpers | about 11 | `bitwarden-state`, `bitwarden-ipc`, `bitwarden-logging`, `bitwarden-threading`, `bitwarden-error` |
| API crates | 4 | two generated (`bitwarden-api-api`, `bitwarden-api-identity`), two hand-written (`bitwarden-api-base`, `bitwarden-api-key-connector`) |
| Macro crates | 7 | `bitwarden-ffi-macro`, `bitwarden-error-macro`, `bitwarden-core-macro` |
| Programs | 2 | `bw` (test CLI), `bwac` (PAM access connector) |
| Test and build tools | 5 | `bitwarden-test`, `memory-testing`, `uniffi-bindgen` |

The grouping is this page's own reading of the dependency lists, so the counts for features and helpers are approximate. **[INFERENCE]**

A macro crate holds code that writes code at compile time. Rust requires that kind of code to live in its own crate, which is why so many crates have a `-macro` twin.

## Where the code differs from the layering rule

The docs say higher crates depend on lower ones "but never the reverse", and draw features pointing only at core. The code is close to that, with these exceptions:

- **Feature crates use each other.** Examples: `bitwarden-send` depends on `bitwarden-auth` and `bitwarden-vault`. `bitwarden-exporters` depends on `bitwarden-vault`. `bitwarden-importers` depends on `bitwarden-exporters`.
- **Both bindings reach past the facade.** `bitwarden-wasm-internal` depends on about 30 crates directly and `bitwarden-uniffi` on about 25, and the WASM binding contains `pure_crypto.rs`, a crypto API of 670 lines. The repository's own notes say bindings should hold "no business logic".
- **Core still holds features.** `bitwarden-core` has an `auth` module of about 3,900 lines, next to the separate `bitwarden-auth` crate (the one `PasswordManagerClient::auth()` returns), and a small `secrets_manager` module.
- **Crypto depends on an API crate.** `bitwarden-crypto` depends on `bitwarden-api-key-connector` to read the Key Connector's response type, so the bottom level reaches up to an API crate.
- **Logging can depend on IPC.** `bitwarden-logging` has an optional dependency on `bitwarden-ipc`, so the Flight Recorder can send log lines between processes.

None of these is a bug. They are worth knowing because a diagram in the docs will not show them.

<!-- chapter: 5. Who owns what -->

## Lines of Rust by owning team

```figure src=figures/3-0-owners.svg title="Rust lines by code owner, 11 Dec 2026"
Horizontal bars of Rust lines per owning team. Key Management owns the most, then the generated API crate with no owner, then Platform.
```

How the numbers were made: every tracked `.rs` file was matched against [`.github/CODEOWNERS`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.github/CODEOWNERS) with the last matching rule winning, as GitHub does, and its lines were counted. The matcher was written for this page.

- **Platform is the fallback owner.** The first rule in the file is `* @bitwarden/team-platform-dev`. Anything without a more specific rule belongs to Platform.
- **Key Management owns the most code.** It owns every crypto crate and half of `bitwarden-core` (the `src/key_management` folder).
- **The generated API crate has no owner on purpose.** The file says the API "is shared between teams".
- **"Shared" on the Platform bar** is code with two owners: the Tools commands of the `bw` test CLI, and `bitwarden-sm` with the Secrets Manager team.

## Three ownership models

The CODEOWNERS file describes how a team takes on a crate:

1. **Full ownership by Platform**, "for cases where teams have not yet onboarded at all".
2. **Joint ownership with Platform**, "as a team onboards into SDK development and close guidance is necessary".
3. **Full team ownership**, "once a team is comfortable with SDK development".

**[INFERENCE]** from these comments: part of Platform's role in this repository is guiding teams as they start owning crates.

## What Platform owns outright

| Area | Crates | Covered on |
|---|---|---|
| Bindings and their glue | `bitwarden-wasm-internal` (except `pure_crypto.rs`), `bitwarden-uniffi`, `bitwarden-ffi`, `bitwarden-ffi-macro`, `bitwarden-uniffi-error` | [3.2](3-2-wasm-and-mobile.md) |
| The client | `bitwarden-core` (except `src/key_management`), `bitwarden-core-macro`, `bitwarden-pm` | [3.2](3-2-wasm-and-mobile.md) |
| State and sync | `bitwarden-state`, `bitwarden-sync`, `bitwarden-server-communication-config`, `bitwarden-managed-settings` | [3.4](3-4-state-sync-api.md) |
| HTTP base | `bitwarden-api-base` | [3.4](3-4-state-sync-api.md) |
| IPC | `bitwarden-ipc` (except the Noise encryption folder), `bitwarden-web-connector` | [3.5](3-5-ipc.md) |
| Logging and errors | `bitwarden-logging`, `bitwarden-error`, and their macro crates | [3.6](3-6-flight-recorder.md) |
| Helpers | `bitwarden-threading`, `bitwarden-encoding`, `bitwarden-uuid`, `bitwarden-test`, `memory-testing` | where used |
| Passkeys | `bitwarden-fido` (used by the mobile apps only) | not covered |
| Build and release | the `build-*` workflows and `version-bump.yml` | [3.7](3-7-tests-and-shipping.md) |

<!-- chapter: 6. Names that look alike -->

## Four things called "client"

| Name | Where | What it is |
|---|---|---|
| `Client` | `bitwarden-core` | The shared container. Holds keys, HTTP settings and state for one user. |
| `PasswordManagerClient` | `bitwarden-pm` | The facade. A thin wrapper around `Client` that lists the sub-clients. |
| `PasswordManagerClient` | `bitwarden-wasm-internal` | The JavaScript class. A second wrapper, around the facade. This is the type TypeScript imports. |
| `Client` | `bitwarden-uniffi` | The Swift and Kotlin class. Also wraps the facade. |

## Other pairs to keep apart

- **`bw` the Rust crate and `bw` the shipped CLI.** The crate at [`crates/bw/`](https://github.com/bitwarden/sdk-internal/tree/3bc96009/crates/bw) describes itself as "A testing CLI" and many of its commands are unfinished. The CLI that users install is the TypeScript app in `clients/apps/cli`, which loads the WASM SDK.
- **`bitwarden-sync` and the sync that runs.** The Rust crate is a sync framework with pluggable handlers. `PasswordManagerClient::new_with_sync` registers handlers, and its comment says it "will eventually replace `new` when the SDK fully owns sync on all clients". On the TypeScript apps, sync is still the TypeScript `DefaultSyncService`.
- **`bitwarden-auth` and `bitwarden-core/src/auth`.** Both exist. `PasswordManagerClient::auth()` returns the crate's `AuthClient`.
- **`bitwarden-ipc` and `desktop_native`.** `bitwarden-ipc` is SDK code for messaging between apps. `clients/apps/desktop/desktop_native` is a separate Rust codebase inside the clients repository, built for Node. It is not part of the SDK, though it links three SDK crates (`bitwarden-crypto`, `bitwarden-random`, `bitwarden-sensitive-value`) from git.
- **`sdk-internal` and `sdk-sm`.** `sdk-sm` is the public Secrets Manager SDK. Many crate descriptions here still say "Internal crate for the bitwarden crate". The `bitwarden` crate was removed from this repository in the October 2024 split.

<!-- chapter: 7. What to read next -->

## The seven pages under this one

| Priority | Page | Read it for |
|---|---|---|
| **P0** | [3.1 Reading Rust as a TypeScript person](3-1-reading-rust.md) | Enough Rust to follow every code sample in this part. Short. |
| **P0** | [3.2 One Rust codebase, three languages](3-2-wasm-and-mobile.md) | The `Client`, the WASM binding, what crosses the boundary, and the mobile binding. Platform owns all of it. |
| **P0** | [3.5 IPC, the crate that lets Bitwarden apps talk to each other](3-5-ipc.md) | Who talks to whom between the extension, desktop app, web vault and CLI, and how the IPC crate works. |
| **P1** | [3.6 Logging and the Flight Recorder](3-6-flight-recorder.md) | What the Flight Recorder is, the pull requests that built it so far, and the one still open. |
| **P1** | [3.4 State, sync and the server API](3-4-state-sync-api.md) | Where data is stored, why sync is still TypeScript, and how the generated API crate is made. |
| **P1** | [3.7 Tests, and how a new SDK version reaches the apps](3-7-tests-and-shipping.md) | How a merged SDK change reaches the apps, the breaking-change check, and the local loop. |
| **P2** | [3.3 Crypto and the key store](3-3-crypto-and-keys.md) | The key store and the life of the user key. Key Management's code, but every feature leans on it. |

P0 is the Rust needed to read this part, plus the Platform-owned code the TypeScript apps touch most. P1 is the next layer. P2 is another team's area that every feature leans on.

<!-- chapter: 8. Gaps and sources -->

## Not checked

- **The mobile app repositories were not opened.** What the iOS and Android apps call was read from the binding crate only.
- **`sdk-sm` was not opened.** Statements about it come from this repository's README and history.
- **The "still TypeScript only" column is judged by absence.** A feature is listed there when no SDK call was found on its usual service path. A call behind a swap in a Bitwarden-licensed app could have been missed.
- **The crate grouping** is this page's own tally. Only the total of 73 and the counts for bindings, application interfaces, core and macro crates are exact.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |

A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

## Sources

- [`sdk-internal/README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/README.md), [`.claude/CLAUDE.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.claude/CLAUDE.md), [`.github/CODEOWNERS`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.github/CODEOWNERS), [`sdk-internal/Cargo.toml`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/Cargo.toml)
- [`src/lib.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-pm/src/lib.rs) for the list of sub-clients
- [`sdk/index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/index.md), [`sdk/crate-structure.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/crate-structure.md), [`cryptography/crypto-guide.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/cryptography/crypto-guide.md)
- [`clients/package.json`](https://github.com/bitwarden/clients/blob/707d337e0a/package.json) for the pinned SDK version (`0.2.0-main.1332`)
