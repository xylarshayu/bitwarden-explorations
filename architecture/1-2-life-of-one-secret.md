---
title: "The life of one secret: what the server can and cannot see"
objective: Follow one saved password from the moment it is typed to the row the server stores, and back out on another device. Along the way, meet every key in the chain, see exactly which values the server can read, and learn which code does the encrypting.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

This is page 1.2 of the set. It explains Bitwarden's encryption model by following one secret. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **The server stores locked values (FACT):** every name, username, password, note and URL reaches the server already encrypted. The server stores those strings without opening them. It never holds a key that opens them.
- **A chain of keys, each locking the next (FACT):** an item is locked by its own **cipher key**. For a personal item, the cipher key is locked by the account's **user key**. The user key is locked by a key rebuilt from the **master password** each time you unlock. The server holds all the locked forms and none of the keys.
- **The password is never sent (FACT):** to log in, the client sends a hash made from the master key. The server stores a hash of that hash.
- **Some things are readable on the server (FACT):** your email, how many items you have, each item's type and dates, which folder it is in, which collection and organization it belongs to, device names and IP addresses in event logs. This list is read from the server's tables. Bitwarden's docs name three exceptions to the rule and count dates as metadata.
- **The encrypting happens in Rust (FACT):** the TypeScript apps hand the work to the SDK, a Rust library that runs inside each app as WebAssembly. TypeScript decides when to encrypt. Rust does it.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

**Four words used on this page:**

| Word | Meaning |
|---|---|
| **cipher** | Bitwarden's name, in code, for one vault item: a login, card, note and so on. The table is `Cipher`, the service is `CipherService`. |
| **wrap** | To encrypt one key with another key. "The user key wraps the cipher key" means the cipher key is stored encrypted, and only the user key opens it. |
| **KDF** | Key derivation function. A deliberately slow calculation that turns a password into a key, so that guessing passwords is expensive. |
| **SDK** | The Rust library in the `sdk-internal` repo. It is compiled to WebAssembly for the TypeScript apps and to native code for mobile. Page [3.0](3-0-sdk-map.md) covers it. |

The figure below is the whole model. The left side is one device. The right side is the server's database. A dot on the left is where a key opens a locked value that the server keeps. Step through it.

