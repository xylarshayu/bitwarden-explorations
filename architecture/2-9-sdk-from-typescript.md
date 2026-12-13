---
title: The SDK, seen from TypeScript
objective: How the Rust SDK gets into every client as WebAssembly, how TypeScript builds and hands out SDK clients, what the SDK asks TypeScript for in return, and what runs in Rust today versus what is still only TypeScript.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.9. [Back to the map of the clients](2-0-clients-map.md). The SDK's own insides are in [part 3](3-0-sdk-map.md); this chapter stays on the TypeScript side of the line.

- **The SDK is Bitwarden's shared Rust code.** For the TypeScript clients it is compiled to WebAssembly and published as one npm package, `@bitwarden/sdk-internal`.
- **Every JavaScript context loads its own copy.** The extension's background, each open popup, the web vault tab, the desktop renderer, the desktop main process and each CLI process each start the WebAssembly once. Copies share nothing in memory.
- **TypeScript talks to the SDK through client objects.** One global client has no user and no keys. Each logged-in account has one current user client at a time, and it can decrypt that account's vault. `SdkService` builds both.
- **A user client is replaced, not changed.** When the account's keys or settings change, `SdkService` builds a new client and marks the old one for disposal. Callers borrow a client with `take()` so it is not freed under them.
- **In these clients the SDK saves nothing of its own.** It asks TypeScript to read and write the saved vault and the keys, and asks TypeScript for the login token. See [state and storage](2-5-state-and-storage.md).
- **Both sides call the server.** The SDK makes its own HTTPS calls for the work it owns, such as saving a vault item. TypeScript's `ApiService` still does login, sync and most of the rest.
- **Rust owns the secrets work today.** Encrypting and decrypting vault items, unlocking, key rotation, generators and TOTP codes run in Rust. Screens, state, sync, the login flow up to its key step, autofill and config are still TypeScript.

```figure src=figures/2-9-seam.svg title="One JavaScript context: who calls whom"
Arrows point from the caller to the thing it calls. The two arrows from the user client back into TypeScript are the unusual part: the SDK asks TypeScript for stored data and for the login token. The global client also calls the server, without a login: for registration, prelogin and opening a Send. `PureCrypto` has no arrow because it is a set of plain functions that feature services call directly, passing the key in with each call.
```

<!-- chapter: The package -->

**What it is.** `@bitwarden/sdk-internal` is an npm package built from the `sdk-internal` repository. It contains the compiled WebAssembly, a JavaScript file that wraps it, and one large TypeScript declaration file. Tools generate all three from the Rust code. Only a tiny `index.js` (the `init` function the loaders call), `package.json`, a README and the licence are written by hand.

**Which version.** [`package.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/package.json) pins an exact build, `0.2.0-main.1332` at this commit. A second package, `@bitwarden/commercial-sdk-internal`, is pinned to the same number. It is the same SDK built with Bitwarden's licensed features added, and the commercial builds of the clients swap it in under the same import name (see [web vault and CLI](2-4-web-and-cli.md)).

**How often it moves.** A workflow, [`sdk-update.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/sdk-update.yml), opens a pull request titled "Update sdk-internal to ..." when it is dispatched with a new SDK version (its inputs name an sdk-internal publish run as the usual trigger). 11 of those merged in the 30 days to 11 Dec 2026, plus one bump made by hand: about three a week over that period.

**What is inside.** The sizes below are from build 1321 of the published package, the pin just before 1332; see "Sources and checks".

| File | Size | What it is |
|---|---|---|
| `bitwarden_wasm_internal_bg.wasm` | 8.7 MB | The SDK, compiled for engines with SIMD (fast vector instructions) |
| `bitwarden_wasm_internal_bg.mvp.wasm` | 8.9 MB | The same SDK without SIMD, for older engines |
| `bitwarden_wasm_internal_bg.wasm.js` | 30.1 MB | The same SDK turned into plain JavaScript, for when WebAssembly is not available at all |
| `bitwarden_wasm_internal_bg.js` | 0.5 MB | Generated wrapper: the JavaScript classes that call into the WebAssembly |
| `bitwarden_wasm_internal.d.ts` | 9,364 lines | Every type TypeScript sees |
| `node/` | | A build for Node.js, which reads the `.wasm` from disk when the module is first required |

