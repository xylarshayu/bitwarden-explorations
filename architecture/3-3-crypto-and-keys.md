---
title: 3.3 Crypto and the key store
objective: Where the keys are while the vault is unlocked, how Rust code uses a key without holding it, and the places where a key still crosses into TypeScript. Written for someone who will call this code, not change it.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **Each SDK client has one key store. [FACT]** A `KeyStore` is a table in Rust memory that maps a slot name, such as `User` or `Organization(id)`, to a key. Feature code asks for work to be done "with the key in slot `User`". It does not get the key bytes.
- **Unlocking means filling the slots. Locking means emptying them. [FACT]** `initialize_user_crypto` takes a password, a PIN or a key, and fills `User`, `UserPrivateKey` (when it can be unwrapped), (for V2 accounts) `UserSigningKey`, and `LocalUserData`. `initialize_org_crypto` fills one `Organization(id)` slot per organization.
- **On the web the user key is also held in TypeScript. [FACT]** After an unlock, Rust copies the user key into the TypeScript `USER_KEY` state. `DefaultSdkService` then builds a new client that reads the key back in. The stated goal is "Keys never leave the SDK", and the code's own README says this is "currently not strictly upheld".
- **The key store's protection for a key in memory is that it is overwritten with zeros when freed. [FACT]** There is no locked or hidden memory. The one backend is a plain `HashMap`.
- **Key Management owns almost all of this. [FACT]** Platform owns the `Client` that carries the key store and the two binding crates (by the default rule in `CODEOWNERS`).
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md). How a call crosses from TypeScript into Rust is on [3.2](3-2-wasm-and-mobile.md).

<!-- chapter: 1. The life of the user key -->

## One unlock on the web, start to finish

The **user key** is the symmetric key that protects everything a user owns. The server stores it only in wrapped form (encrypted with something derived from the master password, a PIN, or another device). The stepper follows it through one unlock with a master password in the web vault or the browser extension, then one decrypt, then a lock.

