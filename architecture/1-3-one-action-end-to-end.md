---
title: "One action, end to end: log in, sync, unlock, edit, and the other device updates"
objective: Follow one ordinary session through every repo. See which process runs each step, which request leaves the device, what the server does with it, and how a second device finds out. The aim is a map you can hold in your head before reading any one repo in depth.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

This is page 1.3 of the set. It traces five things a person does in one sitting, in order, across the TypeScript clients, the Rust SDK and the C# server. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **Log in is two requests to one service (FACT):** the browser extension's popup asks the server's Identity service how to turn the password into a key, then sends a hash made from that key. Identity answers with an access token and the account's user key in locked form.
- **Unlock never talks to the server (FACT):** the Rust SDK rebuilds the key from the password and opens the locked user key that is already on the device. The unlock itself sends no request, though the client usually starts a sync right after it.
- **Sync is one large GET (FACT):** `GET /sync` returns the whole vault, still locked, in one response. The client stores it locked and decrypts items only when a screen asks for them.
- **A save is done by the SDK, not by TypeScript (FACT):** TypeScript hands the edited item to the SDK. The SDK encrypts it, sends `PUT /ciphers/{id}` itself, and writes the result into the client's stored state.
- **The other device is told that something changed, not what (FACT):** the server pushes a small message with the item's id and a date. The other device then fetches that one item with its own request.
- **In the extension, these steps are split over two processes (FACT):** the popup does login, unlock and save. The background service worker does sync, holds the push connection, and decrypts the vault list for the popup.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

**Six words used on this page:**

| Word | Meaning |
|---|---|
| **cipher** | Bitwarden's name, in code, for one vault item: a login, card, note and so on. |
| **popup** | The small page that opens when you click the extension's icon. It is an Angular app, and it stops existing when it closes. |
| **background** | The extension's service worker: a script with no window that the browser starts and stops as needed. It outlives the popup. |
| **SDK** | The Rust library from the `sdk-internal` repo, compiled to WebAssembly (WASM) and loaded inside each TypeScript app. Page [3.0](3-0-sdk-map.md) covers it. |
| **access token** | A signed string the server issues at login. The client sends it with every later request to prove who it is. By default it lasts one hour and is renewed with a refresh token. |
| **revision date** | A timestamp. Every item has one, and every account has one that moves whenever anything in the account changes. Clients compare these to decide whether they are out of date. |

The figure is a map of the places involved. Device A is a browser extension on Chrome. Device B is the desktop app on another computer, logged in to the same account. Step through it to watch the session move.

