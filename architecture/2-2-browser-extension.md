---
title: The browser extension
objective: The separate JavaScript worlds that make up the extension, what each one owns, what happens when the browser stops the background, and how one autofill travels between them.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.2. [Back to the map of the clients](2-0-clients-map.md).

The extension is not one program. It is several JavaScript worlds that share no memory and talk only through browser APIs. The code calls each one a **context**.

- **The background is the long-lived context.** On Chrome, Edge and Opera it is a service worker that the browser stops when idle and restarts on the next event. On the Firefox and Safari builds that ship, it is a page that stays loaded. It owns sync, server push, the lock timer and autofill.
- **The popup is a second, complete app.** It is an Angular app that exists only while it is open. It builds its own copy of almost every service, and loads its own copy of the SDK.
- **Content scripts are the extension's hands inside web pages.** They read form fields and fill them. They hold no vault data of their own. The background decides what to fill and with which item; the content script only checks that the page has not changed and asks the user to confirm on risky pages.
- **Shared browser storage keeps the contexts in step.** The background and the popup read and write the same storage areas, and each is told when the other writes. One exception: on the MV2 builds (Firefox and Safari), memory state lives only in the background page and the popup reaches it over a port.
- **Nothing keeps the service worker alive.** When it restarts, the whole background is built again from storage. The user stays unlocked because, on these MV3 builds, the user key is in `chrome.storage.session`, which the browser keeps in memory.

```figure src=figures/2-2-contexts.svg title="The contexts of the extension"
Each box is a separate JavaScript world with its own memory. Not drawn: the offscreen document, a hidden page that the Chromium builds open briefly so the service worker can use the clipboard and the page `localStorage`.
```

<!-- chapter: Two kinds of build -->

Browser extensions follow a format called the manifest. Version 3 (MV3) replaces the always-loaded background page of version 2 (MV2) with a service worker. The same source builds both.

| Browser | Build that ships | Background | Memory state lives in |
|---|---|---|---|
| Chrome, Edge, Opera | MV3 | Service worker, stopped when idle | `chrome.storage.session` |
| Firefox | MV2 | Background page, always loaded | The background page's own memory |
| Safari | MV2, wrapped in a native app extension | Background page | The background page's own memory |

- **The choice is made at build time.** The npm scripts `build:chrome`, `build:edge` and `build:opera` set `MANIFEST_VERSION=3`. `build:firefox` and `build:safari` do not, which means MV2.
- **A Firefox MV3 build exists but is not shipped.** The browser build workflow names its output `DO-NOT-USE-FOR-PROD-dist-firefox-MV3`.
- **Code asks at run time which one it is.** `BrowserApi.isManifestVersion(3)` appears wherever the two differ: storage wiring, SDK loading, script injection.
- **The MV3 background must not contain Angular.** It is compiled separately, and the build fails if the output mentions `@angular`.

<!-- chapter: The background -->

**It is one class, built by hand.** [`main.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/main.background.ts) is 2,480 lines. Its constructor calls `new` about 190 times, almost all to create services, in dependency order. The entry file [`background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/platform/background.ts) creates it and calls `bootstrap()`. On MV3 that entry code runs every time the service worker starts.

**What `bootstrap()` does, in order** (shortened):

1. Loads the SDK's WebAssembly.
2. Runs state migrations. A comment says: "Only the "true" background should run migrations". The popup waits for them.
3. Starts SDK IPC and the shared-unlock listener ([page 2.6](2-6-how-processes-talk.md)).
4. Unlocks any account set to never lock.
5. Starts the lock timer, the message router, autofill, context menus and the rest.
6. Half a second later: starts a sync if the last one is old, and connects to server push.

**When the browser stops the service worker**, everything in its memory is gone. What it rebuilds from:

| Survives a worker restart | Where it is kept | Example |
|---|---|---|
| Disk state | `chrome.storage.local` | Encrypted items, settings |
| Memory state | `chrome.storage.session`: held in memory by the browser, cleared when the browser closes | The user key, so the user stays unlocked |
| Large memory state | Encrypted and written to `chrome.storage.local`; its key sits in `chrome.storage.session` | Drafts of an item being edited in the popup |
| Timers | `chrome.alarms`, which wake the worker; the scheduler never sets one alarm shorter than 30 seconds on Chrome (1 minute elsewhere) | The lock check every 10 seconds: a plain `setInterval` for the first 30 seconds, then several alarms with staggered start times |
| **Does not survive** | | Every in-memory object: the SDK instance, open ports, subscriptions |

