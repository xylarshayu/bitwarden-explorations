---
title: Where a screen gets its data
objective: When a vault list or an item appears on screen, which process decrypted it and where did the bytes come from? This page answers that for the browser extension, the desktop app, the web vault and the CLI.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.7. [Back to the map of the clients](2-0-clients-map.md).

The question: does a screen get its data from its own process, or does it ask a central process for it?

- **On desktop, web and CLI, a screen gets its data from its own process.** On desktop "its own process" means the renderer (the window). The main process stores the file on disk and runs native features. It never runs vault logic and never receives the list views. It does receive plaintext for some native features, listed below.
- **The browser popup is the one mixed case.** The popup is a complete client: it loads its own copy of the SDK and can unlock, decrypt an item, save an edit and call the server by itself. But the vault **list** comes from the background, already decrypted, in answer to one message.
- **No process owns the main stored data in the extension.** The popup and the background both read and write `chrome.storage.local` and `chrome.storage.session` directly. Only large values held in memory, such as the draft of an item being edited, are kept by the background (with an encrypted backup in `chrome.storage.local`) and served to the popup over a port. What the background owns is the long-running work: sync, server push, the lock timer, and filling pages.
- **None of this uses SDK IPC.** The list request is a plain `chrome.runtime.sendMessage`. SDK IPC carries no vault items. It does carry the user key: when the extension unlocks with biometrics through the desktop app, and in the shared unlock events the background's shared unlock peer sends after an unlock ([page 2.6](2-6-how-processes-talk.md)).

A few names used below. An **item** is one vault entry; the code calls it a cipher. A **list view** (`CipherListView`) is the cut-down form of an item that a list and its search need: name, subtitle, username, web addresses, the secret that generates one-time codes, notes, custom field names with the values of text fields, and attachment file names, but not the password. The **user key** is the key that decrypts a user's items. The **SDK** is Bitwarden's Rust code, compiled to WebAssembly (WASM) and loaded by each context separately.

```stepper figure=figures/2-7-popup-list.svg title="The extension popup: one list, one item, one save (Chrome, Manifest V3)"
code: screen apps/browser/src/vault/popup/services/vault-popup-items.service.ts | the list pipeline: filter, search, suggestions
code: fcs apps/browser/src/vault/services/foreground-cipher.service.ts | overrides one stream
code: e-ask apps/browser/src/background/runtime.background.ts | case GET_CIPHER_LIST_VIEWS
code: bg libs/common/src/vault/services/cipher.service.ts | cipherListViewsIncludingRestricted$
code: announcer apps/browser/src/vault/background/list-views-announcer.service.ts
code: item apps/browser/src/vault/popup/components/vault/view/view.component.ts | the item view
code: p-sdk libs/common/src/platform/services/sdk/default-sdk.service.ts | builds a client per user from state
code: e-put libs/common/src/vault/services/cipher-sdk.service.ts | create, edit and delete through the SDK
code: local apps/browser/src/platform/services/browser-local-storage.service.ts
code: session apps/browser/src/platform/services/browser-memory-storage.service.ts

# Before the popup opens, the background already has the list
parts: bg e-bg-storage local session
key: While the vault is unlocked and the background is running, it keeps the decrypted list views in memory, whether or not a popup is open.

The background reads the encrypted items from `chrome.storage.local` and the user key from `chrome.storage.session`, and has its SDK decrypt them 250 at a time into list views. A small service (`ListViewsAnnouncerService`) subscribes to that stream while an account is active, so the decrypt runs without waiting for a popup, and the stream keeps its last result for later readers. Under Manifest V3 the background is a service worker and the browser can stop it. When it starts again its memory is empty, so it decrypts the list again and then announces it.

# The popup opens as a complete client
parts: screen fcs item p-sdk
key: The popup is a second Angular app with its own services and its own copy of the SDK, built from nothing each time it opens.
changed: Two WASM instances now exist: one in the background, one in the popup.

Loading the SDK is the first thing the popup's start-up code waits for. The popup also builds its own key service, state services and cipher service. A few of its services are stand-ins that forward to the background; their class names start with `Foreground`.

# The list screen asks its cipher service, which asks the background
parts: screen e-screen fcs e-ask bg
key: The popup does not decrypt the list. Its cipher service replaces that one stream with a message to the background.

`ForegroundCipherService` extends the normal `CipherService` and overrides one stream, `cipherListViewsIncludingRestricted$`. The override sends `getCipherListViews` with `chrome.runtime.sendMessage` and waits for the reply.

# The background replies with decrypted list views
parts: bg e-reply fcs screen
key: Decrypted data crosses between the two contexts here: names, usernames, web addresses, one-time-code secrets, notes, custom field names, text field values and attachment file names. Login passwords and the values of hidden fields do not.
changed: The popup holds a copy of the list views for as long as it stays open.

The background first checks that the sender is one of the extension's own pages, and answers anyone else with an empty list. The notes, fields and file names are in the list view because the SDK's WebAssembly build includes them for search. The popup then filters, searches and sorts the list locally.

# Opening one item decrypts in the popup
parts: item e-popup-storage local session e-decrypt p-sdk
key: Item views, edits and copies are decrypted by the popup's own SDK, from storage the popup reads directly. The list and the fill are decrypted in the background.

The item view asks for full items, which the list views do not contain. The popup reads the encrypted items and the user key from browser storage itself and decrypts them in its own WASM instance.

# Saving an edit goes from the popup straight to the server
parts: p-sdk e-put server e-popup-storage local
key: The popup's SDK encrypts the item, sends the HTTPS request itself, and writes the encrypted result to storage. The background is not asked.
changed: `chrome.storage.local` holds the new encrypted item.

# The background notices the storage change and announces it
parts: local e-bg-storage bg e-notify announcer e-announce fcs
key: Shared storage is how the two contexts stay in step: a write by one is an event for the other.
changed: The background decrypts the list again.
changed: The popup receives `cipherListViewsChanged` and asks for the list again.

The browser raises a change event in every context when `chrome.storage.local` changes. The background's list stream reacts to it. The popup's list does not read storage, so the announcement is the only thing that refreshes it.

# Changes from other devices arrive in the background
parts: server e-sync bg e-bg-storage local
key: Sync and server push run only in the background. The popup's versions of those services forward to it or do nothing.

When another device edits an item, the server pushes a notice to the background, which fetches the item and writes it to `chrome.storage.local`. From there the previous step repeats.
```