```stepper figure=figures/1-3-places.svg title="One session, nine steps, three places"
counter: where | The code running is in
counter: learns | The server learns
code: e-login clients libs/auth/src/common/login-strategies/password-login.strategy.ts | logIn builds the hash and the token request
code: identity server src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs | the checks a login passes, in order
code: popup-sdk clients libs/unlock/src/default-unlock.service.ts | unlockWithMasterPassword hands the password to the SDK
code: e-sync clients libs/common/src/platform/sync/default-sync.service.ts | fullSync
code: api server src/Api/Vault/Controllers/SyncController.cs | GET /sync
code: e-msg clients apps/browser/src/vault/services/foreground-cipher.service.ts | the popup asks the background for the list
code: e-put sdk-internal crates/bitwarden-vault/src/cipher/cipher_client/edit.rs | the SDK encrypts and sends the PUT
code: e-queue server src/Core/Vault/Services/Implementations/CipherSyncPushService.cs | who is told about a changed item
code: notifications server src/Notifications/HubHelpers.cs | sends ReceiveMessage to connected clients
code: e-push clients libs/common/src/platform/server-notifications/internal/default-server-notifications.service.ts | what each message type does
code: e-fetch clients libs/common/src/platform/sync/core-sync.service.ts | syncUpsertCipher fetches the one item

# Log in: the popup proves the password to Identity
parts: popup e-login identity
key: The popup sends a hash made from the master key, never the password, and Identity answers with an access token and the locked user key.
set: where=popup, learns=who you are and from which device
changed: The device now holds an access token, a refresh token and the user key in locked form.

Two requests go to Identity. The first asks which key derivation settings this account uses. The second sends the hash. The chapter "Act 1: log in" has the detail.

# Unlock: the SDK opens the user key, with no request at all
parts: popup-sdk e-store-pop storage
key: The SDK in the popup rebuilds the master key from the password and opens the locked user key, and the user key is then kept in session storage.
set: where=popup (Rust SDK), learns=nothing
changed: The user key is readable on this device.
changed: Both the popup and the background can read it, because session storage is shared.

Login ends with this same step. Every later unlock repeats it without login.

# The popup asks the background to sync
parts: e-msg background e-sync api e-adb db
key: Sync runs in the background, which sends one GET /sync and receives the entire vault, with every secret field still locked.
set: where=background, learns=that you synced
changed: The server has read every row you can access and sent them as stored.

The popup only sends a message and waits. The background makes the request.

# The vault lands in storage, still locked
parts: background e-store-bg storage
key: The background writes the encrypted items to chrome.storage.local as they arrived, and decrypts nothing yet.
set: where=background, learns=nothing
changed: A full copy of the vault is on this device, locked.

This is why the extension can show the vault without a network connection after an unlock.

# The list on screen comes from the background
parts: bg-sdk e-msg popup
key: The background's SDK decrypts the list of items, and the popup asks for that list over a message instead of decrypting the vault again.
set: where=background (Rust SDK), learns=nothing
changed: Item names are readable in the background's memory and on the popup's screen.

When you open one item, the popup decrypts it with its own SDK. At this commit the view screen gets it through `getAllDecryptedForIdsIncludingRestricted`, which decrypts the stored items in the popup and picks that one out.

# Edit and save: the popup's SDK sends the change
parts: popup popup-sdk e-put api e-adb db
key: The SDK in the popup encrypts the edited item and sends PUT /ciphers/{id} itself, and the server replaces the row and moves the account's revision date.
set: where=popup (Rust SDK), learns=which item changed and when
changed: The item's row holds new locked values and a new revision date.
changed: The SDK has written the new locked item into chrome.storage.local.

TypeScript chose the route and built the request. Rust did the encrypting and the HTTP call.

# The server puts a small message on a queue
parts: api e-queue notifications
key: Api queues a message that carries the item's id and revision date and no item data, and the Notifications service picks it up.
set: where=server (Api then Notifications), learns=nothing new
changed: One message is waiting for every connected device of this account.

Api starts the push before it replies to the popup, but in release builds does not wait for it. A slow or failed push cannot hold up or fail the save.

# Device B hears it over a connection it keeps open
parts: notifications e-push renderer
key: The desktop app keeps a WebSocket open to Notifications, and the message arrives on it.
set: where=desktop renderer, learns=nothing new
changed: Device B knows that one item is newer on the server than its own copy.

Device A receives the same message and ignores it, because the message names Device A as its origin.

# Device B fetches the item and redraws
parts: renderer e-fetch api e-adb db e-store-b disk b-sdk
key: Device B fetches that one item, stores it locked, and its own SDK decrypts it for the list.
set: where=desktop renderer, learns=that Device B fetched the item
changed: Both devices hold the same locked item.
changed: The desktop list shows the new value.

This works even while Device B is locked. It stores the locked item and decrypts it after the next unlock.
```

**Two things the figure leaves out:**

- **Identity also reads the database (FACT):** it loads the user row to check the hash. The figure shows only Api's line to the database, to stay readable.
- **The background also holds a push connection (FACT):** Device A listens for changes in the same way Device B does. It is left out because this story has Device A as the sender.

<!-- chapter: Act 1: log in -->

**The answer first:** the popup makes two requests to Identity. `POST /accounts/prelogin/password` returns the key derivation settings for the email. `POST /connect/token` sends a hash and returns the tokens plus everything the device needs to unlock later. Login then unlocks the vault and starts the first sync.

