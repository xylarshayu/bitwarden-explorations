---
title: 3.2 One Rust codebase, three languages
objective: How the same Rust code becomes a TypeScript package through WebAssembly and a Swift and Kotlin library through UniFFI. One decrypt call is followed across the boundary and back, then the rules for memory, errors, callbacks, building and loading.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **Two binding crates turn Rust into other languages. [FACT]** `bitwarden-wasm-internal` compiles to WebAssembly (WASM) and ships as the npm package `@bitwarden/sdk-internal`. `bitwarden-uniffi` uses UniFFI (a Mozilla tool that generates Swift and Kotlin bindings for Rust) to build a native library plus generated Swift and Kotlin. In `CODEOWNERS` both fall under the default owner, `@bitwarden/team-platform-dev` (one file, `pure_crypto.rs`, is assigned to `@bitwarden/team-key-management-dev`).
- **Data is copied across the boundary. Clients are handles. [FACT]** A `Cipher` you pass in is read into a Rust copy. A `CipherView` you get back is a new JS object. A client object such as `CiphersClient` is a small JS wrapper holding a pointer into WASM memory.
- **Every SDK call from TypeScript can throw. [FACT]** A Rust `Err` becomes a real JS `Error` with `name` set to the Rust error type. A value of the wrong shape becomes an `Error` named `SdkConversionError`.
- **TypeScript frees only the root client by hand. [FACT]** `DefaultSdkService` wraps each user's `PasswordManagerClient` in a reference counter called `Rc`. Sub-clients such as `vault()` are left to the garbage collector.
- **The data types are shared by web and mobile. Most methods are not. [FACT]** On the web a feature crate's client is exported as it is. On mobile most methods go through a hand-written wrapper in `bitwarden-uniffi`.
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md).

<!-- chapter: 1. One decrypt call, hop by hop -->

## The call

This one line of TypeScript decrypts a vault item. It is in `DefaultCipherEncryptionService.decrypt`:

```code lang=ts file=libs/common/src/vault/services/default-cipher-encryption.service.ts
using ref = sdk.take();
const sdkCipherView = await ref.value.vault().ciphers().decrypt(cipher.toSdkCipher());
```

