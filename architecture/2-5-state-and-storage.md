---
title: State and storage
objective: How the clients name, read, write, share and wipe every value they keep, and which real store each value lands in on each client.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.5. [Back to the map of the clients](2-0-clients-map.md).

"State" here means every value a client keeps between two moments: the encrypted vault, settings, tokens, the unlocked user key. One small framework, owned in `CODEOWNERS` by `@bitwarden/team-platform-dev`, handles all of it.

- **Two constants name every value.** A `StateDefinition` is a named group with a location, `"disk"` or `"memory"`. A `KeyDefinition` or `UserKeyDefinition` is one value in that group. Together they become one flat string key.
- **The store behind "disk" and "memory" differs per client.** A plain `"disk"` definition lands in `chrome.storage.local` in the extension, a JSON file on desktop and CLI, and `sessionStorage` on web.
- **Reads are streams.** Each value is exposed as `state$`, an rxjs stream that gives the stored value and then gives it again whenever the store reports a change to that key.
- **Writes go through `update()`.** It reads the current value from the store, applies a function, and saves. The new value reaches subscribers through the store's change report, not directly.
- **The store is how contexts stay in step, where they do.** In the browser extension, popup and background see each other's writes because the browser reports every change to every context. On desktop the report goes one way only: main sees the renderer's disk writes, the renderer does not see main's. Two web tabs get no report at all.
- **Lock and logout wipe by list.** Each per-user value declares whether it is cleared on lock, on logout, both or neither. The framework records which values were written and removes them when the event comes. The lock service also clears a few decrypted caches by hand.
- **The SDK keeps no lasting store of its own in these clients.** When Rust code needs the vault or the user key, it calls back into this same framework.

```figure src=figures/2-5-key.svg title="From two constants to one key to four different stores"
The example is the encrypted vault items. The definition says "disk" with an exception for web, so the web vault alone keeps it only in memory.
```

<!-- chapter: Two constants name every value -->