```stepper figure=figures/1-2-key-chain.svg title="One password, from the form to the database and back"
code: e-item sdk-internal crates/bitwarden-vault/src/cipher/cipher_client/create.rs | create_cipher picks the format and encrypts
code: e-ck sdk-internal crates/bitwarden-vault/src/cipher/cipher.rs | load_cipher_key_slot makes the cipher key
code: cipher server src/Api/Vault/Controllers/CiphersController.cs | Post checks the request and saves the row
code: c-plain server src/Sql/dbo/Vault/Tables/Cipher.sql | every column of the row
code: u-key server src/Core/Entities/User.cs | Key, PrivateKey, MasterPassword
code: e-kdf sdk-internal crates/bitwarden-crypto/src/keys/kdf.rs | the two KDFs and their defaults
code: e-stretch sdk-internal crates/bitwarden-crypto/src/keys/utils.rs | stretch_key
code: e-uk sdk-internal crates/bitwarden-crypto/src/keys/master_key.rs | decrypt_user_key
code: hash sdk-internal crates/bitwarden-crypto/src/keys/master_key.rs | derive_master_key_hash
code: u-hash server src/Core/Auth/UserFeatures/UserMasterPassword/MasterPasswordService.cs | the "hash-of-hash" comment

# A password is typed into a new Login item
parts: item
key: In readable form, the item exists only in the memory of the app you typed it into.
changed: One readable item exists, on one device.

The vault is unlocked, so the user key is already in memory. Nothing has been sent yet.

# The SDK locks the fields with a cipher key
parts: cipherkey e-item item
key: Every item gets its own random key, the cipher key, and the fields are encrypted with it before anything leaves the app.
changed: The name, username, password, notes and URLs are now unreadable strings.

The app calls the SDK to save. The SDK makes a new cipher key for this item and encrypts each field with it. (In the newer "blob" format the cipher key locks one more short-lived key, and that key seals all the fields together. The chapter "What a saved item looks like" shows both.)

# The user key locks the cipher key
parts: userkey e-ck cipherkey
key: One user key per account wraps the cipher key of every personal item, so the server can store the cipher key too, in locked form.
changed: The cipher key now also exists as a locked string.

A stolen cipher key opens one item. The user key is the one that matters: it opens them all.

# The locked values cross to the server
parts: r-data r-ckey cipher c-key c-data
key: The request carries the locked fields and the locked cipher key, and the server puts both into one row without opening either.
changed: A Cipher row exists in the database.
changed: The server holds two locked values for this item and no key for either.

The server checks that you may write this item and, for the older field-by-field format, that several fields have the shape of encrypted strings. It cannot check what is inside them. For that older format the server packs the locked field strings into the `Data` JSON itself; a blob arrives as one `Data` string and is stored as sent.

# The same row has columns the server can read
parts: c-plain
key: The item's type, its dates, its folder and whether it is a favourite are stored in the clear, in their own columns.
changed: The server knows you saved a Login today. It does not know for which site.

The chapter "What the server can read" lists every readable value.

# The user key is random, and the server keeps it locked too
parts: userkey r-ukey user u-key
key: The user key was made by the app when the account was created, it is not derived from the password, and the server stores only a wrapped copy.
changed: Nothing new. This row was written at registration.

Because the user key is random, changing the master password re-wraps one key. It does not re-encrypt the vault.

# The master password rebuilds the key that opens it
parts: password e-kdf masterkey e-stretch stretched e-uk
key: Password and salt go through the slow KDF to make the master key, a quick second step stretches it, and the stretched master key unwraps the user key.
changed: The user key is in memory. The vault is unlocked.

This runs on the device at every login and every unlock with the master password. The salt is normally the email address.

# Login proves the password without sending it
parts: masterkey e-hash hash e-send u-hash u-plain
key: The app sends one more hash of the master key, and the server stores a hash of that, so neither the password nor the master key ever reaches it.
changed: The server can say yes or no to a login. It still cannot unwrap the user key.

The server also keeps the email and the KDF settings in the clear. A new device asks for those settings before login, so it can run the same KDF.

# Another device runs the same chain, top to bottom
parts: password e-kdf masterkey e-stretch stretched e-uk userkey e-ck cipherkey e-item item r-ukey r-ckey r-data
key: Sync hands the second device the same locked values. On that device the password rebuilds the master key and stretched master key, and those unwrap the user key and then the cipher key.
changed: The readable item now exists on two devices, and still nowhere else.
```

<!-- chapter: The chain of keys -->

**The answer first:** four keys sit between your master password and one saved password: the master key, the stretched master key, the user key and the cipher key. The first two are derived from the password. The user key and cipher keys are random. The table also lists the master password hash, which proves the password and locks nothing.

| Key | How it comes to exist | What it locks | Where it lives |
|---|---|---|---|
| **master key** | KDF over the master password and a salt. 32 bytes. | Nothing directly. | Device memory, briefly, during login or unlock. |
| **master password hash** | One more PBKDF2 round over the master key. | Nothing. It is proof of the password. | Sent to the server at login. |
| **stretched master key** | HKDF over the master key. HKDF is a fast, standard way to expand one key into two. | The user key. | Device memory, briefly. |
| **user key** | Random. Made by the app at registration. | The cipher key of every personal item, the account's private key, folder names. | Device memory while unlocked. Wrapped copy on the server in `User.Key`. |
| **cipher key** | Random. One per item, made by the SDK (an AES-256-CBC with HMAC key). | That item's fields and its attachment keys. In the newer blob format it wraps a content key made for each save, and that key seals the fields. | Wrapped copy in `Cipher.Key`. |