```diagram title="Log in with a master password, from the browser extension"
sequenceDiagram
  participant P as popup (TypeScript)
  participant W as popup (Rust SDK)
  participant I as Identity
  participant D as database
  P->>I: POST /accounts/prelogin/password (email)
  I-->>P: KDF type and settings
  P->>W: derive the master key
  W-->>P: master key
  Note over P: hash the master key once more, with the password as salt
  P->>I: POST /connect/token (email, hash, device id)
  I->>D: load the user row, compare the hash
  I-->>P: access token, refresh token, locked user key
  P->>W: unlock with the password
  Note over P: then ask the background to sync
```

**What happens on the device:**

- **The login code is a "strategy" class (FACT):** there is one class per way of logging in (password, single sign-on, passkey, approval from another device, API key). The password one is `PasswordLoginStrategy` in [`password-login.strategy.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/auth/src/common/login-strategies/password-login.strategy.ts).
- **The key derivation settings come from the server (FACT):** `DefaultPasswordPreloginService` in [`default-password-prelogin.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/auth/password-prelogin/default-password-prelogin.service.ts) fetches them. A key derivation function (KDF) is a deliberately slow calculation that turns a password into a key. Page [1.2](1-2-life-of-one-secret.md) explains the two KDFs.
- **The hash is made in two parts (FACT):** the slow KDF runs in Rust, through the SDK. The final single round of hashing runs in TypeScript, using the browser's own crypto API.
- **The token request is a form post (FACT):** it carries the email, the hash, and three device fields: type, name and identifier. The identifier is a random id the app made on first run and kept. `postIdentityToken` in [`api.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/services/api.service.ts) sends it.
- **Login ends by unlocking and syncing (FACT):** the strategy saves the tokens and the unlock data, calls the unlock service with the password you just typed, and `DefaultLoginSuccessHandlerService` then starts a full sync.

**What Identity does with the token request:**

Identity is its own web service. It is built on Duende IdentityServer, a .NET library that implements the OAuth token endpoints. Bitwarden adds its own checks, which run in order and stop at the first failure. The table shows the usual order (FACT, [`BaseRequestValidator.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs)).

| Order | Check | What a failure looks like |
|---|---|---|
| 1 | The hash matches the stored one | "Username or password is incorrect", after a deliberate 2 second delay |
| 2 | The client version is new enough for this account | Login refused |
| 3 | Single sign-on is not required by the user's organization | The client is told to use single sign-on |
| 4 | Two-step login, if the account has it | The client is told which second steps are allowed, and retries with a code |
| 5 | The device is known, or new-device checks pass | An emailed code is required, and the client retries with it |

Two more checks follow the table: one refuses very old accounts that have no user key on apps other than the web vault, and one marks a "log in with device" approval as used. A login that uses a two-step recovery code runs check 4 before check 3.