**The group.** All groups are declared in one file, [`state-definitions.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/state/src/core/state-definitions.ts): 117 of them, grouped by owning team. Three real ones:

```code lang=ts file=libs/state/src/core/state-definitions.ts
export const CIPHERS_DISK = new StateDefinition("ciphers", "disk", { web: "memory" });
// ...
export const FOLDER_MEMORY = new StateDefinition("decryptedFolders", "memory", {
  browser: "memory-large-object",
});
// ...
export const CRYPTO_MEMORY = new StateDefinition("crypto", "memory");
```

- **The first argument is the group's name** and ends up in the storage key.
- **The second is the default location.** Only `"disk"` and `"memory"` exist.
- **The third is the per-client exception.** Only web and the browser extension can have one. The slots for desktop and CLI are commented out in the type.

**The value.** A value is declared next to the feature that owns it. Two real ones:

```code lang=ts file=libs/common/src/vault/services/key-state/ciphers.state.ts
export const ENCRYPTED_CIPHERS = UserKeyDefinition.record<CipherData>(CIPHERS_DISK, "ciphers", {
  deserializer: (obj: Jsonify<CipherData>) => CipherData.fromJSON(obj),
  clearOn: ["logout"],
});
```

```code lang=ts file=libs/common/src/key-management/state-definitions.ts
export const USER_KEY = new UserKeyDefinition<UserKey>(CRYPTO_MEMORY, "userKey", {
  deserializer: (obj) => SymmetricCryptoKey.fromJSON(obj) as UserKey,
  clearOn: ["logout", "lock"],
  // Prevents the state from caching and rxjs observable becoming hot observable.
  cleanupDelayMs: 0,
});
```

- **`UserKeyDefinition` is per user; `KeyDefinition` is global.** About 153 per-user and 80 global definitions exist outside the framework (counted with a text search, so approximate).
- **`deserializer` turns stored JSON back into a class.** Stores hold plain JSON.
- **`clearOn` is required for per-user values.** It lists `"lock"`, `"logout"`, both, or nothing.
- **`cleanupDelayMs` is how long the last value stays cached after the last subscriber leaves.** The default is one second. Zero means no cache at all, which is what the user key asks for.

**The key.** The two names become one string:

| Kind | Format | Example |
|---|---|---|
| Per user | `user_<userId>_<group>_<value>` | `user_<userId>_ciphers_ciphers` |
| Global | `global_<group>_<value>` | `global_account_accounts` |

Every store is a flat map from such strings to JSON. There is no per-user object.

**Getting a state object.** Code asks `StateProvider` for one: `getGlobal(def)`, `getUser(userId, def)` or `getActive(def)`. Within one JavaScript context, callers asking for the same per-user or global key get the same object. Its stream is shared unless the definition sets `cleanupDelayMs: 0`.

```callout tone=warning title="Active-user state is deprecated"
`getActive` follows whichever account is active. The framework's README marks `ActiveUserStateProvider.get` and its helper `getActive` as deprecated, and says `ActiveUserState` "has race condition problems. Do not add usages". 28 `getActive` call sites remain outside the framework and its test fakes.
```

<!-- chapter: Reading and writing -->

The stepper follows one write in the browser extension, because that is where the store does the most work. On web and the CLI, steps 4 to 6 happen only in the context that wrote. Desktop is in between; the table in the next chapter says how.

```stepper figure=figures/2-5-update.svg title="One update: written in the popup, seen in the background"
code: pstate libs/state-internal/src/state-base.ts | state$ and update()
code: store apps/browser/src/platform/services/abstractions/abstract-chrome-storage-api.service.ts | wraps chrome.storage and its onChanged
code: bstate libs/state-internal/src/default-single-user-state.ts

# A service calls update()
parts: svc e-call pstate
key: The service passes a function from the old value to the new one. It does not pass the new value itself.

Example: adding one folder to the stored folders means passing a function that returns the old record plus the new entry.

# The state object reads the current value from the store
parts: pstate e-rw store
key: `update()` reads from the store itself, not from the stream's cached value, so it starts from what is really there.

If an earlier `update()` on the same object is still running, this one waits for it first.

# It applies the function and saves
parts: pstate e-rw store
key: The function runs, the result is saved under the storage key, and `update()` returns the new value to the caller.
changed: The store holds the new value. No subscriber has been told yet.

An option named `shouldUpdate` can cancel the write after the read.

# The browser reports the change to every context
parts: store e-ev-p e-ev-b pstate bstate
key: `chrome.storage` fires `onChanged` in the popup and in the background. The wrapper turns it into "this key was saved" or "this key was removed".

The browser's event includes the new value, but the wrapper passes on only the key, so each side reads the value again in the next step.

# Each state object reads the new value
parts: pstate e-rw store e-get-b bstate
key: The state object for that key, in each context, reads the value from the store again and runs the deserializer.

# state$ emits on both sides
parts: pstate e-emit-p psub bstate e-emit-b bsub
key: Subscribers in the popup and in the background receive the new value.
changed: Both contexts agree, without either having sent the other a message.
```

The engine is one class, `StateBase`. Its write path is short enough to read whole:

```code lang=ts file=libs/state-internal/src/state-base.ts hl=5,11,15,16
  private async internalUpdate<TCombine>(
    configureState: (state: T | null, dependency: TCombine) => T | null,
    options: StateUpdateOptions<T, TCombine>,
  ): Promise<T | null> {
    const currentState = await this.getStateForUpdate();
    const combinedDependencies =
      options.combineLatestWith != null
        ? await firstValueFrom(options.combineLatestWith.pipe(timeout(options.msTimeout)))
        : null;

    if (!options.shouldUpdate(currentState, combinedDependencies)) {
      return currentState;
    }

    const newState = configureState(currentState, combinedDependencies);
    await this.doStorageSave(newState, currentState);
    return newState;
  }
```

- **Line 5 reads the store.** Lines 15 and 16 compute and save.
- **Line 11 is the escape hatch.** `shouldUpdate` lets the caller skip the write when nothing would change.
- **`combineLatestWith` brings in one more stream's latest value** for the function to use, with a one-second timeout by default.

**Three traps.** The README states the second and third outright; the first is inferred from the code.

- **`update()` is not a transaction across contexts.** The wait-for-the-previous-update rule is per object, so a popup and a background that both read, change and save the same key can overwrite each other. INFERENCE from the queue being a private field of the object.
- **`state$` may stay silent after a write that changes nothing.** The browser does not fire `onChanged` when the saved value equals the old one. The README says using a `StateProvider` as an event stream is discouraged.
- **Reading your own write needs a wait.** The new value arrives through the store's report, so `state$` can still show the old value right after `update()` returns. Code that cannot accept this waits for the stream to show the value, with a one-second limit (example: the key-management bridge to the SDK).

<!-- chapter: Which store, by client -->

Each JavaScript context has one `StorageServiceProvider` that turns a location into a real store.

| Client and context | `"disk"` | `"memory"` |
|---|---|---|
| Extension, Chrome-family (MV3), background and popup | `chrome.storage.local` | `chrome.storage.session`, which the browser keeps in its own memory |
| Extension, Firefox and Safari (default MV2 builds), background | `chrome.storage.local` | A JavaScript object in the background page |
| Extension, Firefox and Safari (default MV2 builds), popup | `chrome.storage.local` | No store of its own: a port to the background's object |
| Desktop, main process | `data.json`, through an in-memory copy in main that is written to the file within 200 milliseconds to 5 seconds | Main's own JavaScript object |
| Desktop, renderer | `data.json`, by asking main over Electron IPC | The renderer's own JavaScript object |
| Web vault | `sessionStorage` | A JavaScript object |
| CLI | `data.json`, behind a lock file | A JavaScript object that lives as long as the process: one command, or a `bw serve` session |

The per-client exceptions add four more locations:

| Exception | Client | What it is | Used by |
|---|---|---|---|
| `"disk-local"` | Web | `localStorage` | 36 groups: things that should outlive the tab |
| `"memory"` on a disk group | Web | Memory instead of `sessionStorage` | 5 groups: encrypted items, folders, collections and Sends, and the sync record |
| `"memory-large-object"` | Extension | On MV3: held in the background's memory and also saved encrypted to `chrome.storage.local`, under a key that lives only in `chrome.storage.session`. The popup reaches it through a port. | 8 groups: decrypted vault data and popup view state that may be too big for `chrome.storage.session` |
| `"disk-backup-local-storage"` | Extension | Saved to `chrome.storage.local` and also to the page-style `localStorage`, read back from the second if the first is empty | 1 group: device trust |

- **"Memory" in a Chrome-family extension is not the service worker's memory.** It is `chrome.storage.session`, held by the browser. That is why the unlocked user key survives the service worker being stopped ([page 2.2](2-2-browser-extension.md)).
- **Desktop has two separate memories.** The unlocked user key is in the renderer's ([page 2.3](2-3-desktop.md)).

**How a write in one context reaches another.**

| Client | Does the other context see the write live? | How |
|---|---|---|
| Extension | Yes | `chrome.storage` `onChanged` fires in every context. For the port-backed memory stores, the background tells every connected port. |
| Desktop, renderer and main | One way | A disk write from the renderer is carried out by main's own storage service, so main's `state$` sees it live. A disk write made in main is not reported to the renderer, which sees it on its next fresh read. Memory values are never shared between the two. |
| Web, two tabs | No | No code listens for the browser's `storage` event. INFERENCE from the absence. |
| CLI, two processes | No | The lock file keeps writes from colliding. Nothing notifies. |

<!-- chapter: Lock and logout -->

The framework does not keep a hand-written list of what to wipe. It builds the list as values are written.

1. **On every save of a per-user value**, the state object hands its definition to a registrar. For each event in `clearOn`, the registrar adds an entry (group, value name, resolved location) to a global list on disk, unless it is already there. The code calls these entries tickets.
2. **On lock or logout**, `StateEventRunnerService.handleEvent(event, userId)` reads the list for that event, rebuilds each storage key for that user, and removes the ones that hold a value.

- **Lock is triggered in one shared place**, the lock service in `libs/unlock`. **Logout is triggered once per client**: the extension background, the desktop renderer, the web app and the CLI each call it.
- **Global values are never wiped this way.** `KeyDefinition` has no `clearOn`.
- **`clearOn: []` means the framework never wipes the value.** Settings use it so that they survive logout. The login tokens use it because the token service clears them itself.
- **Some decrypted data is also cleared by hand.** On lock the lock service locks the SDK client, calls the folder service's `clearDecryptedFolderState` and the cipher service's `clearCache` (which also makes the cipher service's cached view streams emit null), removes the stored auto-unlock user key, runs the list, and then, unless the caller suppressed it, asks for the process reload described on pages 2.2 and 2.3.

<!-- chapter: What is kept where -->

| Data | While locked | Location |
|---|---|---|
| Encrypted vault items | Present | Disk. Memory on web. Removed on logout. |
| The user key | Absent | Memory. Removed on lock and logout. With the timeout set to "never" it is also saved to secure storage, and the CLI always saves it there. |
| Decrypted folders | Absent | Memory (`memory-large-object` in the extension). Removed on lock and logout. |
| Access and refresh tokens | Present | Chosen at run time, see below |
| The list of accounts | Present | Disk, global |
| The server address | Present | Disk, both globally and per user. The per-user copy is removed on logout. |
| Server config and feature flags | Present | Disk (`localStorage` on web) |

**Secure storage** is a third kind of store, outside the state framework, for a few secrets. It is not observable, so it can never back a `state$`.

| Client | What "secure storage" really is |
|---|---|
| Desktop | The OS credential store, through the Rust module, by asking main over Electron IPC |
| Extension | The same `chrome.storage.local` as disk. A code comment says so. |
| Web | Plain memory in production builds |
| CLI | `data.json`, with each value encrypted by the `BW_SESSION` key ([page 2.4](2-4-web-and-cli.md)) |

**Where the login tokens go** is decided by `TokenService` at run time:

- **Memory**, if the account's timeout action is "log out" and the timeout is not "never".
- **Secure storage**, otherwise, on a client that has real secure storage. Only desktop says it does, and not in portable Windows builds or when the `ACCESS_TOKEN_LOCATION=DISK` environment variable is set. The refresh token goes into the OS credential store. The access token is too long for that on Windows, so it is encrypted and saved to disk and only its key goes into the credential store. If the credential store fails, both fall back to disk.
- **Disk**, otherwise. A comment in the code calls this "stored on disk unencrypted as platform does not support secure storage". On web, "disk" is `sessionStorage`.

- **The "never lock" key in the extension is on disk.** With the timeout set to "never", the user key is saved to secure storage so the vault can unlock on start. In the extension that is `chrome.storage.local`. On desktop it is the OS credential store. The CLI saves it on every unlock, encrypted with `BW_SESSION`. FACT for the wiring; that this matters is a judgement.

<!-- chapter: Migrations -->

When the shape or name of something on disk changes, old installs must be carried forward. This is done by numbered migration classes that run once at start-up.

- **One number tracks the stored format.** It is kept under the raw key `stateVersion`. The current version is 88; the oldest that can still be upgraded is 3.
- **Each migration moves one version to the next.** The chain is type-checked so that each step's starting version equals the previous step's end.
- **One context runs them; the others wait.** The extension's background, desktop's main process, the web app and the CLI run migrations. The extension popup and the desktop renderer poll `stateVersion` until it reaches the current number, giving up after roughly 8 seconds in total.
- **Web runs the chain twice**, once for `sessionStorage` and once for `localStorage`.

The newest one, whole:

```code lang=ts file=libs/state/src/state-migrations/migrations/88-rename-key-connector-conversion-sso-identifier.ts
export class RenameKeyConnectorConversionSsoIdentifier extends Migrator<87, 88> {
  async migrate(helper: MigrationHelper): Promise<void> {
    await Promise.all(
      (await helper.getAccounts()).map(async ({ userId }) => {
        const conversion = await helper.getFromUser<ExpectedConversion>(
          userId,
          NEW_SSO_USER_KEY_CONNECTOR_CONVERSION,
        );
        if (conversion == null || !("organizationId" in conversion)) {
          return;
        }

        const { organizationId, ...rest } = conversion;
        await helper.setToUser(userId, NEW_SSO_USER_KEY_CONNECTOR_CONVERSION, {
          ...rest,
          organizationSsoIdentifier: organizationId,
        });
      }),
    );
  }

  async rollback(helper: MigrationHelper): Promise<void> {
    throw IRREVERSIBLE;
  }
}
```

- **A migration does not import the definitions from the feature code.** It carries its own copy of the names (a `KeyDefinitionLike`, as in the one above), so later renames in feature code cannot change what an old migration does.
- **When one is needed.** The README says that renaming a disk group without a migration "will lose data", and that memory names can change freely. INFERENCE: the same holds for renaming a value or changing the JSON shape of anything on disk.
- **A second, unrelated migration system exists.** `EncryptedMigrator` runs per user after unlock, because it needs the user key. It upgrades cryptography, not storage layout.

<!-- chapter: The SDK and state -->

The Rust SDK needs stored data to do its work, and in these clients it keeps nothing lasting of its own. It asks TypeScript. [Chapter 9](2-9-sdk-from-typescript.md) has the full picture; the storage side is two hooks.

- **Repositories.** For each user, TypeScript hands the SDK five objects with `get`, `list`, `set` and `remove` methods (and bulk variants): vault items, organisations, policies, Sends, and one key-management value. Each is a thin wrapper over the same `UserKeyDefinition` the TypeScript code uses, so the data stays under the same storage keys.
- **The key-management bridge.** A second object gives the SDK get, set and clear for the user key and its neighbours (key-derivation settings, PIN data, and so on), again backed by the same state.

Two slots in the repository list are passed as `null` today: folders and one organisation key value. For those, and for any other type TypeScript has not registered, the SDK falls back to an in-memory store of its own that is gone when the client is.

<!-- chapter: Where is what -->

On GitHub: [`state/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/state/).