- **The KDF has two choices (FACT):** PBKDF2-SHA256 with 600,000 iterations by default, or Argon2id with 6 iterations, 32 MiB of memory and parallelism 4 by default. Both sets of defaults are in [`kdf.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-crypto/src/keys/kdf.rs).
- **The salt is usually the email (FACT):** it is trimmed and lowercased. The server now also has a `MasterPasswordSalt` column, and uses it when it is set, so the salt no longer has to be the email. See `GetMasterPasswordSalt` in [`User.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Entities/User.cs).
- **The server hashes the hash again (FACT):** it stores the result of a second hash over the hash it receives. The hasher sits in ASP.NET Identity's password hasher slot, but it is Bitwarden's own [`UserPasswordHasher`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/KeyManagement/PasswordHashing/UserPasswordHasher.cs), which calls the package `Bitwarden.Server.Sdk.PasswordHashing`. A code comment in [`MasterPasswordService.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/UserMasterPassword/MasterPasswordService.cs) calls the stored value a "hash-of-hash".
- **Old items may have no cipher key (FACT):** for those, the SDK falls back to the user key (or the organization key) directly (`decrypt_cipher_key` in [`cipher.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-vault/src/cipher/cipher.rs)). Every item the SDK encrypts today gets one (`load_cipher_key_slot`).
- **Attachments add one more layer (FACT):** newer attachments each have their own key, wrapped by the cipher key. Older attachments without a key are encrypted with the cipher key directly.

## Organizations: sharing a key between people

An organization is a group of users who share items. Its items are locked the same way, with one change: the cipher key is wrapped by the **organization key** in place of the user key.

- **Each member gets the organization key (FACT):** it is encrypted to that member's RSA public key and stored per member in `OrganizationUser.Key`.
- **Each member's RSA private key is wrapped by their user key (FACT):** so unlocking your vault also gives you your organization keys.
- **Org items use a different key slot in the SDK (FACT):** `Organization(id)` where a personal item uses `User`.

```diagram title="How an organization key reaches a member"
flowchart LR
  UK[user key] -- unwraps --> PK[member's RSA private key]
  PK -- decrypts --> OK[organization key]
  OK -- unwraps --> CK[cipher key of a shared item]
  CK -- decrypts --> F[the item's fields]
```

## Two generations of account encryption

The code calls them V1 and V2, and supports both. Which one an account has depends on when and how it was created, and on whether it has been upgraded.

| | V1 | V2 |
|---|---|---|
| **User key** | AES-256-CBC with HMAC | XAES-256-GCM |
| **Extra account keys** | RSA key pair | RSA key pair, a signing key (ML-DSA-44), a signed "security state" that stops a downgrade |
| **Personal items** | Each field encrypted on its own | One sealed blob per item, when the SDK saves it and the security state is version 2 or higher (new V2 accounts start at 2) |
| **Who gets it (FACT)** | Existing accounts | New password registrations through the SDK |

- **V2 is what the SDK creates for a new account (FACT):** `make_user_password_registration` in [`crypto.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-core/src/key_management/crypto.rs) builds V2 keys and takes the KDF from `default_kdf_for_new_account`, which is Argon2id outside FIPS mode.
- **The automatic move of old accounts to V2 is behind a flag (FACT):** `force-upgrade-v2-encryption`, default off in the clients' flag list.
- **Whether this is in a released build was not checked.** The claim is about the code on `main`.

<!-- chapter: What a saved item looks like -->

**The answer first:** an encrypted value is a short string with a type number in front. The server can tell that a value is encrypted and with which scheme. It cannot tell what it says.

Bitwarden calls that string an **EncString**. Its forms:

| Starts with | Scheme | Shape |
|---|---|---|
| `2.` | AES-256-CBC with an HMAC check | `2.<iv>\|<data>\|<mac>`, each part base64 |
| `7.` | A COSE message (a standard binary envelope), used by V2 keys | `7.<bytes>` in base64 |
| `3.` to `6.` | RSA, for a key shared to someone's public key | `4.<data>` for example |
| `0.` | Old AES-CBC with no check. Read only for legacy data. | `0.<iv>\|<data>` |

The type numbers are defined in Rust and mirrored in TypeScript: types 0, 2 and 7 in [`symmetric.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-crypto/src/enc_string/symmetric.rs), and the RSA types 3 to 6 in `asymmetric.rs` beside it.