**The declaration file is the contract.** To learn what an SDK name means, search `node_modules/@bitwarden/sdk-internal/bitwarden_wasm_internal.d.ts` first. In build 1321 it declares 57 classes, 328 interfaces, 93 type aliases, 26 enums and 140 functions. 121 of the 140 functions are error checks, described under "Models and errors at the seam".

**How the package is made.** [`crates/bitwarden-wasm-internal/build.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-wasm-internal/build.sh) runs `wasm-bindgen` to generate the wrapper and the types. In a release build (`-r`) it compiles the Rust twice (with and without SIMD), shrinks the result with `wasm-opt`, and turns the non-SIMD build into JavaScript with `wasm2js`; a debug build writes a stub in place of the JavaScript form. A release build fails if the two builds would need different wrappers, because all three forms share one wrapper file.

**Working on both repositories at once.** The sdk-internal README describes building locally and running `npm link` so the clients use the local build. contributing-docs' getting-started page for the internal SDK points to that README.

<!-- chapter: Loading: once per context -->

**One abstract class, one loader per app.** `SdkLoadService` has one job: get the WebAssembly running, then call the SDK's `init_sdk` function once. Each app supplies a subclass that knows how to load the file in that environment.

| Where | Loader | What is special |
|---|---|---|
| Extension background | `BrowserSdkLoadService` | Under Manifest V3 the import starts when the file is first evaluated, because a service worker cannot do a dynamic import later. Under Manifest V2 it is a lazy import. |
| Extension popup and other extension pages | `BrowserSdkLoadService`, a second instance | The popup is its own context, so it loads its own copy every time it opens. |
| Web vault | `WebSdkLoadService` | The only loader that passes the plain JavaScript fallback. |
| Desktop renderer | `DefaultSdkLoadService` | |
| Desktop main process | `MainSdkLoadService` | Main gets only the global client. Asking it for a user client fails with an error. |
| CLI | `CliSdkLoadService` | Sets the SDK's log level to errors only, because the CLI's output is for the user. |

**Three forms, tried in order.** `importSdkWasm` first tests whether the engine supports SIMD by instantiating a tiny module. If yes it loads the SIMD file. If not, and WebAssembly works at all, it loads the non-SIMD file. If WebAssembly is missing it calls the fallback it was given, or throws "WebAssembly is not supported in this environment". Only the web vault gives it a fallback.

```code lang=ts file=libs/common/src/platform/abstractions/sdk/sdk-load.service.ts
  async loadAndInit(): Promise<void> {
    try {
      await this.load();
      init_sdk(SdkLoadService.logLevel);
      SdkLoadService.markAsReady();
    } catch (error) {
      SdkLoadService.markAsFailed(error);
    }
  }
```

**`SdkLoadService.Ready` is the gate.** It is a static promise that resolves when loading finished. Everything that builds a client waits on it, and code that calls a free SDK function (one that needs no client) is meant to await it first, as the doc comment on `Ready` shows. If loading fails the promise rejects with `SdkLoadFailedError`, and from then on everything in that context that waits on it or builds a client rejects too.

**A build flag can turn the SDK off.** Each app's `config/base.json` has `"sdk": true`. With it false, the web vault and the desktop renderer wire in `NoopSdkLoadService`, whose load throws "SDK not available in this environment". Those two, the extension and the CLI also wire in `NoopSdkClientFactory`, which refuses to build clients with "SDK not available". The extension and the CLI still load the WebAssembly. The desktop main process ignores the flag. This is a build flag, not a server feature flag; [page 2.8](2-8-config-and-feature-flags.md) explains the difference.

**The popup pays the load every time.** INFERENCE: because each popup open is a fresh context, each open loads and compiles the WebAssembly again. The loader logs the time as `WASM SDK loaded in Nms`. Nothing in the code states a budget for it.

<!-- chapter: Clients: global and per user -->

**What a client is.** A `PasswordManagerClient` is a JavaScript object whose data lives in the WebAssembly memory. It groups the SDK's functions by area: `client.vault()`, `client.crypto()`, `client.generator()`, `client.sends()`, `client.auth()` and about twenty more. `SdkService` is the TypeScript service that creates them and gives them out.

| What you ask `SdkService` for | What you get | Used for |
|---|---|---|
| `client$` | One global client for the current server environment, with no user and no keys. It is rebuilt when the environment changes. | Generators, TOTP codes, filtering policies, and server calls that need no login |
| `userClient$(userId)` | That account's client, wrapped in an `Rc` | Anything that needs the account's keys: the vault, Sends, key rotation |
| `RegisterSdkService.registerClient$(userId)` | A client for that account that has storage and a token but no keys | Unlock, and finishing registration after single sign-on |

```stepper figure=figures/2-9-user-client.svg title="The life of one account's SDK client"
code: svc libs/common/src/platform/services/sdk/default-sdk.service.ts | builds and replaces user clients
code: caller libs/common/src/platform/misc/reference-counting/rc.ts | Rc, Ref, take()
code: state libs/common/src/platform/services/sdk/client-managed-state.ts | storage the SDK borrows

# Seven inputs and one gate
parts: inputs ready e-inputs e-ready svc
key: `SdkService` watches seven values for the account, plus the promise that says the WebAssembly is loaded.

The seven are the server addresses, the account record, the settings of the key derivation function (KDF, the slow function that turns a master password into a key), the account cryptographic state, the user key, the organization keys and the V2 upgrade token.

# A client is built
parts: svc e-build client
key: Each time any of the seven changes, `SdkService` creates a fresh `PasswordManagerClient`. It never updates an existing one.

The new client gets the server addresses, the device type and id, the app version, and a token provider: an object with one method that returns the account's current access token. A client is also built only while some code is subscribed to `userClient$`. One second after the last subscriber leaves, the client is marked for disposal, and the next request builds a new one.

# The client is given storage
parts: client e-repos state
key: Before any key work, TypeScript registers the objects the SDK will use to read and write stored data.

Two kinds are registered: repositories (lists of records such as vault items) and the key management bridge (single values such as the user key). The next chapter lists them. `SdkService` reads the server's feature flags from `ConfigService` and loads them into the client at the same point.

# Keys are loaded, or not
parts: client state e-repos
key: If the KDF settings, the account cryptographic state and the user key are all present, TypeScript calls `initialize_user_crypto` with the `clientManagedState` method: the SDK reads the user key from storage through the bridge, then TypeScript passes in the organization keys. If any is missing, the client stays locked.

"Locked" here means the client exists and can make calls that need no key, but any decrypt will fail. This is how a locked account and an unlocked account differ on the SDK side: same code path, different inputs.

# A caller borrows it
parts: caller e-take client
changed: caller
key: `userClient$` gives out an `Rc`, a small counter around the client. A caller writes `using ref = rc.take()` and uses `ref.value`. The count drops when the block ends.

`using` is the JavaScript explicit resource management syntax. A lint rule, `@bitwarden/platform/required-using`, makes it an error to take a reference without it.

# An input changes
parts: inputs e-inputs svc e-free old
changed: old
key: When an input changes, the old client is marked for disposal and a new one is built. The old one's memory is freed once every borrower has finished.

Marking does two things: `take()` on that client now throws, and `userClient$` filters marked clients out so new subscribers never see one. When the count reaches zero the `Rc` calls the client's `free()`, which releases the WebAssembly memory.

# Why the counter exists
parts: caller client old
key: WebAssembly memory is not garbage collected with the JavaScript object. Without the counter, replacing a client while another caller was halfway through an `await` would free memory still in use.

This is the one place where TypeScript code has to think about memory. The rule of thumb in the code is short: never hold a client outside the block that took it.
```

**Methods on `SdkService` that look real and do nothing.** `unlock()` returns `null`. `lock()`, `logout()`, `setFlags()` and `setOrgKeys()` have empty bodies. `cryptoReady$` always emits `true`. The doc comments on the abstract `SdkService` describe them in terms of a "live client" and say `cryptoReady$` is "always true while the long-lived client rollout is off": a design in which one client lives for the whole session and is told about changes instead of being rebuilt. The replace-on-change behaviour above is what runs today.

**Unlock goes through the register client.** Because `SdkService.unlock()` returns `null`, `DefaultUnlockService` falls back to the register client: unlocking with a master password, PIN or biometrics calls `initialize_user_crypto` on the client from `registerClient$`, which has storage but no keys yet. The SDK works out the user key and writes it to storage through the bridge. That write changes one of the seven inputs, so `SdkService` builds a new, unlocked user client. The comment on `registerClient$` still says it is "meant exclusively for registrations that require tokens, such as TDE and key-connector".

**The popup does not repeat one-time upgrades.** The popup builds its clients with `BrowserForegroundSdkClientFactory`, which calls `disable_local_unlock_migrations()` on each. The code comment gives the reason: "Each open popup unlocks along with the background. Concurrent local unlock migrations, such as the PIN migration, race on the same state, so they are left to the background."

**How many clients exist.** INFERENCE: per context, one global client, and up to one user client and one register client per logged-in account, plus any old clients still borrowed. Each exists only while something is subscribed to it: the user client is dropped one second after its last subscriber leaves, the register client at once. No cap was found in the code.

<!-- chapter: What the SDK asks TypeScript for -->

The SDK is a library with no disk and no login session of its own. TypeScript gives it four things when a user client is built.

**1. Repositories: lists of records.** A repository is an object with `get`, `list`, `set`, `setBulk`, `remove`, `removeBulk` and `removeAll`. TypeScript implements each one on top of its own state (see [state and storage](2-5-state-and-storage.md)), with a mapper that converts between the TypeScript record and the SDK record.

| Repository | Backed by | When a write returns |
|---|---|---|
| `cipher` (vault items) | The encrypted vault items in state | At once, without waiting for state to show the change |
| `send` | The encrypted Sends in state | At once |
| `local_user_data_key_state` | Key state for locally stored data | After state shows the change, or after 1,000 ms |
| `organization` | The account's organizations | After state shows the change, or after 1,000 ms |
| `policy` | The account's policies | After state shows the change, or after 1,000 ms |
| `folder` | Nothing: TypeScript passes `null` | |
| `organization_shared_key` | Nothing: TypeScript passes `null` | |

**2. The key management bridge: single secret values.** `JsWasmStateBridge` gives the SDK get, set and clear for the user key, the KDF settings, the account cryptographic state, the data needed to unlock with a master password or a passkey, the PIN data, the V2 upgrade token, the user key id and the start date of the V2 migration grace period. Every write waits up to one second for state to show the new value.

> **The user key lives in TypeScript state, not inside the SDK.** Unlock writes it there through the bridge, and each new client reads it back. This is why a user client can be thrown away and rebuilt at any time without asking the user to unlock again.

**3. The access token.** When the SDK calls the server it asks the token provider for a token. For a user client that calls `ApiService.getActiveBearerToken(userId)`, which also refreshes an expired token. For the global client it returns `undefined`.

**4. Feature flags.** When `SdkService` builds a client, it reads the server config from `ConfigService` and passes every true-or-false flag in through `platform().load_flags()`. `ConfigService` also calls `SdkService.setFlags()` when the config changes, but that method does nothing, so new flag values reach a client only when it is rebuilt. The SDK itself knows five flag names at this commit, for example `pm-34500-strict-cipher-decryption`, which TypeScript declares in its flag list but never reads; only the Rust code acts on it.

**What TypeScript does not give it.** HTTP: the SDK makes its own requests. Logging: TypeScript passes only a log level, and the SDK writes to the console and to its own Flight Recorder buffer (see [logging and Flight Recorder](2-10-logging-and-flight-recorder.md)).

<!-- chapter: What runs in Rust today -->

"SDK only" below means the TypeScript caller has no other path. 290 non-spec TypeScript files mention the SDK package at this commit, 286 of them with an import line.

| Area | What the SDK does | Status |
|---|---|---|
| Vault items: encrypt and decrypt | Single items and lists. `decryptManyWithFailures` sends lists in batches of 250 to limit the SDK's peak memory | SDK only |
| Vault items: create, edit, share, delete, restore, move | Encrypts and makes the server call itself | SDK only |
| Attachments | Decrypts file contents; creates, deletes and upgrades attachments | Mostly SDK. When creating one, TypeScript encrypts the file name and data through `EncryptService` (which calls `PureCrypto`) and uploads the file. Decrypting with `useLegacyDecryption` set, which the code comment ties to emergency access, also goes through `EncryptService`. |
| Unlock | Works out the user key from a master password, PIN or other method; loads organization keys | SDK only |
| Key rotation, KDF change | Re-encrypts and sends the result to the server | SDK only |
| PIN: set, check, remove | Encrypts the user key with the PIN and saves it on the device through the key management bridge. No server call. | SDK only |
| Small crypto operations | `PureCrypto`: encrypt or decrypt one string, wrap or unwrap one key | SDK only; TypeScript's `EncryptService` is now mostly a thin wrapper over it |
| TOTP codes | Computes the current code from a stored secret, including other lengths and Steam codes | SDK only |
| Password and passphrase generator | Generates them | SDK for the current generator |
| Registration | Creates the new account's keys and posts them | SDK |
| Sends | Create, delete, access, file upload and download | Mostly SDK. TypeScript REST calls remain for creating a file Send through the older `save()` method, for opening a Send on a different server, and for re-reading each Send from the server after the SDK changes it. |
| Policies | Filters the saved policies by type | SDK, including in the desktop main process |
| Import | KeePass KDBX files and 1Password direct sign-in | SDK for these two; other formats are TypeScript parsers |
| IPC | The SDK-based messaging in [how processes talk](2-6-how-processes-talk.md) | SDK |
| Password prelogin, emergency access | New SDK paths beside the old TypeScript ones | Behind flags `PM27060_PasswordPreloginFromSdk` and `PM44303_EmergencyAccessSdkApi`, both off by default |

**What a call looks like.** Example: encrypting one vault item. The TypeScript model converts itself to the SDK's shape, the SDK encrypts, and the result converts back.

```code lang=ts file=libs/common/src/vault/services/default-cipher-encryption.service.ts hl=5,8
  async encrypt(model: CipherView, userId: UserId): Promise<EncryptionContext | undefined> {
    return firstValueFrom(
      this.sdkService.userClient$(userId).pipe(
        concatMap(async (sdk) => {
          using ref = sdk.take();
          const sdkCipherView = model.toSdkCipherView();

          const encryptionContext = await ref.value.vault().ciphers().encrypt(sdkCipherView);

          return {
            cipher: Cipher.fromSdkCipher(encryptionContext.cipher)!,
            encryptedFor: uuidAsString(encryptionContext.encryptedFor) as UserId,
            encryptedByKeyId: encryptionContext.encryptedByKeyId,
          };
        }),
```

**How common the pattern is.** Outside tests, the TypeScript has 93 mentions of `userClient$(` (about 88 of them calls), 92 calls to `.take()` and 43 uses of `PureCrypto.`.

**`PureCrypto` is declared temporary.** Its own comment in the declaration file reads: "This module represents a stopgap solution to provide access to primitive crypto functions for JS clients. ... It is necessary because we want to use SDK crypto prior to the SDK being fully responsible for state and keys." The TypeScript library that wraps it, `libs/legacy-crypto`, says in its README "Nothing new may depend on it".

<!-- chapter: What is still only TypeScript -->

The docs state the goal in one line: "everything except presentational logic belongs in the SDK". The table shows how far the code is from that today. Line counts are non-test TypeScript at this commit.

| Area | Where | SDK involvement |
|---|---|---|
| Every screen and the component library | `apps/*`, `libs/components`, `libs/vault`, `libs/angular` | Almost none: screens call services. A handful of components read the SDK client directly, for example the KDF settings screen. |
| State and storage | `libs/state`, `libs/state-internal`, `libs/storage-core` | None. The SDK borrows it. |
| Sync | `DefaultSyncService` | TypeScript fetches and saves. Once per sync it passes the crypto parts of the response to the SDK's sync handler, and asks the SDK to retry any queued Send deletions. |
| Most server calls | `ApiService`, 1,713 lines | None |
| Login | The login strategies under `libs/auth/src/common/login-strategies`, 0 direct SDK references | The token request and the flow are TypeScript. Each strategy hands the key step to `UnlockService`, so that step runs in the SDK. The prelogin call can also go through the SDK behind a flag. |
| Tokens | `TokenService`, 1,241 lines | Uses `PureCrypto` to make one key |
| Server notifications | `libs/common/src/platform/server-notifications` | None |
| Config, feature flags, environments | `DefaultConfigService`, `DefaultEnvironmentService` | None in effect. `SdkService` reads the flags from it for each new client; `DefaultConfigService` also calls `SdkService.setFlags()`, which does nothing. |
| Autofill in the extension | `apps/browser/src/autofill`, 0 SDK references | None |
| Search | `SearchService` with the `lunr` library | None |
| Folders | `FolderService` | Encrypts the name through `EncryptService`, which calls `PureCrypto`; no folder repository |
| Vault export | `libs/tools/export-vault-core` | The export format and the file are TypeScript, and the SDK's `exporters()` is never called. The items are decrypted by the SDK through `CipherService`, and a password-protected export is encrypted through `EncryptService`, which wraps `PureCrypto`. |
| Most importers | 61 non-test files and folders under `libs/importer/src/importers` | None |
| Passkeys (FIDO2) | `Fido2AuthenticatorService` | Random ids only; keys are made with the browser's own crypto |

**How to read the two tables together.** INFERENCE: the move to Rust has gone from the inside out. The work on secrets moved first (keys, encryption, the vault item calls). The work around it (fetching, storing, deciding when, showing) is TypeScript. The storage seam in the previous chapter is what lets the two halves meet.

**Side by side, then switch.** A new SDK path usually arrives behind a server feature flag, with the old TypeScript path kept until the flag is fully on. Example: `PM27060_PasswordPreloginFromSdk` chooses between `auth().login().get_password_prelogin` in the SDK and the older REST call.

<!-- chapter: Models and errors at the seam -->

**Two sets of models.** TypeScript has its own model classes for a vault item: `CipherData` (as saved), `Cipher` (encrypted, with methods) and `CipherView` (decrypted, for screens). The SDK has generated types of its own. Conversion methods sit on the TypeScript classes: `toSdkCipher()`, `fromSdkCipher()`, `toSdkCipherView()`, `fromSdkCipherView()`. The repository's own [`cipher-types.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/docs/cipher-types.md) says each new item type needs these pairs.

**Two kinds of generated type.** A generated class (57 of them) is a handle to memory in the WebAssembly and has `free()`. A generated interface (328) is plain data that is copied across the line on each call. Most arguments and results are interfaces, so only clients and a few helpers need `Rc` and `using`.

**Ids and encrypted strings are tagged.** The declaration file has `export type Uuid = unknown` and builds types such as `Tagged<Uuid, "CipherId">` on it. `asUuid()` checks a string and casts it; `uuidAsString()` casts back. Encrypted text and keys cross as tagged strings too, so TypeScript's own `EncString` class is converted to and from its string form at each call.

**Errors are plain objects with a guard.** A Rust error arrives as a thrown object with a `name` and usually a `variant`. For each error type the package exports a check function. Example, from the master password unlock service: `isCryptoError(error) && error.variant === "InvalidKey"`.

**Async follows the Rust.** A Rust `async` function becomes a function returning a `Promise`; a plain one returns its value directly. Both kinds appear on the same client, so check the declaration before adding `await`.

**Test doubles.** `MockSdkService` gives tests a deep mock of the client with helpers to simulate login and logout. A few specs run the real WebAssembly instead, which works under Jest because the package's Node build loads the `.wasm` from disk.

<!-- chapter: Where is what -->

On GitHub: [`sdk/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/sdk/).

```filetree
. clients/
.   package.json -- the two SDK version pins, which must match
.   node_modules/@bitwarden/sdk-internal/bitwarden_wasm_internal.d.ts -- the generated contract; search here first
.   .github/workflows/sdk-update.yml -- opens the version bump pull requests
.   libs/common/src/platform/
.     abstractions/sdk/sdk-load.service.ts -- SdkLoadService, Ready, init_sdk
.     abstractions/sdk/sdk.service.ts -- the SdkService API, asUuid, uuidAsString
.     services/sdk/wasm-simd.ts -- picks SIMD, non-SIMD or the JavaScript fallback
.     services/sdk/default-sdk.service.ts -- builds and replaces clients; open this first
.     services/sdk/register-sdk.service.ts -- the client with storage and a token but no keys
.     services/sdk/client-managed-state.ts -- repositories over TypeScript state
.     misc/reference-counting/rc.ts -- Rc, Ref, take(), markForDisposal()
.     spec/mock-sdk.service.ts -- the test double
.   libs/common/src/key-management/state-bridge.ts -- JsWasmStateBridge: keys and unlock data
.   libs/unlock/src/default-unlock.service.ts -- how unlock drives the SDK
.   libs/common/src/vault/services/
.     default-cipher-encryption.service.ts -- vault item crypto through the SDK
.     cipher-sdk.service.ts -- vault item server calls through the SDK
.   libs/legacy-crypto/ -- EncryptService, now a wrapper over PureCrypto
.   apps/browser/src/platform/services/sdk/
.     browser-sdk-load.service.ts -- eager load on Manifest V3
.     browser-foreground-sdk-client-factory.ts -- the popup's clients
.   apps/web/src/app/platform/web-sdk-load.service.ts -- the only loader with the JavaScript fallback
.   apps/desktop/src/platform/main/main-sdk.service.ts -- the global-client-only SDK in Electron main
.   apps/cli/src/platform/services/cli-sdk-load.service.ts -- errors-only log level
. sdk-internal/
.   crates/bitwarden-wasm-internal/src/client.rs -- PasswordManagerClient as WebAssembly sees it
.   crates/bitwarden-wasm-internal/build.sh -- how the npm package is produced
.   crates/bitwarden-core/src/client/flags.rs -- the five flags the SDK knows
```

<!-- chapter: Docs versus code -->

- **The docs say `free` can usually be ignored.** The SDK interoperability page says memory "will be cleaned up automatically". For clients the code does the opposite: `Rc`, `markForDisposal()` and a lint rule that forces `using`.
- **The docs show `export type Uuid = string`.** The shipped declaration has `export type Uuid = unknown` with tagged id types.
- **The docs put state and server calls inside the SDK.** In the code, storage is TypeScript and the SDK borrows it, and `ApiService` and the login flows up to their key step are TypeScript. The docs describe the direction, not the present.
- **The docs say a JavaScript fallback exists for browsers without WebAssembly.** True of the package. Only the web vault loads it; the extension, desktop and CLI pass no fallback.
- **contributing-docs does not mention `SdkService`, `SdkLoadService`, `Rc` or `userClient$`.** The client-side wiring in this chapter is documented only by the code and its comments.

Docs read: [SDK architecture](https://contributing.bitwarden.com/architecture/sdk/) and its web interoperability page, in [`docs/architecture/sdk/`](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/sdk).

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **The package figures are one update behind the pin.** `package.json` pins build 1332. File sizes and the counts of classes, interfaces and functions are from the published build 1321. The TypeScript code and the Rust source were read at the commits above.
- **Nothing was run.** Load times, memory use and the popup's repeated load were not measured.
- **What every `PureCrypto` caller does after a failed load.** Callers that wait on `Ready` reject; whether some call without waiting, and throw instead, was not checked.
- **How the SDK's HTTP client reaches the network inside a browser.** Assumed to be `fetch`; not read.
- **Whether unlocking with the popup open runs the key derivation twice,** once in the background and once in the popup. The popup's factory only turns off the one-time upgrades.
- **How webpack splits the 30 MB JavaScript fallback** in the production web build.
- **Counts by text search.** The counts (93, 92, 43, 290) are `git grep` counts of exact spellings and miss anything written another way.