- **"Memory" does not always mean memory.** State declared as `memory-large-object` is written to disk on MV3, encrypted with a key that lives only in `chrome.storage.session`. A comment on `RevealedCipherService` in `libs/common` says never to use that slot for revealed cipher views, because the MV3 browser backs it with disk.
- **A restart is a full rebuild.** There is no "already started" check in `bootstrap()`. INFERENCE: the cost of every restart is the whole constructor plus the SDK load.
- **The popup's vault list tolerates a restart.** The popup's cipher service (`ForegroundCipherService`) treats "no answer" as "not ready yet" and waits for the background's next `cipherListViewsChanged` announcement.
- **Locking can reload the whole extension.** After a lock or logout, if no account is still unlocked and no account holds a PIN that lives only in memory, the background reloads the whole extension to wipe memory (`chrome.runtime.reload()`, or a page reload on Safari). Open popups are told to close first.

<!-- chapter: The popup -->

**The popup, the sidebar and a popped-out window are the same Angular app** opened at different addresses. Each open one is its own context.

**It is not a thin view.** Its provider list ([`services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/popup/services/services.module.ts)) starts from the shared list every Angular client uses, so the popup has its own state services, key service, cipher service, API client and SDK. A small set of services are replaced by stand-ins whose names start with `Foreground`. Most exist because some jobs must have exactly one owner. The cipher stand-in exists so the popup does not decrypt the whole vault again each time it opens.

| The popup's stand-in | What it does instead |
|---|---|
| `ForegroundCipherService` | Asks the background for the decrypted vault list. Everything else it does itself ([page 2.7](2-7-where-a-screen-gets-its-data.md)). |
| `ForegroundSyncService` | Sends `doFullSync` and waits up to 30 seconds for `fullSyncFinished` |
| `ForegroundLockService` | Sends `lockAll` or `lockUser` and waits for the background to finish |
| `ForegroundVaultTimeoutService` | Nothing. The lock timer runs only in the background. |
| `ForegroundServerNotificationsService` | Emits nothing, and throws if asked to start listening. Server push arrives only in the background. |
| `ForegroundUnlockService` | Unlocks in the popup, then announces the user key to the background |
| `ForegroundBrowserBiometricsService` | Forwards biometrics status and unlock calls to the background; its key-storage calls do nothing in the popup |
| `ForegroundTaskSchedulerService` | Runs each timer locally and also registers it in the background as a fallback |
| `ForegroundMemoryStorageService` | On MV3: reads and writes large memory state over a port named `session` (ordinary memory state goes straight to `chrome.storage.session`). On MV2: carries all memory state over that port to the background page. |

**How the popup talks to the background** ([page 2.6](2-6-how-processes-talk.md) has the full picture):

- **One-off messages** through `chrome.runtime.sendMessage`, wrapped by `BrowserApi`. The background's switch over message names is [`runtime.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/runtime.background.ts).
- **Long-lived ports** through `chrome.runtime.connect`: `session` for the memory storage described in the table above, one for the task scheduler, `new_popup` so the background knows when the popup closes, and one for SDK IPC.
- **Storage change events.** Both contexts wrap the same `chrome.storage` areas, so a write by one is an event in the other. (On MV2 this holds for disk state only.)

**The popup starts in a fixed order** ([`init.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/popup/services/init.service.ts)): load the SDK, start listening for unlocks, start SDK IPC, wait for the background's migrations, then translations and the view cache. The view cache is what lets a half-filled form survive the popup closing: the background keeps it for two minutes after the popup's port disconnects.

<!-- chapter: One autofill, step by step -->

Autofill means the extension types a saved username and password into a page. Example: the user presses Ctrl+Shift+L on a login page.

```stepper figure=figures/2-2-autofill.svg title="One autofill from the keyboard shortcut"
code: trigger apps/browser/src/autofill/content/trigger-autofill-script-injection.ts | three lines
code: runtime apps/browser/src/background/runtime.background.ts | the background's message switch
code: injector apps/browser/src/platform/services/browser-script-injector.service.ts
code: init apps/browser/src/autofill/content/autofill-init.ts
code: autofill apps/browser/src/autofill/services/autofill.service.ts
code: orchestrator apps/browser/src/autofill/orchestration/default-orchestrator.ts
code: shortcut apps/browser/src/background/commands.background.ts
code: e-set apps/browser/src/autofill/services/insert-autofill-content.service.ts

# A tiny script in every frame asks for the real one
parts: trigger e-trigger runtime
key: The manifest lists two content scripts. One relays messages from the web vault, in the top frame only. The other runs in every frame and does one thing: it sends `triggerAutofillScriptInjection` to the background.

A frame is the page itself or an iframe inside it. The trigger script runs in each one as the frame starts to load.

# The background injects the content script into that frame
parts: runtime e-runtime-injector injector e-inject init
key: The background chooses which script bundle to inject from the user's settings, and refuses blocked sites at this step.
changed: The frame now runs `AutofillInit`, in the content script's isolated world.

There are four bundles: with or without the inline menu, with or without the save bar. A small context menu handler goes in too, and `autofiller.js` when fill on page load is on. Injection goes through one class, `BrowserScriptInjectorService`. It calls `chrome.scripting.executeScript` on MV3 and `chrome.tabs.executeScript` on MV2.

# The content script scans the page and reports its fields
parts: init form e-details autofill
key: When asked by the background, the content script walks the page, gives each field a short id, and sends the list back. This list is called the page details.

The content script does nothing until the background sends `startAutofillMonitors`. Once the page has loaded it asks the background to collect (`bgCollectPageDetails`); the background answers with `collectPageDetails`, and the list comes back as `collectPageDetailsResponse`. The background asks again whenever it is about to fill. Each field's id (its `opid`, for example `__3`) is how the background later says which field to fill.

# The user presses the shortcut
parts: shortcut e-shortcut orchestrator
key: The browser delivers the shortcut to the background, which hands it to the autofill orchestrator. Every kind of fill goes through this one class.
changed: A fill request joins the queue for this tab. A shortcut fill covers every frame of the tab; only fills on page load are queued per frame.

The other ways in are a click in the popup, the context menu, the inline menu, and fill on page load. If the vault is locked, the background opens an unlock window first.

# The orchestrator reads the page and picks an item
parts: orchestrator e-orch-autofill autofill e-details e-ciphers ciphers
key: The orchestrator asks for fresh page details and, in parallel, asks which saved logins match this address.

Matching uses each login's saved addresses and its match rule (by default, same registered domain). Pressing the shortcut again moves to the next matching item.

# Commit: check the tab again, then build the fill script
parts: orchestrator e-orch-autofill autofill
key: Just before filling, the orchestrator checks that the tab is still in front and still shows the same address. Then `AutofillService` works out which field gets which value.
changed: A fill script exists: a list of steps such as "fill field `__3` with this text".

Field choice is by rules of thumb: a password field is one of type `password` or one whose name looks like it; the username is a text, email or phone field before it, preferably in the same form.

# Each fill script goes only to its own frame and is replayed
parts: autofill e-fill init e-set form
key: The background sends `fillForm` only to the frame whose fields the script was built from. A page with login fields in several frames gets one script per frame. The content script sets each value, 20 milliseconds apart, and fires the events a page expects from typing.
changed: The form is filled. The password crossed from the background to the content script inside the fill script.

The content script ignores the message if the frame's address changed in the meantime. On a plain HTTP page whose saved login has an HTTPS address, or in an iframe whose address does not match the item, it asks the user to confirm first.
```

**The two visible pieces of autofill** are built to keep the page from reading them.

- **The inline menu** is the list that appears under a focused field. The content script creates an element with a closed shadow root in the page. Inside is an iframe that loads an extension page, and inside that a second, sandboxed iframe that draws the list. Item names, usernames and current one-time codes are sent into it. Passwords are not: a click sends back only an opaque id, and the background fills.
- **The save bar** is the prompt to save or update a login. Submission is detected two ways: the content script watches form submits, clicks and the Enter key, and the background watches network requests from pages that have login fields.

**Passkeys take a different route.** A script injected into the page's own world replaces `navigator.credentials.create` and `get`, and relays through a content script to the background. The WebAuthn logic itself is TypeScript under `libs/common/src/platform/services/fido2/`.

**Who owns what** (from `.github/CODEOWNERS`): the Autofill team owns `apps/browser/src/autofill` and `libs/common/src/autofill`. Platform owns `apps/browser/src/platform`, which includes the script injector, `BrowserApi`, the storage services and the offscreen document. Browser autofill is all TypeScript; none of it is in the SDK.

```callout tone=info title="The autofill folder describes more than is built"
The design notes inside `apps/browser/src/autofill` (files ending `design.md`) describe a target. Part of it exists as code that the running extension does not call yet: nothing outside `lifecycle/tab/` imports the tab state machine there, and the only imports from the workflow engine in `orchestration/workflow/` are type-only. A live class with a similar name, `DefaultAutofillLifecycleService` under `services/`, is something else. FACT for the imports; INFERENCE that the notes describe where the code is heading.
```

<!-- chapter: Where is what -->

On GitHub: [`apps/browser/src/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/).

```filetree
. apps/browser/
.   src/manifest.v3.json -- the MV3 manifest: static content scripts, shortcuts, sandboxed pages
.   src/manifest.json -- the MV2 manifest (Firefox, Safari)
.   webpack.base.js -- every bundle: popup, background, each content script
.   src/platform/background.ts -- the background's entry: seven lines
.   src/background/
.     main.background.ts -- every background service, and bootstrap()
.     runtime.background.ts -- the switch over incoming messages
.     commands.background.ts -- keyboard shortcuts
.   src/popup/
.     main.ts -- the popup's entry; starts Angular only after the page's load event, which is when Chrome shows the popup
.     services/services.module.ts -- the popup's providers, including the Foreground stand-ins
.     services/init.service.ts -- the popup's start-up order
.     app.component.ts -- reacts to locked, logged out, reload
.   src/platform/ -- owned by Platform
.     browser/browser-api.ts -- the wrapper around chrome.* that all code must use
.     services/browser-local-storage.service.ts -- chrome.storage.local
.     services/browser-memory-storage.service.ts -- chrome.storage.session
.     services/local-backed-session-storage.service.ts -- large memory state, encrypted onto disk
.     storage/ -- the port-based memory storage for the popup; offscreen storage
.     services/task-scheduler/ -- timers on top of chrome.alarms
.     services/browser-script-injector.service.ts -- the one place scripts are injected
.     offscreen-document/ -- the hidden page for clipboard and localStorage access (Chromium builds)
.     popup/view-cache/ -- keeps popup forms across close and reopen
.     ipc/ -- SDK IPC for the extension
.   src/autofill/ -- owned by the Autofill team
.     content/ -- the trigger script, the bootstraps, AutofillInit
.     services/autofill.service.ts -- injection, page details, fill scripts (3,366 lines)
.     orchestration/default-orchestrator.ts -- the single path every fill takes
.     services/collect-autofill-content.service.ts -- scans the page
.     services/insert-autofill-content.service.ts -- replays a fill script
.     background/overlay.background.ts -- the inline menu's logic (3,906 lines)
.     overlay/inline-menu/ -- the inline menu's pages and iframes
.     background/notification.background.ts -- the save bar
.     fido2/ -- passkeys: page script, content script, background
.   src/key-management/ -- unlock, lock timer and reload for the extension
.   src/safari/ -- the Swift side of the Safari build
```

<!-- chapter: Docs versus code -->

- **The getting-started page does not say Firefox and Safari build as MV2.** The [browser getting-started page](https://contributing.bitwarden.com/getting-started/clients/browser/) says the build commands use Manifest v3 by default and that Firefox and Safari should use their own `build:watch:<browser>` commands. That those commands produce MV2 builds is visible in `package.json`.
- **ADR 0015 describes decorators that are not in the code.** [ADR 0015](https://contributing.bitwarden.com/architecture/adr/short-lived-browser-services) (status Accepted) describes `@browserSession` and `@sessionSync`. Neither appears in the clients code at this commit. INFERENCE: the `Foreground` stand-ins and shared storage now do that job.
- **ADR 0007 names a class that does not exist.** It says `LocalBackedMemoryStorageService`; the closest class in the code is `LocalBackedSessionStorageService`.
- **The autofill deep dive describes an earlier version of the code.** [The autofill pages](https://contributing.bitwarden.com/architecture/deep-dives/autofill/) list script files not in the repository at this commit (`onCommandListener.ts`, `contextMenu.background.ts`), say the inline menu shows usernames partly masked (the code sends them as they are), and describe one sandboxed iframe where the code nests two. The design notes inside the repository were changed more recently (December 2026, against July 2026 for the deep dive).
- **The dependency injection page mentions browser factory files.** It describes `[name]-service.factory.ts` files; no file at this commit has that naming.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, contributing-docs `07fbe909cc`, both dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was run in a browser.** How long Chrome waits before stopping an idle service worker, and what `chrome.storage.session` keeps across a restart, are the browser's documented behaviour, not something read in this code.
- **Whether the popup's storage and scheduler ports reconnect** if the service worker restarts while a popup is open. No reconnect code was found in those two classes; the effect was not tested.
- **Card, identity and SSH key fills, automatic submit, and HTTP basic auth.** Only the login fill was traced.
- **The Safari build beyond its manifest and Swift handler file.**
- **Which builds reach the stores.** The "Build that ships" column is read from the npm scripts and the build workflow's output names. Store publication is decided outside this repository.