## The older format: one EncString per field

This is what `Cipher.Data` holds for a Login saved in the older format: any organization item, and personal items not written as a blob (for example on a V1 account). It is an example with placeholders, not real data. When the server builds this JSON from the request's fields, it leaves out properties that are null, so an item with no TOTP secret has no `Totp` key at all.

```code lang=json file="Cipher.Data, field by field"
@note line=2: Locked. The server cannot read the item's name.
@note line=5: Readable. The match setting for the URL is stored as a plain number.
@note line=6: Readable. A custom field's type (text, hidden, checkbox) is plain.
@note line=7: Readable. The date in the password history is plain. The old password is locked.
{
  "Name": "2.<iv>|<data>|<mac>",
  "Username": "2.<iv>|<data>|<mac>",
  "Password": "2.<iv>|<data>|<mac>",
  "Uris": [{ "Uri": "2.<iv>|<data>|<mac>", "Match": 0 }],
  "Fields": [{ "Name": "2.<...>", "Value": "2.<...>", "Type": 0 }],
  "PasswordHistory": [{ "Password": "2.<...>", "LastUsedDate": "2026-12-01T10:00:00Z" }]
}
```

## The newer format: one sealed blob

For a personal item on a V2 account, the SDK seals the whole item into one envelope. The server sees three keys of JSON and nothing of the structure inside.

```code lang=json file="Cipher.Data, blob format"
@note line=1: The server looks for this key to tell the two formats apart.
{ "format_version": 1, "wrapped_cek": "2.<iv>|<data>|<mac>", "envelope": "<base64>" }
```