```stepper figure=figures/3-3-user-key.svg title="The user key, from password to lock"
code: unlock [Clients] libs/unlock/src/default-unlock.service.ts | the TypeScript unlock service
code: state [Clients] libs/common/src/key-management/state-definitions.ts | USER_KEY state definition
code: sdksvc [Clients] libs/common/src/platform/services/sdk/default-sdk.service.ts | builds each user's client
code: reg [Clients] libs/common/src/platform/services/sdk/register-sdk.service.ts | builds the register client
code: bridge crates/bitwarden-core/src/key_management/wasm_unlock_state.rs | copies the user key to and from TypeScript
code: client crates/bitwarden-core/src/client/internal.rs | the part of Client that holds the key store
code: keystore crates/bitwarden-crypto/src/store/mod.rs | KeyStore
code: ctx crates/bitwarden-crypto/src/store/context.rs | KeyStoreContext
docs: keystore [Docs] docs/architecture/sdk/client-patterns.md

# Locked: a client exists, its key store is empty
parts: sdksvc client keystore e-build
key: "Locked" does not mean "no client". It means a client whose slots are empty.

`DefaultSdkService.userClient$(userId)` always has a client for a signed-in user. If TypeScript has no user key for that user, it builds the client and stops before the crypto step. Its comment reads "Returns a locked SDK client, if any of these values are missing".

A decrypt against this client fails with a missing-key error, because slot `User` is empty.

# The user types a master password
parts: unlock reg e-unlock
key: The unlock does not run on the user's long-lived client. It runs on a second, short-lived client.

`DefaultUnlockService.unlockWithMasterPassword` packs the password into a request. It first calls `sdkService.unlock(...)`, which today returns `null` (chapter 7). So it takes a **register client** from `RegisterSdkService.registerClient$(userId)` and calls `initialize_user_crypto` on that.

The request's `method` says how to unlock. Here it is `masterPasswordUnlock`. There are ten methods in all (chapter 2).

# Rust derives, unwraps and checks
parts: reg regstore e-fill upgrade
key: The password goes in. No key comes back as the return value.

Inside `initialize_user_crypto`, Rust stretches the password with the account's key derivation function (KDF: PBKDF2 or Argon2id) to get the master key. It expands the master key with HKDF and uses the result to unwrap the user key (a legacy type `0` copy is unwrapped with the master key as is, chapter 4). These are ordinary Rust values, not yet in the key store.

If the server sent a V2 upgrade token and the user key is V1, the V1 key is used to unwrap the account's V2 user key, and that V2 key is what fills `User`.

The user key goes into a temporary slot, and the private key (and, for V2 accounts, the signing key) is unwrapped into temporary slots too. For V2 accounts, everything moves to the named slots only after every unwrap and signature check passes. For V1 accounts, a private key that cannot be unwrapped is skipped with a warning, and the user key is still stored.

# Rust hands the user key to TypeScript
parts: reg bridge state e-copy e-set
key: On the web, the user key is copied out of Rust on purpose, into the TypeScript `USER_KEY` state.

Still inside `initialize_user_crypto`, the function `copy_user_key_to_state` reads the user key out of the key store and calls `bridge.set_user_key(...)`. The **state bridge** is a TypeScript object (`JsWasmStateBridge`) that Rust was given earlier and can call back into.

Back in TypeScript, the unlock service also calls `get_user_encryption_key()` and passes the key to the biometric and auto-unlock services.

# The state change rebuilds the user's client
parts: state sdksvc client e-watch e-build
key: `DefaultSdkService` listens to the user key. A new key means a new client.

`internalClient$` combines eight observables with `combineLatest` (seven state inputs plus an SDK-loaded signal), and one of them is `keyService.userKey$(userId)`. When `USER_KEY` changes, `switchMap` drops the old client (marks it for disposal) and builds a fresh one.

So the client you get from `userClient$` after an unlock is a different object from the one before it.

# The new client reads the key back in
parts: state bridge client keystore e-set e-read
key: The key has now gone Rust, TypeScript, Rust. The second trip uses the method `clientManagedState`.

`initializeClientCrypto` calls `initialize_user_crypto` with `method: { clientManagedState: {} }`. Rust asks the state bridge for the user key, unwraps the private key (and, for V2 accounts, the signing key) again, and fills the same slots. It then offers the key back to the bridge, which is a no-op because TypeScript already holds the same key.

Then `initialize_org_crypto` uses the private key to open each organization's key and fills one `Organization(id)` slot per organization.

# A decrypt names a slot
parts: caller keystore ctx e-call e-ctx
key: Feature code never holds a key. It opens a context and says which slot to use.

`ciphers().decrypt(cipher)` opens a `KeyStoreContext`, which holds a read lock on the store. The item says which slot it needs. If the item has its own key, that key is unwrapped into a temporary `Local` slot.

When the context is dropped, its `Local` slots are wiped. Chapter 3 shows the code.

# Lock: the state is cleared and the client is replaced
parts: state sdksvc client keystore e-watch e-build
key: TypeScript locks by throwing the client away, not by asking Rust to lock.

`USER_KEY` is defined with `clearOn: ["logout", "lock"]`. Clearing it makes `userKey$` emit `null`, so `DefaultSdkService` marks the unlocked client for disposal and builds a locked one. When the last user of the old client lets go, `free()` runs, Rust drops the key store, and the freed memory is overwritten with zeros.

Rust has `UnlockClient::lock()`, which empties the slots and keeps the client. No TypeScript code calls it today.
```

Where each statement comes from:

- **Locked client and the rebuild:** [`default-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/default-sdk.service.ts#L173-L296).
- **The unlock service and the register client:** [`default-unlock.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/unlock/src/default-unlock.service.ts#L206-L242).
- **Which methods copy the key out, and the copy itself:** [`crypto.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/crypto.rs#L215-L226) and [`wasm_unlock_state.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/wasm_unlock_state.rs).
- **`USER_KEY`:** [`state-definitions.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/key-management/state-definitions.ts#L41-L49).

```callout tone=warning title="Three things this flow means for you"
- **Do not keep a client across an unlock or a lock.** It is replaced. Take it from `userClient$` each time, as [3.2](3-2-wasm-and-mobile.md) describes.
- **The user key is in more than one place while unlocked.** It is in the Rust key store, in the TypeScript `USER_KEY` state, and (when those features are on) in the biometric and auto-unlock stores.
- **The desktop main process is different.** `MainSdkService.userClient$` returns an observable that fails with an "unsupported" error **[FACT]**. Which other processes host per-user clients was not checked (see the last chapter).
```

<!-- chapter: 2. The key store: slots, not keys -->

## What a slot is

A **slot** is a named place in the key store. The names are fixed in code, as three Rust enums: one for symmetric keys, one for private keys (the secret half of a public-key pair), and one for signing keys.

```code lang=rust file=crates/bitwarden-core/src/key_management/mod.rs
@note line=1: `key_slot_ids!` is a macro. It writes the three enums plus the code that ties them together.
@note line=5: The user key lives here.
@note line=6: One slot per organization. The value in brackets is the organization's id.
@note line=8: `#[local]` marks the temporary kind. `Local` slots belong to one context and are wiped when it ends.
@note line=27: `KeySlotIds` is the name for the set of all three. You will see it as a type parameter everywhere: `KeyStore<KeySlotIds>`.
key_slot_ids! {
    #[symmetric]
    pub enum SymmetricKeySlotId {
        Master,
        User,
        Organization(OrganizationId),
        LocalUserData,
        #[local]
        Local(LocalId),
    }

    #[private]
    pub enum PrivateKeySlotId {
        Organization(OrganizationId),
        UserPrivateKey,
        #[local]
        Local(LocalId),
    }

    #[signing]
    pub enum SigningKeySlotId {
        UserSigningKey,
        #[local]
        Local(LocalId),
    }

    pub KeySlotIds => SymmetricKeySlotId, PrivateKeySlotId, SigningKeySlotId;
}
```

Source: [`key_management/mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/mod.rs#L97-L124).

| Slot | What is in it | Filled by |
|---|---|---|
| `User` | the user key | `initialize_user_crypto` |
| `UserPrivateKey` | the user's private key, used to open keys that others shared with the user | `initialize_user_crypto` (left empty for a V1 account whose private key cannot be unwrapped) |
| `UserSigningKey` | the user's signing key (V2 accounts only) | `initialize_user_crypto` |
| `Organization(id)` (symmetric) | one organization's key | `initialize_org_crypto` |
| `Organization(id)` (private) | an organization's private key, used in the account-recovery upgrade | the account-recovery code, not unlock |
| `LocalUserData` | a key for data that stays on this device | `initialize_user_crypto`, in its post-unlock step (`on_unlock_handler`) |
| `Local(id)` | any key unwrapped for the length of one operation | `unwrap_symmetric_key` and similar |
| `Master` | declared, and not used anywhere **[FACT]** (no use of `SymmetricKeySlotId::Master` in `crates/` or `bitwarden_license/`) | nothing |

## The store and the context

There are two types, and the difference between them is the whole design.

| | `KeyStore` | `KeyStoreContext` |
|---|---|---|
| What it is | the table of slots, shared by the whole client | a short-lived view of the store that can do crypto |
| How long it lives | as long as the `Client` | one operation |
| How you get one | `client.internal.get_key_store()` | `key_store.context()` |
| What it locks | nothing by itself | a read lock on the store (`context_mut()` takes the write lock) |
| Extra slots | none | its own `Local` slots, wiped when it is dropped |

`KeyStore` is a shared pointer around a lock around the table. In Rust that reads as `Arc<RwLock<KeyStoreInner>>`: `Arc` is a reference-counted shared pointer, and `RwLock` lets many readers or one writer in at a time.

```code lang=rust file=crates/bitwarden-crypto/src/store/mod.rs
@note line=4: Cloning a `KeyStore` copies the pointer. Every clone sees the same slots.
@note line=8: Three tables, one per kind of key. `Box<dyn StoreBackend<...>>` means "some type that implements the `StoreBackend` trait".
pub struct KeyStore<Ids: KeySlotIds> {
    // We use an Arc<> to make it easier to pass this store around, as we can
    // clone it instead of passing references
    inner: Arc<RwLock<KeyStoreInner<Ids>>>,
}

struct KeyStoreInner<Ids: KeySlotIds> {
    symmetric_keys: Box<dyn StoreBackend<Ids::Symmetric>>,
    private_keys: Box<dyn StoreBackend<Ids::Private>>,
    signing_keys: Box<dyn StoreBackend<Ids::Signing>>,
    security_state_version: u64,
    cipher_suite: CipherSuite,
}
```

Source: [`store/mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/store/mod.rs#L98-L126). The excerpt leaves out the lines between the two structs.

Rules that follow from this, which you will meet when reading feature code:

- **A context must not be held across an `.await`.** It holds a lock, so holding it across an `.await` can deadlock. The repository's Clippy config (`await-holding-invalid-types`) flags it. (Clippy is Rust's lint tool.) The type is also `!Send`, which means it cannot move to another thread. Code opens a context, does its crypto, and lets it go before the next network call.
- **Unwrapping a key gives you a slot name, not a key.** `ctx.unwrap_symmetric_key(User, &wrapped)` decrypts the wrapped key and returns a new `Local(id)`. You pass that id to the next call.
- **Keeping a key means moving it to a named slot.** `ctx.persist_symmetric_key(from, to)` does that, and needs the write lock. Only the unlock code should need it.

## The ten ways to unlock

`InitUserCryptoMethod` is the enum that says how the user key is obtained. TypeScript sees it as a union of objects with one field each, such as `{ masterPasswordUnlock: { ... } }`.

| Method | The user key comes from |
|---|---|
| `MasterPasswordUnlock` | the master password, stretched, unwrapping a stored copy |
| `ClientManagedState` | the state bridge (WASM builds only). This is the rebuild in step 6 above. |
| `DecryptedKey` | the caller, who already has the key. Used for biometrics and "never lock". |
| `Pin`, `PinState`, `PinEnvelope` | a PIN. The three differ in where the PIN-protected copy is stored and in what format. |
| `AuthRequest` | another device that approved a login request |
| `DeviceKey` | a key kept on a trusted device |
| `KeyConnector`, `KeyConnectorUrl` | an organization's Key Connector server (a server the organization runs that holds a key for members who sign in with SSO and have no master password) |

Source: [`key_management/crypto.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/crypto.rs#L105-L173). All ten end in the same function, `initialize_user_crypto_decrypted_key`, which refuses to run if the user slots are already filled ([`internal.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/client/internal.rs#L297-L344)). After `KeyStore::clear()` empties those slots, the check no longer blocks it. TypeScript builds new clients for a different reason: the WASM SDK does not yet keep long-lived instances (`wasm_unlock_state.rs`).

<!-- chapter: 3. How one item gets decrypted -->

## Two small traits

A type that can be decrypted implements two traits. (A trait is Rust's interface.)

- **`IdentifyKey`** answers "which slot holds my key?".
- **`Decryptable`** does the work, given a context and a slot.

This is the whole of both for a folder:

```code lang=rust file=crates/bitwarden-vault/src/folder/folder_models.rs
@note line=3: A folder is always encrypted with the user key.
@note line=7: Reads as: "`Folder` can be decrypted, using a symmetric slot, into a `FolderView`."
@note line=15: `name` is an `EncString`. Its own `decrypt` takes the same context and slot.
@note line=15: `.ok().unwrap_or_default()` turns a decrypt failure into an empty name. The folder still loads.
impl IdentifyKey<SymmetricKeySlotId> for Folder {
    fn key_identifier(&self) -> SymmetricKeySlotId {
        SymmetricKeySlotId::User
    }
}

impl Decryptable<KeySlotIds, SymmetricKeySlotId, FolderView> for Folder {
    fn decrypt(
        &self,
        ctx: &mut KeyStoreContext<KeySlotIds>,
        key: SymmetricKeySlotId,
    ) -> Result<FolderView, CryptoError> {
        Ok(FolderView {
            id: self.id,
            name: self.name.decrypt(ctx, key).ok().unwrap_or_default(),
            revision_date: self.revision_date,
        })
    }
}
```

Source: [`folder/folder_models.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/folder/folder_models.rs#L42-L79). The excerpt leaves out the matching `impl` blocks for `FolderView`.

And this is the store method that joins them:

```code lang=rust file=crates/bitwarden-crypto/src/store/mod.rs
@note line=3: Type parameters with bounds. Read it as "any `Data` that is both `Decryptable` and `IdentifyKey`".
@note line=9: Ask the item which slot.
@note line=10: Open a context (read lock), decrypt, drop the context at the end of the line.
    pub fn decrypt<
        Key: KeySlotId,
        Data: Decryptable<Ids, Key, Output> + IdentifyKey<Key>,
        Output,
    >(
        &self,
        data: &Data,
    ) -> Result<Output, crate::CryptoError> {
        let key = data.key_identifier();
        data.decrypt(&mut self.context(), key)
    }
```

Source: [`store/mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/store/mod.rs#L252-L262).

## A vault item has one more step

- **A vault item (a cipher) picks its slot at run time.** If it belongs to an organization, the slot is `Organization(id)`. Otherwise it is `User`. [`cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher.rs#L1431-L1438)
- **An item can also carry its own key.** `Cipher.key` is that key, wrapped with the user or organization key. `decrypt_cipher_key` unwraps it into a `Local` slot and the fields are decrypted with that. If the item has no key of its own, the fields use the user or organization key directly. [`cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher.rs#L835-L844)
- **Lists are decrypted in parallel on native builds.** `KeyStore::decrypt_batch` (used by `decrypt_list` and, for ciphers, by `decrypt_large_vec`) splits the list into pieces of at least 50 items and gives each piece its own context on a thread pool (the `rayon` library). The context's `Local` slots are cleared after each item. In a WASM build there is one thread, so the pieces run one after another. **[INFERENCE for WASM: a comment in `store/mod.rs` says WASM "has a single thread"; not measured]**

```diagram title="Which key opens which (simplified)"
flowchart TD
  MP["master password"] -->|"stretched by the KDF"| MK["master key"]
  MK -->|"stretched master key unwraps"| UK["user key<br/>slot User"]
  PIN["PIN, device key,<br/>another device, Key Connector"] -->|"other ways in"| UK
  UT["V2 upgrade token<br/>(V1 accounts only, when sent)"] -.->|"V1 user key unwraps it,<br/>the V2 user key inside fills User"| UK
  UK -->|unwraps| PK["private key<br/>slot UserPrivateKey"]
  UK -->|unwraps| SK["signing key<br/>slot UserSigningKey"]
  PK -->|opens| OK["organization key<br/>slot Organization(id)"]
  UK -->|unwraps| CK["an item's own key<br/>slot Local(id)"]
  OK -->|unwraps| CK
  CK -->|decrypts| F["fields: name, password, notes"]
```

<!-- chapter: 4. What the encrypted strings contain -->

## EncString

An **`EncString`** is the text form of one encrypted value. Most encrypted fields in the vault are one. Items in the newer blob format keep all their fields in one sealed `DataEnvelope` instead (see the safe module below). The shape is a type number, a dot, then base64 parts joined by `|`.

| Type | Looks like | What it is | Status |
|---|---|---|---|
| `0` | `0.iv\|data` | AES-256-CBC with no integrity check | parsed. Refused when decrypting data and when unwrapping keys in the key store. Still accepted for one job: unwrapping a legacy user key wrapped with the master key or PIN key (`decrypt_user_key` in `master_key.rs`) or with the Key Connector key (`KeyConnectorKey::decrypt_user_key`), with no integrity check. |
| `2` | `2.iv\|data\|mac` | AES-256-CBC with an HMAC-SHA256 check | what older accounts use for everything |
| `7` | `7.data` | a COSE message (a standard binary container for encrypted data) | what newer accounts use |
| `3` to `6` | `4.data` | RSA. A separate type, `UnsignedSharedKey`, used to share a key with a person. | used for organization keys |

Source: [`symmetric.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/enc_string/symmetric.rs#L27-L29).

- **Parsing an `EncString` does not fail.** Text that does not parse is kept as an "unparseable" value and fails later, when something tries to decrypt it. **[FACT]** ([`symmetric.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/enc_string/symmetric.rs#L108-L136)). A separate `parse_strict` rejects them up front.
- **`EncString` crosses to TypeScript as a tagged string.** In the TypeScript declared from Rust, `EncString` is `Tagged<string, "EncString">`: a string at run time, but a plain `string` is not accepted where an `EncString` is expected. `UnsignedSharedKey`, `SymmetricKey` and `SignedPublicKey` are declared the same way.

## Two generations of account keys

The server sends each account's wrapped keys in one of two shapes. The enum is `WrappedAccountCryptographicState` ([`account_cryptographic_state.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/account_cryptographic_state.rs#L98-L118)).

| | V1 | V2 |
|---|---|---|
| User key algorithm | AES-256-CBC-HMAC | XAES-256-GCM |
| Wrapped private key | yes | yes |
| Wrapped signing key | no | yes (ML-DSA-44, the only signature algorithm in the code) |
| Signed public key | no | yes |
| Signed security state | no | yes. Its doc comment says it "protects against cryptographic downgrades". |

You do not choose between these. `set_to_context` reads what the server sent and checks that the user key is of the matching kind.

## The safe module

The safe module's README asks new features to use the types in `bitwarden-crypto/src/safe/` first, before lower-level primitives such as raw `EncString`s. Each one is an envelope (a sealed container that records what it holds and how it was sealed):

- **`DataEnvelope`** seals a whole struct, such as one vault item, as one blob.
- **`SymmetricKeyEnvelope`** wraps one symmetric key with another.
- **`PasswordProtectedKeyEnvelope`** wraps a key with a password or PIN.
- **`SecretProtectedKeyEnvelope`** wraps a key with a high-entropy secret. Its namespaces name three uses at this commit: organization invite links, registration through an open invite, and Windows Hello unlock in the desktop app ([`secret_protected_key_envelope.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/safe/secret_protected_key_envelope.rs#L527-L538)). Unlocking with a passkey does not use it today. There the key made from the passkey's PRF output decrypts a private key kept for that passkey, and that private key opens the user key. This is a rotateable key set ([`rotateable_key_set.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/keys/rotateable_key_set.rs) in the SDK), and the clients still do it in TypeScript ([`webauthn-login.strategy.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/auth/src/common/login-strategies/webauthn-login.strategy.ts#L65-L90)).

<!-- chapter: 5. Where keys still leave Rust -->

## The stated rule and the exceptions

The key hierarchy README in the crypto crate states the rule and notes that it is not yet fully upheld:

> This is currently not strictly upheld, but will be upheld for all future cryptographic modifications, and migrated towards. Only passwords and high-entropy secrets ever cross the SDK boundary. **Keys never leave the SDK.**

Source: [`key_hierarchy/README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/safe/key_hierarchy/README.md).

These are the exceptions that exist today.

| Exception | What crosses | Where |
|---|---|---|
| The user key copy on the web | the user key, from Rust to TypeScript state and back | `copy_user_key_to_state`, chapter 1 |
| `get_user_encryption_key()` | the user key, as base64, returned to the caller | [`crypto.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/key_management/crypto.rs#L459-L468) |
| `InitUserCryptoMethod::DecryptedKey` | the user key, passed in by the caller | biometric and never-lock unlock |
| `CipherView.key` | an item's own decrypted key, as a field of the decrypted item | [`cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher.rs#L481) |
| `dangerous_get_symmetric_key` and two siblings | a reference to the raw key, inside Rust | 102 call lines in 36 files outside the crypto crate, test code included |
| `PureCrypto` | any key, passed in as bytes on every call | below |
| SSO login with trusted-device encryption or admin approval, and WebAuthn PRF login | the user key, decrypted in TypeScript (through `EncryptService`), then passed in as `DecryptedKey` | `sso-login.strategy.ts`, `DeviceTrustService`, `AuthRequestService`, `webauthn-login.strategy.ts` |
| Shared unlock | the user key, sent over IPC to another app (behind a feature flag that is off by default) | `bitwarden-shared-unlock`, chapter 7 |

The three `dangerous_get_*` methods are marked deprecated. They do not send a key to TypeScript by themselves, but each call is a place where feature code holds raw key bytes ([`context.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/store/context.rs#L581-L623)).

## PureCrypto

`PureCrypto` is a set of 27 static functions exported to TypeScript that do crypto with a key the caller supplies. There is no client and no key store involved. Its own comment:

```code lang=rust file=crates/bitwarden-wasm-internal/src/pure_crypto.rs
/// This module represents a stopgap solution to provide access to primitive crypto functions for JS
/// clients. It is not intended to be used outside of the JS clients and this pattern should not be
/// proliferated. It is necessary because we want to use SDK crypto prior to the SDK being fully
/// responsible for state and keys.
#[bitwarden_ffi::wasm_object]
pub struct PureCrypto {}
```

- **The TypeScript `EncryptService` is built on it.** `EncryptServiceImplementation` calls `PureCrypto.symmetric_encrypt_string(plainValue, key.toEncoded())` and similar. So any TypeScript code that still encrypts or decrypts with a key it holds is already running Rust crypto. [`services/encrypt.service.implementation.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/legacy-crypto/src/services/encrypt.service.implementation.ts)
- **22 of the 27 functions have a caller in non-test TypeScript.** Counted by searching clients for `PureCrypto.<name>` outside `*.spec.ts`.
- **The file sits in a Platform crate and belongs to Key Management.** CODEOWNERS has a line for exactly `crates/bitwarden-wasm-internal/src/pure_crypto.rs`.

<!-- chapter: 6. What protects a key in memory -->

## Zeroize, and nothing more

- **The key store has one backend, and it is a `HashMap`.** Its comment says "No protections are provided for the keys stored in this backend, beyond enforcing zeroization on drop." [`implementation/basic.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/store/backend/implementation/basic.rs)
- **Zeroize means: overwrite with zeros before the memory is given back.** The crypto crate installs a global allocator, `ZeroizingAllocator`, that does this for every allocation in the program, not only for keys. A Cargo feature named `no-memory-hardening` turns it off. [`lib.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-crypto/src/lib.rs#L11-L13)
- **There is no locked or hidden memory.** A comment in the backend module mentions implementations "in testing" that use `mlock` and `memfd_secret` (operating system calls that keep memory out of swap and out of other processes' reach). They are not at the pinned commit: at `3bc96009` the backend factory returns only `BasicBackend`. Files using `mlock` and `memfd_secret` exist on the branch `ps/secure-crypto-service-backends`, which is not merged into that commit. **[FACT]**
- **A live key is readable by anything that can read the process.** In a browser that includes the JS heap, where the user key also sits (chapter 1).
- **`Sensitive<T>` hides a value from logs. It does not zeroize it.** It is a wrapper whose debug and display output is `[REDACTED]`, and it has no zeroize code of its own. It comes up again on [3.6](3-6-flight-recorder.md).

## The test for this

`crates/memory-testing` builds a small native Linux program, makes keys, drops them, takes a core dump (a copy of the process's memory), and searches the dump for the key bytes. It checks the zeroize promise for the key types.

- **It does not test the key store.** **[FACT]** `crates/memory-testing` has no reference to `KeyStore`.
- **It does not test a WASM build.** The memory test does not cover whether freed WASM memory is zeroed in a browser the same way. **[INFERENCE: the allocator is the same Rust code, so it should be]**

<!-- chapter: 7. Lock, and the client that is coming -->

## What exists in Rust and is not used from TypeScript yet

Rust already has an explicit lock. It empties the key store and clears the TypeScript copy through the bridge, and it keeps the client alive:

```code lang=rust file=crates/bitwarden-unlock/src/unlock_client.rs
@note line=2: `clear()` empties every slot. Outside tests, its only other caller is the commercial access connector's session teardown.
@note line=7: Compiled only into the WASM build.
    pub async fn lock(&self) {
        self.client.internal.get_key_store().clear();

        // Same gate as `copy_user_key_to_state`, which copies the unlocked user key to the state
        // bridge only on WASM. Clients on other bindings keep their SDK instance for the whole
        // unlocked session, so unlocking never puts the key there for them.
        #[cfg(feature = "wasm")]
        {
            let bridge = self.client.km_state_bridge();
            if bridge.is_bridge_registered() {
                bridge.clear_user_key().await;
            }
        }
    }
```

Source: [`src/unlock_client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-unlock/src/unlock_client.rs#L243-L256).

On the TypeScript side, `DefaultSdkService` has the matching methods, and they are empty:

```code lang=ts file=libs/common/src/platform/services/sdk/default-sdk.service.ts
  async unlock(
    userId: UserId,
    request: SdkUnlockRequest,
  ): Promise<Rc<PasswordManagerClient> | null> {
    return null;
  }

  async lock(userId: UserId): Promise<void> {}

  logout(userId: UserId): void {}
```

Source: [`sdk/default-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/default-sdk.service.ts#L150-L159).

- **The direction is one long-lived client per user that is unlocked and locked in place. [INFERENCE]** The evidence: these stubs, `UnlockClient::lock`, and a comment in `wasm_unlock_state.rs` saying the WASM SDK "currently does not hold persistent SDK instances" and eventually will.
- **Until then, mobile and web differ.** The comment in `lock` above says other bindings "keep their SDK instance for the whole unlocked session". On the web the client is rebuilt from TypeScript state.

## Sharing an unlock between apps

Shared unlock lets one unlocked Bitwarden app unlock another on the same machine, for example the desktop app unlocking the browser extension. It sends the user key over the IPC channel. The crate is `bitwarden-shared-unlock` (Key Management). It is behind the feature flag `innovation-sprint-shared-unlock-part-2`, which defaults to off ([`enums/feature-flag.enum.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/enums/feature-flag.enum.ts#L58)). How the message travels is on [3.5 IPC](3-5-ipc.md).

<!-- chapter: 8. Where is what -->

```filetree
. crates/
  . bitwarden-crypto/ -- Key Management. The key store, EncString, envelopes, signing.
    . src/store/mod.rs -- KeyStore: decrypt, encrypt, decrypt_list, context(), clear()
    . src/store/context.rs -- KeyStoreContext: unwrap, wrap, persist, the dangerous_get_* methods
    . src/store/backend/ -- the one backend, a HashMap that zeroizes
    . src/traits/ -- IdentifyKey, Decryptable, the encrypt traits, key_slot_ids!
    . src/enc_string/ -- EncString and UnsignedSharedKey, parsing and formats
    . src/safe/ -- the envelope types, and the key hierarchy README
    . src/keys/ -- the key types themselves
  . bitwarden-crypto-primitives/ -- Key Management. Holds the cipher library dependencies (aes, cbc, rsa, ml-dsa and others) that bitwarden-crypto builds on.
  . bitwarden-crypto-cipher-suite/ -- Key Management. Picks algorithms, for example which KDF.
  . bitwarden-core/
    . src/client/internal.rs -- Platform. Where the Client holds its KeyStore.
    . src/key_management/ -- Key Management, inside a Platform crate.
      . mod.rs -- the slot names
      . crypto.rs -- initialize_user_crypto, initialize_org_crypto, the ten methods
      . account_cryptographic_state.rs -- V1 and V2, set_to_context
      . wasm_unlock_state.rs -- the user key copy to and from TypeScript
      . state_bridge.rs -- the bridge Rust uses to call TypeScript state
  . bitwarden-unlock/ -- Key Management. UnlockClient: unlock, lock.
  . bitwarden-shared-unlock/ -- Key Management. Unlocking one app from another.
  . bitwarden-wasm-internal/src/pure_crypto.rs -- Key Management. Crypto with a key passed in.
  . memory-testing/ -- Platform by default. The core-dump test.
. protocols/ -- Key Management. Formal models of two protocols, checked with a tool named Verifpal.
```

In clients, the files this page leans on:

```filetree
. libs/
  . unlock/src/default-unlock.service.ts -- every unlock path; builds the InitUserCryptoMethod
  . common/src/platform/services/sdk/
    . default-sdk.service.ts -- builds and rebuilds each user's client
    . register-sdk.service.ts -- the short-lived register client
  . common/src/key-management/
    . state-definitions.ts -- USER_KEY
    . state-bridge.ts -- JsWasmStateBridge, the object Rust calls
  . legacy-crypto/src/services/encrypt.service.implementation.ts -- EncryptService on top of PureCrypto
```

```callout tone=decision title="What to take from this page first, and what can wait"
- **First:** what a slot is; that a context is short-lived and must not cross an `.await`; that the client is replaced on unlock and lock; where the user key is copied to TypeScript.
- **Useful when reviewing:** the list of exceptions in chapter 5.
- **Can wait:** the cipher formats, V1 against V2, the envelope internals, the formal protocol models. `CODEOWNERS` gives them to Key Management.
```

<!-- chapter: 9. Docs versus code, and gaps -->

## Where the docs and the code disagree

| The docs say | The code does |
|---|---|
| Each login strategy sets the user key, decrypting it with a master key held in state (authentication deep dive) | The password strategy calls `unlockWithMasterPassword` and the API-key strategy calls `unlockWithKeyConnector`, so Rust derives or fetches the key and unwraps the user key **[FACT]**. The login-with-device (auth request) strategy is handed an already-decrypted user key, and the WebAuthn PRF and SSO trusted-device paths decrypt the user key in TypeScript through `EncryptService`. All three pass it in as `DecryptedKey` **[FACT]**. |
| "Keys never leave the SDK" (key hierarchy README) | Eight kinds of exception, listed in chapter 5. The README itself says the rule is not yet upheld. |
| Other backends using `mlock` and `memfd_secret` are "in testing" (comment in the backend module) | Only the `HashMap` backend is at the pinned commit. |
| The crypto crate README calls the crate "Bitwarden Cryptographic primitives" and shows encrypting with a raw key | The cipher library dependencies are in `bitwarden-crypto-primitives`, not in `bitwarden-crypto`. |
| `key_management/crypto.rs` opens with "Mobile specific crypto operations" | It is the unlock path for the web too. |
| The Rust code style page uses `crates/bitwarden-crypto/src/aes.rs` as the file in its module-docs example | That file does not exist at the pinned commit. |

Docs read: [`sdk/client-patterns.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/client-patterns.md), [`cryptography/crypto-guide.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/cryptography/crypto-guide.md), [`authentication/index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/deep-dives/authentication/index.md).

## Not checked

- **No unlock was run.** The flow in chapter 1 is read from the code on both sides. Nothing was observed in a running app.
- **Which processes host per-user clients on desktop** (renderers, extension background, CLI) was not checked. Only `MainSdkService.userClient$` failing was checked.
- **The PIN, device key, auth request and Key Connector paths were not followed** past the enum.
- **Where `USER_KEY` memory state is physically kept in each app** (for example extension session storage) was not checked here. It belongs to the state pages of the clients part.
- **The cryptography itself was not reviewed.** This page describes structure, not whether the constructions are sound.
- **Mobile unlock was not traced** in the iOS or Android repositories.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