- **The server compares a hash of the hash (FACT):** the client's hash is hashed again on the server before it is stored or compared. The hasher sits in ASP.NET Identity's password hasher slot, but it is Bitwarden's own `UserPasswordHasher`, from a Key Management package. `CheckPasswordAsync` is called from [`ResourceOwnerPasswordValidator.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/RequestValidators/ResourceOwnerPasswordValidator.cs).
- **An unknown email gets a believable answer (FACT):** prelogin returns made-up but stable KDF settings for an email with no account, so the endpoint cannot be used to test which emails are registered. See [`AccountsController.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/Controllers/AccountsController.cs).
- **The access token is a signed JWT that lasts one hour by default (FACT):** Api checks its signature using Identity's public keys. Api does not call Identity on each request.
- **The refresh token is reused, not replaced (FACT):** the same refresh token keeps working, with a default sliding expiry of 30 days for browser, desktop and CLI, 7 days for web and 60 days for mobile. Server settings can change these lifetimes.

**What comes back in the token response (FACT):**

| Field | What it is for |
|---|---|
| `access_token`, `refresh_token` | Proving who you are on later requests |
| `UserDecryptionOptions` | How this account can unlock. For a master password account it includes the locked user key, the KDF settings and the salt. |
| `AccountKeys` | The account's locked private key and public keys, used for sharing with organizations |
| `Kdf`, `KdfIterations`, `Key`, `PrivateKey` | Older copies of the same data, kept for older clients |
| `MasterPasswordPolicy`, `ForcePasswordReset` | Rules from the user's organization |

```callout tone=tip title="Two things worth knowing before you read this code"
**The SDK already has a complete password login, and nothing in the clients repo calls it (FACT).** `LoginClient::login_via_password` exists in Rust and is exported to WASM and to the mobile bindings. In the TypeScript apps, the strategy above is still the one that runs. A feature flag, `pm-27060-password-prelogin-from-sdk`, moves only the prelogin request to the SDK, and its default in the client is off.

**The slow KDF runs twice on a password login (FACT).** Once to make the hash for the server, and once more inside the SDK when it unlocks. That this doubles the wait is an INFERENCE.
```

<!-- chapter: Act 2: sync -->

**The answer first:** a full sync is `GET /sync` on the Api service. It returns the profile, folders, collections, policies, sends and every cipher the user can reach, in one JSON response. The client replaces its stored copy with it. Nothing is decrypted during a sync.

```diagram title="A full sync in the browser extension"
sequenceDiagram
  participant P as popup
  participant B as background
  participant A as Api
  participant S as chrome.storage
  P->>B: message "doFullSync"
  B->>A: GET /accounts/revision-date
  A-->>B: a timestamp
  Note over B: stop here if nothing is newer, unless the sync was forced
  B->>A: GET /sync
  A-->>B: the whole vault, locked
  B->>S: write keys, profile, folders, ciphers
  B-->>P: done
```

**How the client decides whether to sync:**

- **A cheap check comes first (FACT):** `GET /accounts/revision-date` returns one timestamp, the account's revision date. If it is not newer than the last sync, the client stops. A forced sync, such as the one after login, skips this check.
- **The server moves that timestamp for you (FACT):** the stored procedures that change an item, such as `CipherDetails_Update`, also update the account revision date of each user who can see the item.

**What the server does for `GET /sync`:**

- **One controller loads everything (FACT):** `SyncController.Get` in [`SyncController.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Vault/Controllers/SyncController.cs) reads the user, their organizations, folders, ciphers, sends, policies and collections, and builds one response.
- **Items are filtered for the calling app (FACT):** item types that an old client version cannot show are left out of its response.
- **Nothing is decrypted, because nothing can be (FACT):** the server sends the stored strings. Page [1.2](1-2-life-of-one-secret.md) shows what is readable to it.