- **When the blob is used (FACT):** only when the SDK encrypts an item that has no organization and the account's security state is version 2 or higher. The rule is one line, `should_use_blob_encryption`, in [`mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-vault/src/cipher/cipher_client/mod.rs).
- **Blobs for organization items are not built at this commit (FACT):** the cipher README in the SDK says organization items use the older format and that blob support for them is tracked in a ticket ([`README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-vault/src/cipher/README.md)).
- **What the blob hides that the older format shows (FACT):** URL match settings, custom field types, password history dates, and whether a TOTP secret is set.
- **How the server tells them apart (FACT):** `IsDataBlobEncrypted` in [`Cipher.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Entities/Cipher.cs) checks for a top-level `format_version`.

<!-- chapter: What the server can read -->

**The answer first:** the server cannot read what you stored. It can read the shape of your vault and who you are.

Bitwarden's name for the principle is **"P01: Servers are zero knowledge"** ([`01-servers-are-zero-knowledge.mdx`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/security/principles/01-servers-are-zero-knowledge.mdx)). The same document lists three named exceptions, and a sibling document, `definitions.mdx`, counts created and updated dates as less sensitive metadata. The code stores those dates in readable form.

| About | The server can read | The server cannot read |
|---|---|---|
| **Your account** | Email, name, KDF settings and salt, public key, whether you pay | Master password, master key, user key, private key |
| **One item** | Type (login, card and so on), created and changed dates, deleted date, whether it asks for the password again | Name, username, password, notes, URLs, custom field values, TOTP secret |
| **Your structure** | Which folder each item is in, which items are favourites, how many items and folders you have | Folder names |
| **Organizations** | Organization name and billing email, who is a member, their role, which collection holds which item | Collection names, the organization key |
| **Attachments** | File size | File name, file contents |
| **Devices** | Device name, type, push token, last activity, app version | The device's keys |
| **Sends** (shared links) | Type, dates, view counts, the list of allowed recipient emails | The content |
| **Event logs** (organizations) | Which item was viewed or autofilled, when, by whom, from which IP address | What the item contains |
| **Two-step login** | The secret for an authenticator app, because the server must check your codes | |

All rows are FACT, read from the SQL tables in [`dbo/`](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Sql/dbo) and the SDK's models. The table is not complete: it covers the values a new engineer is most likely to ask about.

```callout tone=warning title="The three exceptions Bitwarden names itself"
- **Key Connector:** a self-hosted organization can run its own server that holds key material able to unlock its users' vaults, so they log in with single sign-on and no master password.
- **Icons:** to show a website's icon next to a login, the app asks Bitwarden's Icons service for it by domain name. That domain name is sent in the clear. The setting can be turned off.
- **Automatic confirmation policy:** an enterprise organization can let the browser extension of some administrators complete the key exchange for new members automatically, so the server can trigger that exchange without a person checking each member.
```

## What a copy of the database would give an attacker

- **It would give the shape of every vault (INFERENCE):** emails, item counts, types and dates, folder and organization structure, device names, event IP addresses.
- **The server adds its own layer to two User columns (FACT):** on its main save paths (`ProtectDataAndSaveAsync` in the Dapper `UserRepository`, a value converter in the Entity Framework `DatabaseContext`), the server encrypts `User.Key` and `User.MasterPassword` with ASP.NET Data Protection and prefixes the stored value with `P|`.
- **Where that layer is applied, the database alone is not enough to start guessing passwords (INFERENCE):** a copy without the server's data-protection keys holds only the protected forms.
- **With those server keys too, offline guessing becomes possible (INFERENCE):** the KDF settings, salt and wrapped user key would all be available. Each guess costs one full KDF run. A strong master password is what makes this fail.
- **It would not give any stored secret directly (INFERENCE):** no key that opens `Cipher.Data` is in the database.

<!-- chapter: Other ways to unlock -->

**The answer first:** every unlock method ends the same way, with the user key in memory. Each method is a different key wrapped around that same user key.

| Method | What wraps the user key | Where that wrapped copy lives |
|---|---|---|
| **Master password** | The stretched master key | Server (`User.Key`) and a local copy |
| **PIN** | A key derived from the PIN | On the device |
| **Biometrics** (desktop, Windows and Linux code) | Usually no extra key: the desktop app's native module holds the user key in protected memory (DPAPI on Windows, `memfd_secret` on Linux) or in the OS secret store, and releases it after an operating system check (Windows Hello, polkit). One Windows Hello path instead derives a key from a signature and encrypts the user key with it. | Protected memory on the device, or the operating system's secret store |
| **Trusted device** | The device's own RSA public key. A device key that never leaves the device wraps the matching private key. | Server, in the `Device` row, locked |
| **Log in with device** | The new device's temporary public key. An already logged-in device does the wrapping after you approve. | Server, in an `AuthRequest` row, briefly |
| **Passkey** | An RSA public key made for that passkey. A key derived from the passkey's PRF output (a secret the passkey hands only to this site) wraps the matching private key. | Server, with the passkey record, locked |
| **Key Connector** | A master key that the company's own Key Connector server holds and hands to the app after single sign-on | Bitwarden server, in `User.Key`. Only the wrapping key is on the company's server. |
| **Account recovery** | The organization's public key, so an admin can reset the password | Server (`OrganizationUser.ResetPasswordKey`) |
| **Emergency access** | The trusted contact's public key | Server (`EmergencyAccess.KeyEncrypted`) |

All rows are FACT at the level of "which key wraps it". The code behind each lives in the SDK under [`key_management/`](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-core/src/key_management) and nearby crates. Not read: the macOS and mobile biometrics code and the Key Connector server.

<!-- chapter: Which code does the encrypting -->

**The answer first:** Rust does. TypeScript calls it.

- **TypeScript's `EncryptService` is a thin layer over the SDK (FACT):** each encrypt, decrypt, wrap and unwrap method passes its arguments to `PureCrypto`, a set of plain functions exported from the WebAssembly build. See [`encrypt.service.implementation.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/legacy-crypto/src/services/encrypt.service.implementation.ts).
- **Saving and reading items goes through the SDK's vault client (FACT):** TypeScript calls `sdk.vault().ciphers()` and gets back decrypted views. See [`cipher-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/services/cipher-sdk.service.ts).
- **New encryption code must go in the SDK (FACT):** Bitwarden's crypto guide says so ([`crypto-guide.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/cryptography/crypto-guide.md)), and the folder the old TypeScript code lives in is named `legacy-crypto`.
- **The SDK keeps unlocked keys in a key store (FACT):** a key store is a table of named slots, such as `User` and `Organization(id)`. Most code asks the store to "decrypt this with the key in slot User" and does not touch the key bytes. A few calls, named `dangerous_...` so they stand out in review, still read them.
- **The user key also exists on the TypeScript side (FACT):** as `USER_KEY` in memory-only state, cleared on lock. The long-lived SDK client is started with `clientManagedState`, which means it reads its key from that state.
- **So two copies of the user key are in memory while unlocked (INFERENCE):** one in the JavaScript heap and one inside WebAssembly memory.

For the key store, `PureCrypto` and how WebAssembly is loaded, see part 3, [the Rust SDK](3-0-sdk-map.md). For where TypeScript still does work of its own, see part 2, [the TypeScript clients](2-0-clients-map.md).

<!-- chapter: Six things often said wrong -->

**The answer first:** most short descriptions of Bitwarden's encryption are close and slightly off. These are the six most likely to mislead a new reader of the code.

| Often said | What the code does |
|---|---|
| "The vault is encrypted with your master password." | The vault is encrypted with random keys. The master password only unwraps the user key. |
| "The server stores your password hash." | It stores a hash of a value the client made from the master key, with the password as salt. The password itself is never sent. |
| "Zero knowledge means the server knows nothing." | It knows your email, the shape of your vault and more. See the table above. |
| "Bitwarden uses AES-256-CBC." | True for V1 accounts, and still used inside V2 accounts for cipher keys, attachments and organization items. V2 user keys are XAES-256-GCM, and the blob format seals fields with AES-256-GCM. |
| "The default KDF is PBKDF2 at 600,000." | True in the TypeScript defaults and on the server. The SDK's path for new password registrations picks Argon2id outside FIPS mode. |
| "The encryption is done in TypeScript." | TypeScript orchestrates. The work runs in Rust compiled to WebAssembly. |

<!-- chapter: Sources and limits -->

## Where the docs and the code disagree

- **What wraps the user key:** the authentication deep dive in contributing-docs says `Key` is encrypted with the master password. The code wraps it with the stretched master key ([`master_key.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-crypto/src/keys/master_key.rs)).
- **The default KDF for a new account:** the TypeScript registration form builds a PBKDF2 config, and the server's `User` entity defaults to PBKDF2. The SDK's registration call uses Argon2id and does not take the TypeScript value. The shared registration service the web app uses (`DefaultRegistrationFinishService`) sends the SDK a request with the password and salt and no KDF, so outside FIPS mode a new web registration gets Argon2id (FACT).
- **Argon2 minimum memory:** 15 MiB on the server, 16 MiB in the SDK and clients.

## Not checked

- Which of the V2 pieces are in a released build, and what the live feature flag values are.
- The exact algorithm inside the `Bitwarden.Server.Sdk.PasswordHashing` package (its code is not in the `server` repo, not read).
- The macOS and mobile biometrics code and the Key Connector server.
- Whether every server write path to `User.Key` and `User.MasterPassword` applies the data-protection layer.
- How an item is re-wrapped when it moves from a personal vault to an organization.
- Server-side handling and retention of event logs.

## Commits read

| Repo | Commit | Dated |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

Next: [1.3, one action traced end to end](1-3-one-action-end-to-end.md), which shows the same keys in motion during login, sync and unlock.