<!-- chapter: The four clients side by side -->

| | Browser extension (Chrome, Manifest V3) | Desktop | Web vault | CLI |
|---|---|---|---|---|
| **The screen runs in** | Popup, sidebar or popped-out window, alive only while open | Renderer | The tab | The terminal process |
| **Items are decrypted in** | The background for the list. The popup for an item view, an edit, a copy. | Renderer | The tab | The process |
| **Copies of the SDK** | Two while a popup is open | Two (renderer and main), but only the renderer's touches the vault | One | One |
| **Stored data lives in** | `chrome.storage.local`, used directly by both contexts | A JSON file owned by main. The renderer asks main for each read and write. | `sessionStorage` and `localStorage`. Encrypted items are kept in memory only. | A JSON file |
| **The user key lives in** | `chrome.storage.session`, readable by both contexts | The renderer's memory | The tab's memory | Process memory, restored from the file with the `BW_SESSION` key |
| **Calls to the server come from** | Both: the popup saves and deletes, the background syncs | Renderer | The tab | The process |
| **Server push arrives in** | Background only | Renderer | The tab | Nowhere found |

On Firefox and Safari the extension is built as Manifest V2 by default. That build does not use `chrome.storage.session`: the background keeps that state in its own memory and the popup reads it over a port. The rest of the picture is the same. [Chapter 2](2-2-browser-extension.md) covers the two build types and [page 2.5](2-5-state-and-storage.md) covers the storage areas.

<!-- chapter: The popup in detail -->

**The override is small.** This is most of the popup's cipher service:

```code lang=ts file=apps/browser/src/vault/services/foreground-cipher.service.ts hl=12,16
/**
 * The popup's cipher service. Takes the list views from the background, which already
 * decrypted them, instead of decrypting the whole vault again on every popup open.
 */
export class ForegroundCipherService extends CipherService {
  private readonly clearListViews$ = new Subject<UserId | null>();

  // (constructor omitted)

  // Fetches when opened and whenever the background announces new list views, so the popup
  // never asks before the background caught up with a change.
  override cipherListViewsIncludingRestricted$ = perUserCache$(
    (userId: UserId) =>
      this.messageListener.allMessages$.pipe(
        filter((message) => message.command === CIPHER_LIST_VIEWS_CHANGED),
        startWith(null),
        switchMap(() =>
          BrowserApi.sendMessageWithResponse<{ result: CipherListView[] }>(GET_CIPHER_LIST_VIEWS, {
            userId,
          }),
        ),
```

- **Line 12 replaces one stream.** The class also overrides `clearCache`, so the popup's copy of the list is dropped on lock. Every other method is inherited from `CipherService` and runs in the popup.
- **Line 16 makes the first request without waiting.** `startWith(null)` makes one request when the screen subscribes. After that, each `cipherListViewsChanged` message makes a new request.