```filetree
. libs/state/ -- the public side: what feature code imports
.   README.md -- the real documentation, 679 lines
.   src/core/state-definitions.ts -- every group, in one file
.   src/core/key-definition.ts -- global values and their options
.   src/core/user-key-definition.ts -- per-user values, clearOn, the key format
.   src/core/state.provider.ts -- getGlobal, getUser, getActive
.   src/state-migrations/migrate.ts -- the version numbers and the chain
.   src/state-migrations/migrations/ -- one file per migration
. libs/state-internal/ -- the implementations
.   src/state-base.ts -- state$ and update()
.   src/default-single-user-state.ts -- registers the wipe entry after each save
.   src/default-state-event-registrar.service.ts -- builds the lock and logout lists
.   src/default-state-event-runner.service.ts -- wipes on lock and logout
. libs/storage-core/ -- what a store is
.   src/storage.service.ts -- get, save, remove, and the change stream
.   src/client-locations.ts -- the per-client exceptions
.   src/storage-service.provider.ts -- location to store, base version
. libs/state-test-utils/ -- fakes for tests
. apps/browser/src/platform/
.   storage/browser-storage-service.provider.ts -- the extension's two extra locations
.   services/abstractions/abstract-chrome-storage-api.service.ts -- chrome.storage and onChanged
.   services/local-backed-session-storage.service.ts -- memory-large-object on MV3
.   storage/foreground-memory-storage.service.ts -- the popup's port to the background's memory
. apps/desktop/src/platform/
.   main/electron-storage.service.ts -- data.json, and the handler the renderer calls
.   services/electron-renderer-storage.service.ts -- the renderer's side
.   main/desktop-credential-storage-listener.ts -- the OS credential store for the renderer
. apps/web/src/app/platform/web-storage-service.provider.ts -- web's disk-local
. apps/cli/src/platform/services/lowdb-storage.service.ts -- the CLI's data.json
. libs/common/src/
.   auth/services/token.service.ts -- choosing memory, disk or secure storage at run time
.   platform/services/sdk/client-managed-state.ts -- the SDK's repositories over state
.   key-management/state-bridge.ts -- the SDK's key-management bridge over state
```