**What the client does with the response (FACT, [`default-sync.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/sync/default-sync.service.ts)):**

1. **Keys first.** The response's key material goes to the SDK (`crypto_sync_handler().on_sync`), so that the SDK and TypeScript agree on the account's keys.
2. **Then the data.** Profile, folders, collections, ciphers, sends, settings and policies are each written to their own piece of stored state.
3. **Then a message.** A `syncCompleted` message tells open screens to refresh.

**Where the stored copy lives:**

| App | Encrypted vault is kept | Effect |
|---|---|---|
| Browser extension | `chrome.storage.local`, on disk | Opens offline after an unlock |
| Desktop | A file on disk, written by the main process | Opens offline after an unlock |
| CLI | A file on disk | Opens offline after an unlock |
| Web vault | Memory only | Every page load syncs again |

**When a sync runs (FACT):**

- **After login**, forced.
- **After unlock**, only if the revision date check says so. The web vault always syncs here, because it kept nothing.
- **On a timer.** The extension's background checks every 5 minutes and the desktop's main process asks every 5 minutes, but both act only if the last sync is more than 6 hours old.
- **When the push connection connects or reconnects**, as a catch-up for anything missed.
- **When a push message asks for it.** Act 5 covers this.

```callout tone=info title="Decryption is lazy"
Sync stores locked items. The readable list is produced later, when a screen subscribes to it: the cipher service combines the stored items with the keys and asks the SDK to decrypt. In the extension that work happens in the background, and the popup asks the background for the result (FACT, [`foreground-cipher.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/vault/services/foreground-cipher.service.ts)). Page [2.7](2-7-where-a-screen-gets-its-data.md) follows this in depth.
```

<!-- chapter: Act 3: lock and unlock -->

**The answer first:** "locked" means the device still has its tokens and its locked vault, but has thrown away the user key and everything decrypted with it. Unlocking rebuilds the user key on the device. For a master password, PIN or biometrics, no request is sent.

```diagram title="The three states of an account on a device"
stateDiagram-v2
  direction LR
  [*] --> LoggedOut
  LoggedOut --> Unlocked: log in
  Unlocked --> Locked: lock, or the vault timeout
  Locked --> Unlocked: unlock (no request)
  Locked --> LoggedOut: log out
  Unlocked --> LoggedOut: log out
```

| State | Tokens on the device | Locked vault on the device | User key |
|---|---|---|---|
| **Logged out** | No | No | No |
| **Locked** | Yes | Yes | No |
| **Unlocked** | Yes | Yes | Yes, in memory |

**What lock does (FACT, [`lock.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/unlock/src/lock.service.ts)):**

- **It wipes decrypted data first:** the readable folders and the cache of readable items.
- **Then it fires a "lock" event on stored state.** Every piece of state declared with `clearOn: ["lock"]` is cleared, and the user key is one of them. Once the user key is gone, the rest of the app reads the account as locked.
- **It may restart the process.** Once no account is left unlocked, the app reloads itself so that nothing else readable is left in memory. In the extension this restarts the whole extension. The reload is skipped while a PIN that is kept only in memory is set, because a reload would lose that PIN.
- **The SDK lock call is empty in these apps.** `lockUser` first calls `sdkService.lock`, and its comment says this clears the user key. In the extension, desktop and web, `DefaultSdkService.lock` has an empty body at this commit, and the state event does the clearing.

**What unlock does (FACT, [`default-unlock.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/unlock/src/default-unlock.service.ts)):**

1. **TypeScript collects the inputs:** the password you typed, and the unlock data saved at login (the locked user key, the KDF settings, the salt).
2. **The SDK does the work.** `initialize_user_crypto` in Rust runs the KDF, opens the locked user key, and keeps it in the SDK's own key store.
3. **The SDK hands the user key back to TypeScript's stored state.** A small bridge class, `JsWasmStateBridge` in [`state-bridge.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/key-management/state-bridge.ts), is called from Rust to do this.
4. **Other code reacts to the key appearing.** The long-lived SDK client for this user rebuilds itself from that state, and the popup tells the background that the unlock finished.

**Why both halves of the extension see the unlock (FACT):** on Chrome, small in-memory state such as the user key is kept in `chrome.storage.session`. The browser keeps that area in memory, clears it when the browser closes, and shows it to both the popup and the background.

**The other ways to unlock (FACT):**

| Method | Where the user key comes from | Request to the Bitwarden server |
|---|---|---|
| Master password | Rebuilt from the password and the locked copy on the device | None |
| PIN | A copy of the user key locked by the PIN, kept on the device | None |
| Biometrics | A copy held by the operating system's secure storage, released after the fingerprint or face check | None |
| Key Connector | Fetched from a separate service that the customer hosts | None to Bitwarden. One to the customer's service. |

```callout tone=warning title="Where the docs and the code differ"
The contributing docs' authentication deep dive says the password strategy uses the master key already in state to decrypt and store the user key. At this commit the strategy holds the master key only in its login cache, to make the hash. To open the user key it saves the unlock data and passes the password to the unlock service, and the SDK derives the master key again (FACT, both read).
```

<!-- chapter: Act 4: edit and save -->

**The answer first:** the form gives the edited item to the cipher service, which gives it to the SDK. The SDK encrypts it, sends `PUT /ciphers/{id}`, merges the server's reply into the client's stored state and returns the readable item. The server checks permission and freshness, replaces the row, and queues a push.

```diagram title="Saving a changed password from the popup"
sequenceDiagram
  participant F as cipher form (TypeScript)
  participant W as popup (Rust SDK)
  participant A as Api
  participant D as database
  participant S as chrome.storage
  F->>W: ciphers().edit(request)
  Note over W: read the stored item, add the old password to history, encrypt
  W->>A: PUT /ciphers/{id}
  A->>D: check access, replace the row, move the revision dates
  A-->>W: the saved item, locked
  W->>S: write the locked item
  W-->>F: the readable item
  Note over A: the push was started before the reply, and is not awaited
```

**On the device, in order (FACT):**

1. **The form calls one service.** `DefaultCipherFormService.saveCipher` in [`default-cipher-form.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/vault/src/cipher-form/services/default-cipher-form.service.ts) picks create, update or share.
2. **The cipher service picks a route.** `updateWithServer` in [`cipher.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/services/cipher.service.ts) checks whether the user may edit the whole item or only their own folder and favourite setting. A comment above the class says new cipher operations must go through the SDK.
3. **TypeScript crosses into Rust.** `DefaultCipherSdkService` in [`cipher-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/services/cipher-sdk.service.ts) calls `sdk.vault().ciphers().edit(request)`.
4. **Rust does the rest.** [`edit.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-vault/src/cipher/cipher_client/edit.rs) reads the stored original, moves the old password into the item's history, encrypts, sends the request, and stores the reply.

**How Rust writes into TypeScript's state (FACT):** the SDK does not own a database in these apps. TypeScript registers a small object, a `RepositoryRecord`, that the SDK calls to read and write items. That object is backed by the same stored state the rest of the app reads. See [`client-managed-state.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/sdk/client-managed-state.ts). Page [3.0](3-0-sdk-map.md) explains this pattern.

**On the server, in order (FACT, [`CiphersController.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Vault/Controllers/CiphersController.cs) and [`CipherService.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherService.cs)):**

| Step | What the server checks or does |
|---|---|
| 1 | Reads the user id from the access token |
| 2 | Loads the item as this user sees it. If the user cannot see it, the answer is "not found". |
| 3 | Checks the request says it was encrypted for this user |
| 4 | Checks the user may edit the item |
| 5 | Checks the client's copy was fresh. The client sends the revision date it last saw. If the stored one differs by more than a second, the save is refused with "out of date". |
| 6 | Replaces the row and sets a new revision date |
| 7 | Moves the account revision date of every user who can see the item |
| 8 | For organization items, records an event for the audit log |
| 9 | Starts a push message without waiting for it (in release builds), then replies |

- **Steps 6 and 7 are one stored procedure (FACT):** `CipherDetails_Update` in [`CipherDetails_Update.sql`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Sql/dbo/Vault/Stored%20Procedures/Cipher/CipherDetails_Update.sql). On Bitwarden's cloud the database is SQL Server, and the SQL Server data layer calls stored procedures, as it does here. That the cloud uses SQL Server is an INFERENCE from how the code is wired.
- **The server never looks inside (FACT):** it cannot check that the new password is a good one, or even that the fields decrypt. It checks shape, ownership and freshness.

```callout tone=warning title="Where the docs and the code differ"
The contributing docs' API standards describe a rule for APIs that detect stale writes: a `version` field and a 409 reply. Cipher edits use the older pattern described above: a revision date with one second of slack and a 400 reply (FACT, both read).
```

<!-- chapter: Act 5: the other device updates -->

**The answer first:** after the save, Api puts a message on a queue. The Notifications service reads the queue and sends the message to every open connection of that user. Each client compares the date in the message with its own copy and, if it is behind, fetches that one item. A client that was offline catches up with a sync when it reconnects.

```diagram title="From the save on Device A to the redraw on Device B"
sequenceDiagram
  participant A as Api
  participant Q as queue
  participant N as Notifications
  participant B as Device B (desktop renderer)
  A->>Q: item id, user id, revision date, sender's device id
  N->>Q: read waiting messages
  N->>B: ReceiveMessage over the open WebSocket
  Note over B: is my copy older than this date?
  B->>A: GET /ciphers/{id}/details
  A-->>B: the item, locked
  Note over B: store it, then the list redraws
```

**On the server (FACT):**

- **Vault code decides who is told.** `CipherSyncPushService` in [`CipherSyncPushService.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherSyncPushService.cs) targets the owner for a personal item, and the organization or its members for a shared one.
- **The message holds ids and a date.** The payload is the item id, user id, organization id, collection ids and revision date. No item data is in it.
- **Push is sent through "engines", and every engine gets every push.** On the cloud there are two. One writes to a queue that the Notifications service reads, for clients connected over SignalR. The other sends to Azure Notification Hubs, which reaches phones and Web Push clients such as the Chrome extension (FACT, [`MultiServicePushNotificationService.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Push/Engines/MultiServicePushNotificationService.cs)).
- **Api does not wait for the push.** In release builds the engines are started and not awaited, so a failed push cannot fail the save.
- **Notifications is a separate web service.** It reads the queue in a loop and calls `ReceiveMessage` on each matching connection (FACT, [`AzureQueueHostedService.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Notifications/AzureQueueHostedService.cs) and [`HubHelpers.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Notifications/HubHelpers.cs)). The connection technology is SignalR, Microsoft's library for keeping a WebSocket open between a server and its clients.

**On the receiving client (FACT, [`default-server-notifications.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/server-notifications/internal/default-server-notifications.service.ts)):**

- **The connection is open for every logged-in account, locked or not.** A locked device still receives the message and still stores the newer locked item.
- **Only the active account acts on item changes.** An app can hold several accounts. Messages for the ones not on screen are dropped, except login approvals and automatic member confirmations. The catch-up sync on reconnect is also for the active account only.
- **The sender ignores its own echo.** The message carries the device identifier of the client that caused it. A client that sees its own identifier drops the message.
- **The message type decides the action.** A changed item leads to a fetch of that item, and a changed folder or Send to a fetch of that one. Other types lead to a full sync, a logout, or a prompt to approve a login, among others.
- **The fetch is done by TypeScript, not the SDK.** `syncUpsertCipher` in [`core-sync.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/sync/core-sync.service.ts) calls `GET /ciphers/{id}/details` and writes the result to stored state.

**Which process holds the connection (FACT):**

| App | Holder | Transport |
|---|---|---|
| Browser extension | The background. The popup never listens. | Web Push on Chrome when the server offers it. Otherwise SignalR. |
| Desktop | The renderer, not the main process | SignalR |
| Web vault | The page | SignalR |
| Mobile | The operating system | The phone's own push service, through Azure Notification Hubs |

**When messages are missed (FACT unless marked):**

- **There is no replay.** Messages sent while a client was disconnected are not delivered later (INFERENCE: no replay code was found).
- **Reconnecting triggers a catch-up.** Each successful connection runs the cheap revision date check, and a full sync if the account moved.
- **The desktop app disconnects on purpose after 10 minutes idle,** and reconnects when you return.
- **A lost connection is retried after a random wait of 2 to 5 minutes.**

```callout tone=info title="Self-hosted servers do this differently"
A self-hosted server has no cloud queue. Api posts each message straight to the Notifications service over HTTP. Pushes to phones can be relayed through Bitwarden's cloud, when the installation is configured for the relay. Page [4.3](4-3-push-and-notifications.md) covers push in depth.
```

<!-- chapter: The same session in the other apps -->

**The answer first:** the same shared TypeScript services and the same SDK run in every app. What changes is how many processes the app has, and which one runs each step.

| Step | Browser extension | Desktop | Web vault | CLI |
|---|---|---|---|---|
| Log in | popup | renderer | the page | the one Node process |
| Unlock | popup (for biometrics, the background fetches the key from the desktop app) | renderer | the page | the one Node process. Each command reopens a stored copy of the user key with the session key in `BW_SESSION`. |
| Sync | background | renderer | the page | the one Node process, on command |
| Decrypt the list | background | renderer | the page | the one Node process |
| Save an item | popup | renderer | the page | the one Node process |
| Hold the push connection | background | renderer | the page | none |
| Read and write disk | both, through `chrome.storage` | main process, asked over Electron IPC | nothing on disk | the one Node process |

- **Desktop's main process is thin for this session (FACT):** it owns the files on disk, the windows and the operating system integrations. The vault logic runs in the renderer. The main process has an SDK client too, but one that cannot act as a user.
- **Every process loads its own copy of the SDK (FACT):** the popup and the background each have one, as do the desktop's main process and renderer. They do not share memory. They agree because they read the same stored state.
- **The mobile apps are separate code (FACT):** iOS is written in Swift and Android in Kotlin. They use the same Rust SDK through generated bindings and talk to the same server. Page [1.6](1-6-mobile-apps.md) covers them.

**Who talks to whom is its own topic.** Page [2.6](2-6-how-processes-talk.md) covers the messaging between these processes, and page [2.7](2-7-where-a-screen-gets-its-data.md) covers where each screen's data comes from.

<!-- chapter: Eight things that surprise people -->

**The answer first:** each of these is true in the code today and is easy to assume the other way.

| Easy to assume | What the code does (FACT) |
|---|---|
| The popup syncs | The popup sends a message. The background syncs. |
| The popup decrypts the vault list | The background decrypts it. The popup asks for the result. This changed in November 2026. |
| TypeScript sends the save request | The SDK sends it, and also writes the stored state. |
| Unlocking checks the password with the server | No request is sent. A wrong password simply fails to open the user key. |
| The push message carries the new item | It carries an id and a date. The device fetches the item itself. |
| A locked device stops listening | It keeps its connection and stores updates in locked form. |
| The server rejects a stale save with 409 | It replies 400, and only if the client sent the date it last saw. |
| Api sends the push after the save is done | Api starts the push before replying and, in release builds, does not wait for it. |

<!-- chapter: Sources and limits -->

**The answer first:** every step above was read in code at the commits below. The server calls were read from the C# controllers, not observed on the wire. Nothing was run.

**Where the contributing docs and the code differ (FACT, both read):**

- **Login state:** the authentication deep dive describes the password strategy opening the user key with a master key kept in state. The code saves unlock data and the SDK derives the master key again from the password.
- **Prelogin:** the same deep dive does not mention the prelogin request.
- **Web Push:** the push deep dive says clients other than mobile use SignalR. The code also uses Web Push in the Chrome extension when the server offers it. An architecture decision record describes that intent.
- **Stale writes:** the docs prescribe a `version` field and 409 for APIs that detect stale writes. Cipher edits use a revision date and 400.
- **Class names in the push deep dive:** it names `AzureQueuePushNotificationService`. The code has `AzureQueuePushEngine` and `MultiServicePushNotificationService`.

**Not checked:**

- **Other login methods:** single sign-on, passkey login, login approved from another device, and API key login were not traced.
- **Token refresh:** the refresh request and its error handling were not read in detail.
- **Server flag values:** which feature flags are on in Bitwarden's cloud cannot be seen from the code. Defaults in the client are given where a flag matters.
- **The database on PostgreSQL, MySQL or SQLite:** only the SQL Server path (stored procedures) was read. Self-hosted servers can use the others through a second data layer.
- **Firefox and Safari:** the extension steps were read for Chrome (Manifest V3). The default Firefox and Safari builds use Manifest V2, where in-memory state lives in the background page. The build scripts also have Manifest V3 variants for both.
- **An open item on Device B:** the list redraws. Whether an item that is already open in a detail view refreshes was not confirmed (INFERENCE: it does not).

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

**Next:** [1.4 Teams, and who owns what](1-4-teams-and-ownership.md).