The stepper follows it from TypeScript into Rust and back. Source: [`services/default-cipher-encryption.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/vault/services/default-cipher-encryption.service.ts#L108-L125).

```stepper figure=figures/3-2-decrypt-path.svg title="One decrypt call, from TypeScript to Rust and back"
code: svc [Clients] libs/common/src/vault/services/default-cipher-encryption.service.ts | the TypeScript caller
code: rc [Clients] libs/common/src/platform/misc/reference-counting/rc.ts | the reference counter
code: client crates/bitwarden-core/src/client/client.rs | the Client struct
code: shim crates/bitwarden-ffi-macro/src/wasm_export.rs | the macro that writes each shim
code: method crates/bitwarden-vault/src/cipher/cipher_client/mod.rs | CiphersClient and decrypt
code: keystore crates/bitwarden-crypto/src/store/mod.rs | the key store

# Take a reference to the user's client
parts: svc rc e-take
key: The service does not own the SDK client. It borrows it for the length of one block, and a counter records that someone is using it.

`sdkService.userClient$(userId)` emits an `Rc<PasswordManagerClient>`. `Rc` is a small TypeScript class in clients (not Rust's `Rc`). `sdk.take()` adds one to its count and returns a `Ref`.

`using` is the TypeScript keyword that calls `ref[Symbol.dispose]()` when the block ends. That takes one off the count.

# vault().ciphers() makes two handle objects
parts: svc handles client e-call e-ptr
key: A client object on the JS side is a wrapper around one number: the address of a Rust object in WASM memory.

`vault()` and `ciphers()` each cross into WASM, build a small Rust struct, and return a new JS wrapper holding its address in a field named `__wbg_ptr`. Each Rust struct holds a clone of the same `Client`, which is one shared pointer (an `Arc`), so nothing is duplicated except the handle.

These two wrappers are made fresh on every call. Nothing frees them by hand.

# decrypt(cipher): the argument goes into a table
parts: cipher heap e-in
key: The JS glue does not serialise the argument. It stores the JS object in an array and passes its index to WASM.

WASM functions can only take numbers. The generated glue file keeps a JS array called `heap`. `decrypt(cipher)` puts the `Cipher` object in it and calls the WASM function with two numbers: the `CiphersClient` pointer and the array index.

# Copy in: the shim builds a Rust Cipher
parts: heap shim e-in2
key: A generated Rust function, the shim, converts the JS object into a Rust `Cipher` with serde (Rust's standard serialisation library). From here on there are two copies.

The shim is written by Bitwarden's `#[bitwarden_ffi::wasm_export]` macro. It is a hidden function named `__wasm_ts_decrypt` that sits beside the real method. It converts each argument, calls the real method, and converts the result.

The conversion is serde. `wasm_record` derives `Tsify` (from `tsify`, a crate that derives TypeScript types from serde structs) and implements the `FromWasm` trait. The shim calls `<Cipher as FromWasm>::from_wire`, which for a record calls `Ts::<Cipher>::to_rust()`, which runs `serde-wasm-bindgen` over the JS object. The struct's `#[serde(rename_all = "camelCase", deny_unknown_fields)]` attribute tells serde how field names map and to refuse extra fields. Sources: [`src/wire.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ffi/src/wire.rs#L1-L12), [`src/wire_macros.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ffi/src/wire_macros.rs#L15-L35).

`Cipher` rejects unknown fields. If the object has the wrong shape, the shim stops here and the Promise rejects with an `Error` named `SdkConversionError`.

# The Rust method runs, and the keys never leave
parts: shim method keystore e-run e-key
key: `CiphersClient::decrypt` asks the key store to decrypt. The key store picks the user key or an organization key. The key is used inside WASM memory and is not handed to JavaScript.

This is the method as written in Rust:

`pub async fn decrypt(&self, cipher: Cipher) -> Result<CipherView, DecryptError>`

It reads one feature flag (strict decryption), then calls `key_store.decrypt`, on the cipher wrapped in `StrictDecrypt` when that flag is on. Page 3.3 covers the key store.

One exception to "keys stay here": the decrypted item carries its own per-item key in `CipherView.key`, and that does cross to JavaScript as a base64 string.

# Copy out: a new JS object, and the Promise resolves
parts: method shim promise view e-out e-out2
key: The shim builds a brand-new JS object from the Rust `CipherView`. An `async fn` in Rust is a `Promise` in TypeScript.

The glue returned a `Promise` at the moment of the call. When the Rust future finishes, the Promise resolves with the new object. The Rust copies are dropped.

The object is the SDK's `CipherView` interface, a plain data shape. The service then turns it into clients' own `CipherView` class with `CipherView.fromSdkCipherView(...)`. The two have the same name and are different types.

# If Rust returned an error
parts: method shim promise e-out
key: A Rust `Err(DecryptError)` becomes a JS `Error` with `name: "DecryptError"` and `variant: "Crypto"`, and the Promise rejects.

Nothing is thrown inside Rust. The shim's return type is a `Result`, and the generated code turns the `Err` side into a rejected Promise. The generated package also exports a type guard for each error, here `isDecryptError(e)`. Both come from `#[bitwarden_error(flat)]` on `DecryptError`: that macro writes the conversion to a JS value that sets `name` and `variant`, and the guard. Source: [`flat/attribute.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-error-macro/src/flat/attribute.rs#L71-L115).

In this service the rejection is caught, logged, and replaced with an empty stream. `firstValueFrom` then rejects with RxJS's `EmptyError`, so the caller still sees a failure, but not the `DecryptError` or its variant.

# Clean-up
parts: rc handles fin e-gc
key: The block ends, the `Ref` is disposed, and the count goes down. The two handle objects become garbage, and a `FinalizationRegistry` frees their Rust side some time later.

The root `PasswordManagerClient` is freed only when two things are true: `DefaultSdkService` has marked the `Rc` for disposal (one of its inputs changed, or no one has subscribed to the client for one second), and the count is zero.
```

<!-- chapter: 2. Client, sub-clients, and three things with one name -->

## How the client is put together

- **`Client` is the SDK's state for one user.** It is one shared pointer to an `InternalClient`, which holds the key store, the API configuration, the token handler and the state registry. Cloning a `Client` gives a second handle to the same state.
- **A sub-client is a small struct for one feature area.** `VaultClient`, `CiphersClient`, `FoldersClient`. It holds a `Client` clone, or just the parts it needs.
- **Feature crates add their sub-client to `Client` with an extension trait.** `bitwarden-vault` defines `VaultClientExt` with one method, `vault()`, and implements it for `Client`. The core crate does not know about vault.

The sub-client that owns `decrypt`:

```code lang=rust file=crates/bitwarden-vault/src/cipher/cipher_client/mod.rs
@note line=1: Exposes this struct to TypeScript as a class. The object stays in WASM memory and JS holds a pointer.
@note line=4: `pub(crate)` fields are not visible to TypeScript. Only methods are exported.
@note line=6: The newer style: hold only the parts you use.
@note line=10: The older style: hold the whole `Client`. `decrypt` still uses this field.
#[bitwarden_ffi::wasm_object]
pub struct CiphersClient {
    #[allow(dead_code)]
    pub(crate) key_store: KeyStore<KeySlotIds>,
    pub(crate) api_configurations: Arc<ApiConfigurations>,
    pub(crate) repository: Option<Arc<dyn Repository<Cipher>>>,
    #[deprecated(
        note = "Use the component fields (key_store, api_configurations, repository) for new operations"
    )]
    pub(crate) client: Client,
}
```

Source: [`cipher_client/mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher_client/mod.rs#L56-L66). The docs describe the newer style in [`sdk/client-patterns.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/client-patterns.md). The code is partway through that change.

## Three things are called PasswordManagerClient

| Where | What it is |
|---|---|
| `bitwarden-pm` crate | A Rust struct wrapping `Client`, with one accessor per sub-client. [`src/lib.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-pm/src/lib.rs) |
| `bitwarden-wasm-internal` crate | A Rust struct wrapping the one above, exported to JS. Its methods are mostly one-line forwards. [`src/client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/client.rs) |
| The npm package | The TypeScript class generated from the second one. This is what `new PasswordManagerClient(...)` in clients refers to ([`sdk/default-sdk-client-factory.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/default-sdk-client-factory.ts#L17)). |

The mobile binding has the same idea under a different name: its root object is called `Client` and wraps the `bitwarden-pm` struct.

<!-- chapter: 3. What the macros generate -->

## Three attributes do most of the work

`wasm-bindgen` is the Rust tool that writes the JS glue and the `.d.ts` for a WASM module. Rust code in this repository rarely uses its raw library attributes. It uses Bitwarden's own wrappers from the `bitwarden-ffi` crate.

| Attribute | Put on | Crosses as | Lines using it |
|---|---|---|---|
| `#[bitwarden_ffi::wasm_record]` | a data struct or enum | a copy. TypeScript sees an `interface` or union type. | about 300 |
| `#[bitwarden_ffi::wasm_object]` | a client struct, or a C-style enum | a handle. TypeScript sees a `class` with `free()`. For an enum, TypeScript sees an `enum`. | about 95 (about 25 of them enums) |
| `#[bitwarden_ffi::wasm_export]` | an `impl` block or a function | methods on that class, each through a generated shim. | about 150 |
| `#[bitwarden_ffi::wasm_import]` | an `extern "C"` block | the reverse: a JS object Rust may call. | about 17 |

The counts are attribute lines found by search at the commit below.

## Rust in, TypeScript out

<!-- tabs:start -->
<!-- tab: Rust (a record) -->

```code lang=rust file=crates/bitwarden-vault/src/folder/folder_models.rs
#[derive(Serialize, Deserialize, Debug, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[cfg_attr(feature = "uniffi", derive(uniffi::Record))]
#[bitwarden_ffi::wasm_record]
pub struct FolderView {
    pub id: Option<FolderId>,
    pub name: String,
    pub revision_date: DateTime<Utc>,
}
```

<!-- tab: Generated TypeScript -->

```code lang=ts file=bitwarden_wasm_internal.d.ts
export interface FolderView {
  id: FolderId | undefined;
  name: string;
  revisionDate: DateTime<Utc>;
}
```

<!-- tab: Rust (an object) -->

```code lang=rust file=crates/bitwarden-vault/src/cipher/cipher_client/mod.rs
#[bitwarden_ffi::wasm_object]
pub struct CiphersClient { /* fields shown in chapter 2 */ }

#[bitwarden_ffi::wasm_export]
impl CiphersClient {
    pub async fn decrypt(&self, cipher: Cipher) -> Result<CipherView, DecryptError> {
        /* body shown in chapter 1 */
    }
}
```

<!-- tab: Generated TypeScript -->

```code lang=ts file=bitwarden_wasm_internal.d.ts
export class CiphersClient {
  private constructor();
  free(): void;
  [Symbol.dispose](): void;
  decrypt(cipher: Cipher): Promise<CipherView>;
  // ...the other methods
}

export interface DecryptError extends Error {
  name: "DecryptError";
  variant: "Crypto";
}
export function isDecryptError(error: any): error is DecryptError;
```

<!-- tabs:end -->

The `.d.ts` is generated by `wasm-bindgen` at build time and is not committed to either repository. The TypeScript above is from the published npm package `@bitwarden/sdk-internal`, build `0.2.0-main.1321` (older than the 1332 that clients pins), with other members left out. The "Rust (an object)" tab is shortened as marked.

- **The `.d.ts` file is the contract.** It is about 9,400 lines in build 1321 and is generated on every build. When a Rust signature changes, this file changes, and clients' type-check is what notices. Page 3.7 covers that check.
- **Some TypeScript types are written by hand inside Rust.** A `typescript_custom_section` is a string of TypeScript that the build pastes into the `.d.ts`. The compiler does not check it against the Rust code. Example: the `TokenProvider` interface in chapter 5.
- **`Uuid` is typed `unknown`, tagged per kind.** `FolderId` is `Tagged<Uuid, "FolderId">`, so a `CipherId` cannot be passed where a `FolderId` is wanted. Converting a string needs a cast or a helper.

<!-- chapter: 4. Memory: copies, handles and free() -->

## Two kinds of thing cross the boundary

| | Records (data) | Objects (clients) |
|---|---|---|
| Examples | `Cipher`, `CipherView`, `FolderView` | `PasswordManagerClient`, `VaultClient`, `CiphersClient` |
| How they cross | copied in, copied out | a pointer |
| Lives in | both sides hold their own copy | WASM memory only |
| Freed by | each side's own garbage collection or drop | `free()`, or the garbage collector later |

## Who calls free()

- **The root client is freed by `Rc`, never directly.** `DefaultSdkService` asks an `SdkClientFactory` for one `PasswordManagerClient` per user (`DefaultSdkClientFactory` calls `new PasswordManagerClient(...)`) and wraps it in an `Rc`. Callers do `using ref = rc.take()`. When the service wants a client gone it calls `markForDisposal()`. `free()` runs when the `Rc` is marked and the last `Ref` is released.
- **Sub-clients are not freed by hand.** Each generated class registers itself with a `FinalizationRegistry`, a JavaScript feature that runs a callback after an object has been garbage collected. The callback frees the Rust side.
- **A new client is built when a user's keys or environment change.** `DefaultSdkService` listens to the environment, the account, the KDF settings, the account's cryptographic state, the user key, the organization keys and a v2 upgrade token, and on a change it builds a fresh client and marks the old one. It also marks the client once nothing has subscribed to it for one second. Source: [`sdk/default-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/default-sdk.service.ts#L198-L291). So "the client" for a user is replaced over time. An `Rc` you stored earlier may be dead.

```code lang=ts file=libs/common/src/platform/misc/reference-counting/rc.ts
@note line=2: After the owner marks it, nobody new can start using the client.
@note line=21: Frees only when both hold: no users, and marked.
  take(): Ref<T> {
    if (this.markedForDisposal) {
      throw new Error("Cannot take a reference to a value marked for disposal");
    }

    this.refCount++;
    return new Ref(() => this.release(), this.value);
  }

  markForDisposal() {
    this.markedForDisposal = true;
    this.freeIfPossible();
  }

  private release() {
    this.refCount--;
    this.freeIfPossible();
  }

  private freeIfPossible() {
    if (this.refCount === 0 && this.markedForDisposal) {
      this.value.free();
    }
  }
```

Source: [`reference-counting/rc.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/misc/reference-counting/rc.ts#L37-L74) (doc comments and one getter are left out).

## Three error messages worth recognising

These strings come from the `wasm-bindgen` runtime, not from Bitwarden code. **[FACT]** The causes are read from that runtime (`wasm-bindgen 0.2.130`, `src/rt/mod.rs` lines 480-570), its code generator, and the generated glue in build 1321.

| Message | Cause |
|---|---|
| `null pointer passed to rust` | A method was called on a handle after `free()`. `free()` sets `__wbg_ptr` to 0. |
| `recursive use of an object detected which would lead to unsafe aliasing in rust` | A call on an object while a `&mut self` method on it is still running, or a `&mut self` call while any other call on it is running. (`&mut self` is a method that may change the object.) |
| `attempted to take ownership of Rust value while it was borrowed` | `free()` was called while an async call on the same object was still pending. An async `&self` call holds its borrow until its future ends. The Rust object is still freed, once the call ends. |

## WASM memory grows and does not shrink

A WASM module has one block of memory that can grow but is never returned to the browser. Decrypting a large vault in one call would leave that memory high for the rest of the session. So `decryptManyWithFailures` decrypts ciphers in batches of 250 (`DECRYPT_BATCH_SIZE`; the comment says it "bounds the SDK's peak memory"), and the SDK has a `LargeVec` type that converts big arrays lazily. Sources: [`services/default-cipher-encryption.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/vault/services/default-cipher-encryption.service.ts#L15), [`src/large_vec.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ffi/src/large_vec.rs).

<!-- chapter: 5. Calls from Rust back into TypeScript -->

## The SDK asks the app for two things

In the TypeScript apps the SDK client is built with client-managed tokens (`new_with_client_tokens`), so it does not store login tokens, and it does not own a database. When it needs either, it calls back into TypeScript.

| Callback | TypeScript provides | Rust asks when |
|---|---|---|
| Token provider | `get_access_token(): Promise<string \| undefined>` | it is about to call the server |
| Repositories | `get`, `list`, `set`, `remove` and bulk versions, per stored type | a feature reads or writes stored items. Page 3.4. |

This is the whole token provider on the Rust side:

```code lang=rust file=crates/bitwarden-wasm-internal/src/platform/token_provider.rs
@note line=1: A string of TypeScript pasted into the generated `.d.ts`. Hand-written.
@note line=9: `extern "C"` declares things that live outside Rust. Here: a JS object and one async method on it.
@note line=18: The JS object is put inside a `ThreadBoundRunner`. See below.
@note line=33: `impl Trait for Type` makes the type implement a trait (a Rust interface). Here the core's `ClientManagedTokens`.
@note line=36: `run_in_thread` sends the call to the task that owns the JS object and waits for its answer.
#[wasm_bindgen(typescript_custom_section)]
const TOKEN_CUSTOM_TS_TYPE: &'static str = r#"
export interface TokenProvider {
    get_access_token(): Promise<string | undefined>;
}
"#;

#[bitwarden_ffi::wasm_import]
extern "C" {
    #[wasm_bindgen(js_name = TokenProvider)]
    pub type JsTokenProvider;

    #[wasm_bindgen(method)]
    pub async fn get_access_token(this: &JsTokenProvider) -> JsValue;
}

/// Thread-bound runner for JavaScript token provider
pub(crate) struct WasmClientManagedTokens(ThreadBoundRunner<JsTokenProvider>);

impl WasmClientManagedTokens {
    pub fn new(js_provider: JsTokenProvider) -> Self {
        Self(ThreadBoundRunner::new(js_provider))
    }
}

impl std::fmt::Debug for WasmClientManagedTokens {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("WasmClientManagedTokens").finish()
    }
}

#[async_trait::async_trait]
impl ClientManagedTokens for WasmClientManagedTokens {
    async fn get_access_token(&self) -> Option<String> {
        self.0
            .run_in_thread(|c| async move { c.get_access_token().await.as_string() })
            .await
            .unwrap_or_default()
    }
}
```

Source: [`platform/token_provider.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/platform/token_provider.rs#L5-L44). On the TypeScript side, `DefaultSdkService` passes an object whose `get_access_token` returns the active bearer token from `ApiService`.

## Why ThreadBoundRunner exists

- **The core traits require thread safety.** `ClientManagedTokens` and `Repository` are declared `Send + Sync`. [INFERENCE] The reason is mobile, where the SDK runs on several threads.
- **A JS object is not thread safe as far as Rust is concerned.** The compiler refuses to put a `JsValue` where `Send + Sync` is required.
- **`ThreadBoundRunner` is the adapter.** It keeps the JS object on the task where it was created and gives the rest of the code a channel to send work to it. The channel is `Send + Sync`, so the compiler is satisfied.
- **In the browser there is one thread anyway. [INFERENCE]** There the runner adds no real safety. It exists so the same core code compiles for both targets.

Source: [`src/thread_bound_runner.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-threading/src/thread_bound_runner.rs#L106-L118).

<!-- chapter: 6. Building and loading the WASM -->

## What the build produces

`crates/bitwarden-wasm-internal/build.sh` compiles the crate for the target `wasm32-unknown-unknown`, then runs `wasm-bindgen` twice, for bundlers and for Node, to write the JS glue and the `.d.ts`. A release build (`-r`) also compiles a second, MVP build and makes the plain-JavaScript fallback. A debug build copies the SIMD file as `.mvp.wasm` and writes a stub fallback.

| File in the npm package | What it is | Size in build 1321 |
|---|---|---|
| `bitwarden_wasm_internal_bg.wasm` | the main build, with SIMD (fast vector instructions) | 8.7 MB |
| `bitwarden_wasm_internal_bg.mvp.wasm` | a second build for engines without SIMD | 8.9 MB |
| `bitwarden_wasm_internal_bg.wasm.js` | the same code translated to plain JavaScript, for engines with no WebAssembly | 30 MB |
| `bitwarden_wasm_internal_bg.js` | the JS glue, shared by all three | 12,500 lines |
| `bitwarden_wasm_internal.d.ts` | the TypeScript types | 9,400 lines |
| `node/` | a build for plain Node `require` (the package's `main`). The CLI does not use it: webpack bundles the CLI with the same `.wasm` and loader as the other apps. | |

- **Both WASM builds share one glue file on purpose.** The build script leaves out two newer WASM features so the generated JS is identical, and, in release builds, checks that it is. Sources: [`bitwarden-wasm-internal/build.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/build.sh#L66-L73), [`bitwarden-wasm-internal/build.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/build.sh#L141-L145).
- **There are two packages.** `@bitwarden/sdk-internal` is the GPL build. `@bitwarden/commercial-sdk-internal` adds the crates under `bitwarden_license/` (`build.sh -b`). clients pins both to the same version, `0.2.0-main.1332` at the commit below.
- **`wasm-bindgen` is pinned to an exact version, `=0.2.130`.** The library and the command-line tool must match, so the workspace `Cargo.toml` pins both `wasm-bindgen` and `wasm-bindgen-cli` to `=0.2.130`, and the build runs the tool through a tiny wrapper crate, `wasm-bindgen-cli-runner`, that depends on that pinned `wasm-bindgen-cli`.

## How each app loads it

`SdkLoadService.loadAndInit()` runs once per JavaScript context. It imports the WASM, calls `init_sdk(logLevel)`, then resolves a static `Ready` promise that other code waits on.

```code lang=ts file=libs/common/src/platform/services/sdk/wasm-simd.ts
@note line=2: SIMD support is probed by compiling a tiny module.
@note line=10: Only the web app passes a fallback.
export async function importSdkWasm(jsFallback?: () => Promise<unknown>): Promise<unknown> {
  if (wasmSimdSupported) {
    return import("@bitwarden/sdk-internal/bitwarden_wasm_internal_bg.wasm");
  }

  if (wasmSupported) {
    return import("@bitwarden/sdk-internal/bitwarden_wasm_internal_bg.mvp.wasm");
  }

  if (jsFallback == null) {
    throw new Error("WebAssembly is not supported in this environment");
  }

  return jsFallback();
}
```

Source: [`sdk/wasm-simd.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/wasm-simd.ts#L41-L55).

| App | Loader | Note |
|---|---|---|
| Web | [`platform/web-sdk-load.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/web/src/app/platform/web-sdk-load.service.ts) | the only app that passes the plain-JavaScript fallback |
| Browser extension | [`sdk/browser-sdk-load.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/browser/src/platform/services/sdk/browser-sdk-load.service.ts) | under Manifest V3 the import starts when the module is evaluated, because a service worker may not use dynamic `import()` |
| Desktop | `DefaultSdkLoadService` in the renderer, [`services/main-sdk-load-service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/desktop/src/services/main-sdk-load-service.ts) in the main process | same logic in both |
| CLI | [`services/cli-sdk-load.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/cli/src/platform/services/cli-sdk-load.service.ts) | sets the SDK log level to Error; the other apps use Info |

**`init_sdk` does three things.** It installs a panic hook so a Rust crash prints to the browser console, starts console logging, and starts the Flight Recorder buffer (page 3.6). Only the first call takes effect. Source: [`src/init.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/init.rs#L27-L72).

<!-- chapter: 7. Mobile: UniFFI -->

## The same idea with a different tool

UniFFI is a Mozilla tool. It reads attributes on Rust code and generates a native library plus Swift and Kotlin source that call into it. The SDK pins it at `=0.32.0`.

```diagram title="One feature crate, two ways out"
flowchart LR
  subgraph F["Feature crate, e.g. bitwarden-vault"]
    T["CipherView<br/>data type"]
    M["CiphersClient<br/>decrypt()"]
  end
  subgraph W["bitwarden-wasm-internal"]
    WE["exported as it is"]
  end
  subgraph U["bitwarden-uniffi"]
    UW["CiphersClient wrapper<br/>returns BitwardenError"]
  end
  T -->|wasm_record| TS["TypeScript interface"]
  T -->|uniffi::Record| SK["Swift struct<br/>Kotlin data class"]
  M --> WE --> TSC["TypeScript class"]
  M --> UW --> SKC["Swift and Kotlin class"]
```

- **Types are shared.** `CipherView` carries a UniFFI attribute and a WASM attribute on consecutive lines. One struct becomes a TypeScript interface, a Swift struct and a Kotlin data class. Source: [`cipher/cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher.rs#L468-L474).
- **Most methods are wrapped by hand for mobile.** Most methods that mobile calls go through a second struct in `bitwarden-uniffi` that forwards to the real one. The reason given in the code is a UniFFI limit: exported functions must return one error type, `BitwardenError`, which has about 60 variants, one per domain error. About eight newer clients are the exception (see below).
- **So a new method reaches TypeScript sooner than mobile.** If the `impl` block has `wasm_export`, a new `pub` method appears in the next npm build. On mobile it appears when someone adds the forwarding method.

The mobile wrapper for the same `decrypt`:

```code lang=rust file=crates/bitwarden-uniffi/src/vault/ciphers.rs
@note line=2: A second struct also named `CiphersClient`, wrapping the real one from bitwarden-vault.
@note line=4: Async methods run inside tokio (Rust's most common async runtime).
@note line=13: `self.0` is the wrapped client. `?` converts `DecryptError` into `BitwardenError`.
#[derive(uniffi::Object)]
pub struct CiphersClient(pub(crate) bitwarden_vault::CiphersClient);

#[uniffi::export(async_runtime = "tokio")]
impl CiphersClient {
    /// Encrypt cipher
    pub async fn encrypt(&self, cipher_view: CipherView) -> Result<EncryptionContext> {
        Ok(self.0.encrypt(cipher_view).await?)
    }

    /// Decrypt cipher
    pub async fn decrypt(&self, cipher: Cipher) -> Result<CipherView> {
        Ok(self.0.decrypt(cipher).await?)
    }
```

Source: [`vault/ciphers.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-uniffi/src/vault/ciphers.rs#L12-L26).

**Some newer clients skip the wrapper.** About eight newer clients (unlock, PIN settings, user crypto management, the send and crypto sync handlers, random numbers, the state bridge, client certificates) are exported straight from their own crate. Example: `UnlockClient` has both export attributes (the UniFFI one only when the `cli` feature is off) and returns its own `UnlockError` to both sides. Source: [`src/unlock_client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-unlock/src/unlock_client.rs#L198-L204). The `bitwarden-uniffi-error` README says an export outside the wrapper crate is safe only while no argument uses a fallible custom type (a type whose conversion from Swift or Kotlin can fail). Source: [`bitwarden-uniffi-error/README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-uniffi-error/README.md). The contributing docs' client-patterns page describes mobile clients as exposed through wrapper structs in `bitwarden-uniffi`.

## Web and mobile compared

| | Web (WASM) | Mobile (UniFFI) |
|---|---|---|
| Root object | `PasswordManagerClient` | `Client` |
| Errors | one error type per operation, as JS `Error` | one `BitwardenError` for nearly everything, an exception in Swift and Kotlin |
| Async | `Promise`, on the JS event loop | Swift `async` and Kotlin `suspend`, with tokio for network calls |
| Callbacks into the app | a JS object behind `ThreadBoundRunner` | the app implements a Rust trait directly ("foreign trait"); `with_foreign` appears at 11 places in the source, two of them inside macros |
| Threads | one | several; callbacks arrive on background threads |
| Published as | npm; a publish is triggered on every push to `main` | Swift package in `bitwarden/sdk-swift`, Android package on GitHub Packages |

## What each side has that the other does not

| Only on mobile | Only on web |
|---|---|
| FIDO2 passkeys (`bitwarden-fido` has no `wasm` feature; the TypeScript apps run their own authenticator in TypeScript) | organization administration, emergency access, account recovery |
| older login helpers: password hashing and strength, approving auth requests, trusted device | IPC, Autotype, web connector, shared unlock |
| fingerprint phrases | `PureCrypto`, the stateless crypto functions (page 3.3) |
| mutual TLS client certificates, a log callback | the Bitwarden-licensed crates |

**Mobile is the older consumer.** In this repository's history the UniFFI crate was added on 10 Aug 2023 and the WASM crate on 4 Oct 2024. The mobile apps themselves were not opened for this page.

<!-- chapter: 8. Where is what -->

```filetree
. sdk-internal/crates/
.   bitwarden-wasm-internal/ -- the WASM binding; holds no feature logic
.     build.sh -- the whole build: compile (twice for release), run wasm-bindgen for bundler and Node, wasm2js fallback (release), type-check
.     src/client.rs -- PasswordManagerClient, the class TypeScript constructs
.     src/init.rs -- init_sdk: panic hook, logging, Flight Recorder
.     src/platform/token_provider.rs -- the token callback
.     src/platform/repository.rs -- the repository callbacks
.     src/pure_crypto.rs -- PureCrypto (owned by Key Management)
.     src/custom_types.rs -- hand-written TypeScript for Uuid, DateTime
.     npm/ -- package.json and index.js; build output lands here, untracked
.   bitwarden-uniffi/ -- the mobile binding
.     src/lib.rs -- Client, the root object for Swift and Kotlin
.     src/error.rs -- BitwardenError
.     src/vault/ src/tools/ src/auth/ src/platform/ -- hand-written wrappers per area
.     swift/build.sh -- builds the iOS framework
.     kotlin/ -- Gradle project for the Android library
.   bitwarden-ffi/ bitwarden-ffi-macro/ -- wasm_object, wasm_record, wasm_export, wasm_import
.   bitwarden-error/ bitwarden-error-macro/ -- how Rust errors become JS Errors
.   bitwarden-threading/ -- ThreadBoundRunner
.   bitwarden-uniffi-error/ -- error conversion for UniFFI custom types
.   wasm-bindgen-cli-runner/ uniffi-bindgen/ -- pinned build tools
. clients/libs/common/src/platform/
.   abstractions/sdk/sdk-load.service.ts -- loadAndInit and the Ready promise
.   services/sdk/default-sdk.service.ts -- one client per user, rebuilt when keys change
.   services/sdk/wasm-simd.ts -- picks which WASM file to import
.   services/sdk/client-managed-state.ts -- registers the repositories
.   misc/reference-counting/rc.ts -- Rc and Ref
```

<!-- chapter: 9. Docs versus code, and gaps -->

## Where the docs and the code disagree

| The docs say | The code does |
|---|---|
| `free()` can be ignored in most cases (web interoperability page) | clients frees the root client on purpose through `Rc`. Only sub-clients are left to the garbage collector. |
| `Uuid` is `string` in TypeScript | `export type Uuid = unknown;` [`src/custom_types.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/custom_types.rs#L13) |
| sub-clients are built only from the parts they need | `CiphersClient` still keeps a whole `Client`, marked deprecated |
| mobile clients are exposed through wrapper structs in `bitwarden-uniffi` (client-patterns page) | about eight newer clients export straight from their own crate |
| Android packages are in "the `sdk_internal` repository", with a link to `github.com/bitwarden/sdk/packages/` | the Gradle file publishes to `maven.pkg.github.com/bitwarden/sdk-internal` |

Docs read: [`web/interoperability.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/web/interoperability.md), [`sdk/client-patterns.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/client-patterns.md), [`sdk/language-bindings.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/language-bindings.md).

## Not checked

- **No build was run.** What a shim looks like after macro expansion was worked out from the macro source and from the installed package, not from compiler output.
- **The package build read is older than the pin.** Build 1321 of the npm package was read. clients' `package.json` pins 1332. Generated TypeScript, line counts and file sizes on this page are from 1321.
- **The generated Swift and Kotlin were not opened.** Statements about what mobile code sees follow UniFFI's documented conventions.
- **The iOS and Android app repositories were not read.** Statements about threads and async on mobile follow UniFFI's documented behaviour.
- **How `async_runtime = "tokio"` behaves at run time** is from UniFFI's documentation, not its source.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