All of `libs/state`, `libs/state-internal`, `libs/storage-core` and their test helpers belong to `@bitwarden/team-platform-dev` in `CODEOWNERS`.

<!-- chapter: Docs versus code -->

- **The contributing docs no longer have a state page.** The state deep dive was removed from contributing-docs in [pull request #642](https://github.com/bitwarden/contributing-docs/pull/642). At this commit the framework's own documentation is the README of `libs/state`.
- **Two other docs pages still describe the old `StateService`.** The clients overview says state is "primarily implemented" in `StateService`, and the services vision page describes it too. In the code at this commit, state lives in the state framework and `StateService` is the small class described in the next point.
- **ADR 0004 describes an earlier plan.** [It decided](https://contributing.bitwarden.com/architecture/adr/refactor-state-service) to slim the old `StateService` into a generic container. The code went further and replaced it. What is left of `StateService` is a six-method class for the auto-unlock key and two legacy items.
- **The README says `ActiveUserState` is "either currently in the process of or already completed the removal of its `update` method".** The interface still declares it.
- **The README's link to the migrations folder points to `libs/common/src/state-migrations/migrations`.** That folder does not exist at this commit; the migrations are in `libs/state/src/state-migrations/migrations`.
- **The README describes derived state as a feature.** The type exists, but no feature code defines one (text search).

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, contributing-docs `07fbe909cc`, both dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was run.** Whether two contexts really overwrite each other in practice was not tested.
- **Whether desktop's main process clears its own memory store on lock.** Only the renderer-side and shared callers were found.
- **How the extension warns users that secure storage is plain storage**, which a code comment promises.
- **The mobile apps.** The SDK can keep its own database on other platforms; only these clients were read.
- **Counts of definitions** come from text searches and may miss unusual formatting.