**The background's answer** is eleven lines in [`runtime.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/runtime.background.ts#L185-L195). The listener wraps the return value as `{ result: ... }` before it goes back to the popup:

```code lang=ts file=apps/browser/src/background/runtime.background.ts hl=3
case GET_CIPHER_LIST_VIEWS: {
  // The list views are decrypted vault data, so only extension pages get them.
  if (!BrowserApi.senderIsInternal(sender, this.logService)) {
    return [];
  }
  return await firstValueFrom(
    this.main.cipherService
      .cipherListViewsIncludingRestricted$(msg.userId)
      .pipe(filter((views) => views != null)),
  );
}
```

**Why it was built this way.** This design is recent: PR [#24277](https://github.com/bitwarden/clients/pull/24277), merged on 11 Nov 2026 (UTC). Before it, the extension kept a cache of the whole decrypted vault in session storage. The PR description reports, for a vault of 12,000 items: opening the popup went from 642 ms to 579 ms, unlocking with the master password from 1,254 ms to 791 ms, and the decrypted cache in session storage from 12.5 MB to nothing. Those numbers come from the PR description, not measured for this page.

**What the popup asks the background for.** All of these go over `chrome.runtime.sendMessage` unless the row says otherwise.

| The popup wants | Message | What the background does |
|---|---|---|
| The vault list | `getCipherListViews` | Returns the decrypted list views it already holds |
| A full sync | `doFullSync` | Runs the sync, then answers `fullSyncFinished` |
| To lock | `lockUser`, `lockAll` | Locks, then answers that it finished. The lock timer itself runs only in the background. |
| To fill the page in the current tab | `fillCipherForPopup` with the item's id | Decrypts that item again by id and fills. The item itself is not sent. |
| The fields on the current page | `collectPageDetailsForPopup` | Asks the content script in the tab |
| To tell the background it unlocked | `foregroundUnlockCompleted` with the user key | Runs its own on-unlock steps and builds its SDK client from the key in shared state |
| Large values held in memory | A port named `session` | Serves reads and writes (drafts of an item being edited, items that failed to decrypt) |

```callout tone=warning title="Two things cross that are easy to miss"
**The user key crosses on every popup unlock.** When the user types the master password or PIN into the popup, the popup unlocks itself and then sends the user key, as base64 text, to the background in a runtime message (`CrossContextUnlockService`). **One-time-code secrets and notes cross with every list.** A list view for a login includes the decrypted secret that generates its one-time codes, and every list view includes the item's decrypted notes, custom field names, text field values and attachment file names. A comment in the fill handler says decrypted vault data never crosses the message channel; that comment is about the fill message, which sends only the item's id. The list reply does carry decrypted data. All FACT. Both stay inside the extension, because `chrome.runtime.sendMessage` from an extension page reaches only the extension's own contexts. The list handler also checks that the sender is an extension page. The handler for the unlock announcement does not check the sender.
```

```callout tone=info title="A likely cost that was not measured"
Opening one item in the popup calls `getAllDecryptedForIdsIncludingRestricted`, which reads a stream that decrypts **every** item into its full form, one SDK call per item, inside the popup. FACT for the call path. INFERENCE: on a large vault this is slow and keeps the whole decrypted vault in the popup's memory until it closes. A comment next to the loop calls it a "temporary serial decrypt" and points to ticket PM-46138.
```

<!-- chapter: Desktop, web and CLI -->

```figure src=figures/2-7-desktop-split.svg title="Desktop: the renderer holds the vault, main holds the disk"
In the desktop app the renderer runs every vault service and keeps the user key and decrypted items in its own memory. The main process answers storage reads and writes with encrypted values, and receives plaintext only for native features.
```

- **The desktop renderer is the whole client.** Its cipher service is `DesktopCipherService`. The vault list, sync, server push and the calls to the Bitwarden server API run in the renderer. The only outgoing network calls found in main's own TypeScript are the auto-updater's; main's SDK client is created without a token, and a comment says it makes no authenticated requests.
- **Desktop main owns the file, not the data model.** When a renderer service reads or writes disk state, the call goes to main over the Electron channel `storageService`. What crosses is the stored value, and for items that value is encrypted.
- **Desktop main does see plaintext for native features.** Text for the clipboard, every SSH key item for the SSH agent, a username and password for autotype, and the user key for biometric unlock all pass from the renderer to main, because main is where the native code runs. When OS autofill is turned on (macOS and Windows), the renderer also sends main the id, first web address and username of every eligible login, plus passkey details, each time the vault changes, so the OS can offer them. Main never receives the list views.
- **Desktop decrypts full items once and reuses them for the list.** The class comment in [`desktop-cipher.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/vault/services/desktop-cipher.service.ts) gives the reason: desktop always needs full items after unlock (for autofill, the SSH agent and autotype), so a second list-only decrypt would be wasted work.
- **The web vault is one tab and one context.** Its wiring registers no worker: web push is set to `UnsupportedWebPushConnectionService`, next to a comment that a worker could add it later. Encrypted items are held in memory only, so every page load fetches them from the server again.
- **The CLI is one process per command.** `bw list items` builds the services, decrypts, prints and exits. `bw serve` keeps the same process alive behind a local HTTP server (a port, or a socket).

**Which process is "main" for the earlier hub-and-spoke picture?** For messages, the background and desktop main are hubs ([page 2.6](2-6-how-processes-talk.md)). For data they are not: no client has a process that hands vault data to its screens, except the extension background for the one list, and the desktop renderer feeding main the logins for OS autofill.

<!-- chapter: Where is what -->

On GitHub: [`vault/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/vault/), [`services/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/vault/services/).

```filetree
. apps/browser/src/
.   vault/services/foreground-cipher.service.ts -- the popup's CipherService: the one override that fetches the list from the background
.   vault/background/list-views-announcer.service.ts -- tells open popups that the list changed
.   background/runtime.background.ts -- answers the popup's requests: list, page details, fill, biometrics
.   background/main.background.ts -- builds every background service by hand; starts sync, push and timers
.   popup/services/services.module.ts -- the popup's wiring; shows which services are Foreground stand-ins
.   popup/services/init.service.ts -- popup start-up order: SDK first
.   vault/popup/services/vault-popup-items.service.ts -- the list pipeline: filter, search, suggestions for the current tab
.   vault/popup/components/vault/view/view.component.ts -- the item view
.   platform/sync/foreground-sync.service.ts -- the popup's sync: a message to the background
. libs/common/src/vault/services/
.   cipher.service.ts -- every item stream, and the decrypt and save paths
.   default-cipher-encryption.service.ts -- the calls into the SDK, and the batch size of 250
.   cipher-sdk.service.ts -- create, edit and delete with the server, through the SDK
.   key-state/ciphers.state.ts -- where encrypted items are declared as state
. libs/unlock/src/cross-context-unlock.service.ts -- unlock in one context, announce the user key to the other
. apps/desktop/src/
.   vault/services/desktop-cipher.service.ts -- list views reuse the full decrypt
.   platform/preload.ts -- the storage bridge from renderer to main
.   platform/main/electron-storage.service.ts -- main's side of that bridge
. apps/web/src/app/core/core.module.ts -- the web vault's storage wiring
. apps/cli/src/service-container/service-container.ts -- the CLI's services, all built in one class
```

<!-- chapter: Docs versus code -->

- **No document in contributing-docs at the pinned commit describes the popup taking its list from the background.** The change landed a month before the pinned clients commit.
- **The dependency injection page is right about the split.** [Dependency injection](https://contributing.bitwarden.com/architecture/clients/dependency-injection) says the popup is wired in `services.module.ts`, the background is built by hand in `main.background.ts`, and many services are registered in both. It also mentions `*-service.factory.ts` files for Manifest V3; none exist any more.
- **ADR 0007 names classes that are gone.** [ADR 0007, "Manifest V3 sync Observables"](https://contributing.bitwarden.com/architecture/adr/manifest-v3-browser-memory-caching) (2022) describes a `LocalBackedMemoryStorageService` and a decorator. The code has `LocalBackedSessionStorageService`, state providers and ports instead.
- **The clients overview still points at `StateService`.** Vault data goes through `StateProvider` and key definitions now ([page 2.5](2-5-state-and-storage.md)).

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at those commits) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **How the SDK makes HTTP calls when compiled to WASM.** The page says the popup's SDK sends the request itself; that the request leaves through the page's `fetch` is INFERENCE from the HTTP library the SDK uses.
- **The size and transfer time of the list reply on a large vault.** The PR reports end-to-end times only.
- **The sidebar and popped-out windows.** They are assumed to use the same wiring as the popup.
- **Safari.** Its storage and SDK loading were not read.
- **The web addresses of the two contributing-docs pages linked above.** They are worked out from the file names in the docs repository, not opened on the live site.
- **Whether desktop main keeps the autofill login list after passing it to the OS.** Only the renderer's sending side was read closely.
- **Whether `bw serve` ever receives server push.** No such service was found in the CLI's wiring; the search was not exhaustive.
