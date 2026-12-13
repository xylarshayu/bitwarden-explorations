---
title: The desktop app
objective: The two Electron processes and what each owns, the door between them, the Rust module only the main process loads, and how a browser extension unlocks with the desktop's fingerprint prompt.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.3. [Back to the map of the clients](2-0-clients-map.md).

The desktop app is an Electron app with one window. The surprise is where the vault lives.

- **The vault lives in the renderer, not in main.** The renderer process (the window) runs Angular and the full set of shared services: keys, decryption, sync, API calls, the lock timer, and the SDK with one client per user.
- **The main process is the host and the disk.** It owns the window, tray, menus, updater, the state file on disk, the OS keychain, and every native integration. It runs state migrations before the window opens.
- **Main does not decrypt the vault.** It has no key service, only a small set of state services and an SDK client that works without keys. It is still handed secrets to do OS work, and one of them is the user key itself: main holds it for biometric unlock, and stores it in the OS keychain when the lock timeout is "never". The figure lists the rest.
- **The renderer reaches main through one global, `window.ipc`.** A preload script (code Electron runs in the window before the page, with access to Electron's messaging) exposes it. Each team owns one part of it.
- **A Rust module does the OS work.** `desktop_napi` is a native Node addon built from the repository's own Rust code. Only the main process loads it. It is separate from the SDK.
- **Browsers and the CLI reach the desktop through a small Rust program**, `desktop_proxy`, which copies frames between its standard input and output and a local socket that main listens on.
- **Locking kills the window's process.** When every account is locked, main crashes the renderer on purpose and reloads it, so no key is left in JavaScript memory. Two exceptions are in the next chapter.

```figure src=figures/2-3-processes.svg title="The desktop app's processes and what sits around them"
The dashed arrow is main reloading the renderer on lock. The box at the bottom left is a note, not a component: it lists what main receives from the renderer in decrypted form.
```

<!-- chapter: Two processes and who owns what -->

Electron gives every app a **main process** (Node, no window) and one **renderer process** per window (a web page). Bitwarden uses one long-lived window.

| The job | Renderer | Main |
|---|---|---|
| Hold the user key, decrypt the vault | Yes | No |
| Call the server, sync, receive server push | Yes | No (it only keeps a 5-minute timer that tells the renderer to check) |
| Run the lock timer | Yes | It reports OS events: sleep, screen lock, idle |
| Read and write the state file | Asks main for every read and write | Yes |
| Run state migrations | Waits | Yes, before the window is created |
| Talk to the OS keychain, biometrics, clipboard | Asks main | Yes, through the Rust addon. One exception: the macOS Touch ID prompt is Electron's own. |
| Listen for browser extensions and the CLI | Answers the requests | Runs the socket server and passes frames on |
| Feature flags | Has `ConfigService` | Has none: it reads the copy the renderer saved to disk |

**How main starts** ([`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts), 600 lines, every service created with `new`):

1. The real entry is [`entry.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/entry.ts). It creates `Main` and calls `bootstrap()`.
2. The constructor takes the single-instance lock, picks the storage backend, and builds about 60 objects in order (63 `new` calls in the constructor).
3. `bootstrap()` registers the keychain and biometrics handlers, then runs migrations. Everything else waits for them.
4. It loads the SDK's WebAssembly into main and starts SDK IPC. A comment says main's handlers must be ready "before `windowMain.init()`, so the renderer always finds main's IPC client and handlers ready".
5. It creates the window.
6. It writes the native messaging manifests (the small files that tell each browser where `desktop_proxy` is) and starts the socket server.

**How the renderer starts** ([`init.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/app/services/init.service.ts)): load the SDK, start SDK IPC, register the biometrics handlers, wait for main's migrations, start shared unlock, unlock any account set to never lock, then start the lock timer and server push.

**Main is no longer only OS glue.** It has had its own account service since October 2023, a global state provider since November 2023 and the full set of state providers since January 2024. In November 2026 it also gained an organisation service, a policy service and an SDK client. The class comment on that SDK client says what it cannot do:

```code lang=ts file=apps/desktop/src/platform/main/main-sdk.service.ts
/**
 * Main process {@link SdkService} limited to the stateless client.
 *
 * The main process has no key, API or config services, so it cannot build user clients. Services
 * that only need stateless SDK operations (e.g. policy filtering) can still run here.
 *
 * The client is created without a token provider, device information or feature flags. Expand the
 * settings to match `DefaultSdkService` before using it for anything that makes requests.
 */
```

- **Nothing in main reads that policy service yet.** `policyService` is assigned in `main.ts`, and no other code reads it; a test (`main-sdk.service.policy.spec.ts`) builds the same wiring to check it. INFERENCE: it is groundwork for enforcing a policy in main.
- **State flows one way.** Every disk write by the renderer goes through main, so main's state services see it at once. A write by main is not announced to the renderer. A comment on the field says so: "main must not write policy state, the renderer would not observe it".
- **Disk state doubles as a signal.** Example: the renderer sets `preventScreenshots` in state, and main, watching that state, calls Electron's content protection.

**Locking reloads the process.** When no account is unlocked, the shared `DefaultProcessReloadService` asks for a reload. The renderer sends `reload-process`; main calls `forcefullyCrashRenderer()` and loads the page again. The default lock timeout on desktop is "on restart".

- **Exception: a PIN that lives only in memory.** The reload is skipped while any account holds a PIN set to work only after the first unlock, because a reload would lose it.
- **Exception: Linux without core-dump protection.** If core dumps cannot be turned off, main reloads the page without the crash, so that no dump of the renderer's memory is written.

<!-- chapter: The door between them -->

**One global, five owners.** [`preload.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/preload.ts) is 18 lines: it exposes one object as `window.ipc`. That object is put together from one preload file per team:

| Part of `window.ipc` | Owner | What is in it |
|---|---|---|
| `ipc.platform` | Platform | Storage, keychain, the message bus, SDK IPC, clipboard, logging, power monitor, native messaging manifests, the file picker |
| `ipc.keyManagement` | Key Management | Biometrics |
| `ipc.autofill` | Desktop Native (the OS autofill and passkey part: the passkeys teams) | OS autofill and passkeys, the SSH agent, typing into other apps |
| `ipc.auth` | Auth | The login request notification |
| `ipc.tools` | Tools | Importing from Chromium browsers and from 1Password |

**The window is locked down.** It is created with `nodeIntegration: false` and `contextIsolation: true`, so page code cannot reach Node or Electron directly. INFERENCE: it is also sandboxed, because `sandbox` is not set and sandboxing has been Electron's default for years; a comment in the code calls the preload "the sandboxed preload".

**On the main side there is no single router.** 55 handler registrations (`ipcMain.handle`, `.on`, `.once`) are spread over 23 files; each class registers its own, mostly in its constructor or `init()`. Example, the whole of disk storage:

```code lang=ts file=apps/desktop/src/platform/main/electron-storage.service.ts
    ipcMain.handle("storageService", (event, options: Options) => {
      switch (options.action) {
        case "get":
          return this.get(options.key);
        case "has":
          return this.has(options.key);
        case "save":
          return this.save(options.key, options.obj);
        case "remove":
          return this.remove(options.key);
      }
    });
```

**Three kinds of traffic share the door.** [Chapter 6](2-6-how-processes-talk.md) compares them across all clients.

| Kind | Electron channel | Used for |
|---|---|---|
| Purpose-built calls | One channel per job: `storageService`, `keytar`, `biometric`, `clipboard.read` and so on | Most things. Request and reply. |
| The older message bus | `messagingService`, both directions | Named commands with no reply. Example: main sends `systemLocked`; the renderer sends `updateAppMenu`. |
| SDK IPC | `ipc.send` to main, `ipc.onMessage` to the renderer | The Rust-defined protocol shared with the extension and CLI. Main is both an endpoint and the relay to the socket. |

**Where the disk state is.** Main keeps all of it in one file, `data.json`, in Electron's user data folder (INFERENCE for the exact folder per OS; the app was not run). Portable Windows builds, Snap builds and the `BITWARDEN_APPDATA_DIR` variable move that folder. Writes are cached and flushed 200 milliseconds after the last change, 5 seconds at most. Two backends exist side by side, chosen by the flag `PM47525_DesktopJsonFileStorage`; [page 2.5](2-5-state-and-storage.md) covers storage.

<!-- chapter: The Rust module -->

`apps/desktop/desktop_native` is a Rust workspace inside the clients repository: 14 crates (Rust packages: 13 listed as workspace members, plus a small Objective-C bridge) and about 37,000 lines of Rust, tests included. It exists because some OS features have no usable JavaScript API.

- **One crate becomes the Node addon.** `napi` builds `@bitwarden/desktop-napi`, a `.node` file. The tool is napi-rs, which generates the JavaScript bindings and a TypeScript declaration file from annotated Rust.
- **Only main loads it.** Webpack leaves it out of the bundle and main `require`s it at run time. Renderer and preload files import its types only.
- **It is not the SDK.** The SDK is another repository, compiled to WebAssembly, loaded in every TypeScript client. `desktop_native` is native code for Electron main. It borrows three SDK crates (`bitwarden-crypto`, `bitwarden-random`, `bitwarden-sensitive-value`), pinned to a git commit in its `Cargo.toml`.
- **Three crates become separate programs**: `desktop_proxy`, a Windows helper for importing from Chrome, and the Windows passkey plugin. A fourth, `process_isolation`, becomes a separate Linux library that is preloaded into the app's processes.

**What the addon offers.** [`index.d.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/desktop_native/napi/index.d.ts) is the whole TypeScript surface. It is the best single file to open.

| Namespace in the addon | What it does | Rust crate behind it |
|---|---|---|
| `passwords` | Read and write the OS keychain | `core` |
| `biometrics` | Hold a key and release it after Windows Hello or polkit | `biometric`, `secure_memory` |
| `ipc` | The local socket server that `desktop_proxy` connects to | `core` |
| `sshagent` | An SSH agent that serves keys from the vault | `ssh_agent` (the largest crate, 8,800 lines) |
| `autofill`, `passkey_authenticator` | Bridges to the OS's own autofill and passkey systems | `autofill_provider`, `win_webauthn`, `windows_plugin_authenticator` |
| `autotype`, `autotype_mvp` | Type a login into another app's window (Windows) | `autotype` |
| `clipboards`, `autostart`, `powermonitors` | Small OS jobs | `core` |
| `windows_registry`, `logging` | Registry keys for browser manifests; Rust log lines passed to JavaScript | The `napi` crate itself |
| `processisolations` | Stop other processes from reading the app's memory | `core` (the separate `process_isolation` crate is the Linux preload library, not part of the addon) |
| `chromium_importer` | Read saved logins out of Chromium browsers | `chromium_importer` |

**Who owns it.** By `CODEOWNERS`, Platform owns `desktop_native` by default, which includes the proxy, the socket code and the addon's shell. Key Management owns biometrics, secure memory and process isolation. The Desktop Native team owns the SSH agent and autotype. The passkey and OS autofill crates belong to `@bitwarden/team-skunkworks` and `@bitwarden/team-passkeys-dev` (the passkeys teams). Tools owns the importer.

<!-- chapter: Biometrics -->

Biometric unlock means: the user proves presence to the OS (fingerprint, face, or the OS password prompt), and the app gets back the user key it stored earlier.

**The renderer never talks to the OS.** `RendererBiometricsService` forwards every call over the `biometric` channel. In main, `MainBiometricsService` picks one implementation for the OS it runs on.

| OS | What asks the user | Where the user key waits while locked | In Rust? |
|---|---|---|---|
| Windows | Windows Hello | In protected memory inside the addon. Optionally also in the Windows credential store, encrypted with a key that only a Windows Hello signature can recreate. | Yes |
| Linux | polkit (the desktop's authorisation prompt) | In protected memory inside the addon. Optionally also in the Secret Service, as the plain key. | Yes |
| macOS | Touch ID, through Electron's `promptTouchID` | In the macOS keychain, as base64 text | Partly. The prompt is Electron's. The keychain item is read and written through the addon's `passwords` module. The Rust `biometric` crate has no macOS code. |

- **The "biometric unlock key" is the user key.** When biometric unlock is on, each normal unlock sends the user key to main as base64, so main can hold it for the next biometric unlock. FACT.
- **"Never lock" also puts the user key in main's hands.** With the lock timeout set to "never", each unlock writes the user key to secure storage. On desktop that is the `keytar` channel to main, which stores it in the OS keychain.
- **On macOS, Touch ID is a gate in app code, not a cryptographic lock.** Main first calls `promptTouchID`, then reads the keychain item. INFERENCE from the code: the protection at rest is the keychain's own access rules.
- **The Linux "persistent" option weakens the guarantee, and the code says so.** The file's header states that with the key in the Secret Service, "any un-sandboxed process running as the user can read the key". It is off unless the user opts in.

<!-- chapter: Unlocking the extension from the desktop -->

A browser extension has no access to the fingerprint reader. So it asks the desktop app, which does. The CLI does the same.

```stepper figure=figures/2-3-unlock.svg title="The extension unlocks with the desktop's biometric prompt"
code: ext apps/browser/src/key-management/biometrics/background-browser-biometrics.service.ts
code: e-native apps/browser/src/platform/ipc/transports/desktop-ipc.transport.ts | the extension's only call site of connectNative
code: proxy apps/desktop/desktop_native/proxy/src/main.rs | 189 lines
code: server apps/desktop/src/main/native-messaging.main.ts | manifests and the socket server
code: e-forward apps/desktop/src/platform/services/ipc.main.service.ts | the relay
code: renderer apps/desktop/src/key-management/biometrics/renderer-biometrics.service.ts
code: bio apps/desktop/src/key-management/biometrics/main-biometrics.service.ts

# The desktop app starts listening
parts: server
key: On every start, main writes the native messaging manifest for the browsers it knows and opens a local socket named `bw`.

The manifest is a small JSON file that tells the browser which program to start, under the host name `com.8bit.bitwarden`, and which extension ids may start it. On macOS and Linux it is `com.8bit.bitwarden.json` in each installed browser's folder. On Windows it is `chrome.json` and `firefox.json` plus a registry key for each browser in main's list. There is no longer a setting to switch this on.

# The extension opens a port; the browser starts the proxy
parts: ext e-native proxy e-socket server
key: The extension background calls `connectNative`. The browser starts `desktop_proxy`, which connects to the socket and says what kind of client it is.
changed: Main has one more entry in its list of connected clients.

The extension tries again every 10 seconds while it has no connection, and only if it holds the `nativeMessaging` permission. Safari does not use this path.

# The two ends agree on an encrypted session
parts: ext e-noise renderer
key: The extension sends a "discover" request to the desktop renderer. No session exists yet, so the SDK first runs a Noise handshake with the renderer through the pipe. After that, the proxy and main carry bytes they have no key for.

The handshake is the NN pattern: neither side proves who it is. It is not a separate step in the TypeScript; it happens inside the first send to a destination. A session older than five minutes re-keys on its next send. INFERENCE for "have no key for": main has its own SDK IPC client with its own sessions, and it forwards frames addressed to the renderer without opening them.

# The user chooses biometric unlock in the extension
parts: ext e-native proxy e-socket server e-forward renderer
key: The extension sends one request, `UnlockBiometrics`, addressed to the desktop renderer. Main sees the address and forwards the frame to the window.

The call in TypeScript is `ipcRequestUnlockBiometrics`, a function exported by the SDK. It waits up to 60 seconds.

# The renderer asks main for the key
parts: renderer e-bio bio
key: The renderer's handler calls the same service the desktop's own lock screen uses, which invokes the `biometric` channel.

# Main asks the OS
parts: bio e-os os
key: The OS shows its prompt: Touch ID, Windows Hello, or polkit. If the user approves, main gets the user key from where it was waiting.
changed: Main's JavaScript holds the user key for a moment. (On Windows and Linux, once the app has been unlocked since it started, the addon inside main has held it in protected memory all along.)

# The key travels back
parts: os e-os bio e-bio renderer e-forward server e-socket proxy e-native ext
key: Main returns the key to the renderer. The renderer puts it in the encrypted reply, which goes back through main, the socket and the proxy to the extension.
changed: The user key is now in the extension background.

The SDK's comment on this reply says the user key is returned this way "temporarily", until shared unlock replaces it.

# The extension checks the key and unlocks
parts: ext
key: The extension checks that the key really decrypts this user's data (`validateUserKey`), then unlocks itself. The desktop app stays locked.
changed: The extension is unlocked.

A constant in the renderer, `SET_USERKEY_UNLOCK = false`, is why the desktop does not unlock too. Its comment says to turn it on only after shared unlock has rolled out.
```

**The CLI uses the same path.** `bw unlock`, run interactively with no password, starts `desktop_proxy --client=cli` itself and sends three requests over the same path: discover, get biometrics status, and unlock with biometrics. The CLI's README says this needs desktop 2026.9.0 or newer.

**Is this a link between equals?** Not when connecting: the extension or CLI always starts the connection, and the desktop only listens. Once connected, either side can send: main can address one connected client or all browser extensions at once. [Chapter 6](2-6-how-processes-talk.md) answers this question in full.

**What protects it.**

- **The OS prompt, shown by the desktop app.** This is the real gate.
- **The key check in the extension.** A wrong key is rejected.
- **Encryption against eavesdropping only.** The SDK's comment on the Noise provider: "active MITM attacks are not protected against".
- **Not checked by the desktop: who is asking.** The biometrics handlers the renderer registers (SDK code) ignore the request's sender information, and no code was found that verifies the program on the other end of the socket. INFERENCE: any program running as the same user that can start the proxy can ask, and gets the key if the user approves the prompt.

```callout tone=info title="What the older write-ups describe is gone"
Until November 2026 this path was a separate protocol: an RSA key exchange (`setupEncryption`) and messages wrapped as encrypted strings, handled by `NativeMessagingBackground` in the extension and `BiometricMessageHandlerService` on desktop. Both classes are deleted. Only the DuckDuckGo browser integration still uses a protocol of that older kind (an RSA key exchange, `bw-handshake`, then encrypted messages), and its classes are marked deprecated.
```

<!-- chapter: Other jobs main does for the OS -->

| The job | How it works | Owner |
|---|---|---|
| **SSH agent** | The Rust agent listens on its own socket (`~/.bitwarden-ssh-agent.sock` by default, or a named pipe on Windows). The renderer decrypts SSH keys from the vault and pushes them to main. Signing asks the user in the window. | Desktop Native |
| **Typing a login into another app** (autotype, Windows) | The version that types today runs on plain Electron channels and calls the Rust crate; its files are marked "MVP, delete with PM-41067". Its replacement answers the renderer over SDK IPC and so far lists running apps; its typing step is still a TODO in the code. | Desktop Native |
| **OS autofill and passkeys** | A macOS extension written in Swift (`apps/desktop/macos`) and a Windows plugin talk to main over a second socket, named `af`. | Passkeys teams |
| **Process hardening** | At start, outside development builds and confined Snap installs, main asks the addon to block debuggers and memory dumps. | Key Management |
| **Updates** | `electron-updater`, checked every 12 hours. Off for store builds and Windows portable builds, and switched off for Linux in code. Before restarting it asks the renderer whether it is safe to restart (the renderer checks for unsaved changes). | Not listed in `CODEOWNERS` |
| **Deep links** | Main registers the `bitwarden://` scheme and passes each link to the renderer as a `deepLink` message. Used for single sign-on, Duo two-step login, LastPass import and SSO cookie vendor callbacks. | Not listed |

- **SSH keys stay in the agent when the vault locks.** A comment says: "Keys are kept in the agent's keystore on vault lock so ssh-add -L still works locked."
- **The core main-process files have no owner line.** `main.ts`, `entry.ts`, `preload.ts` and the `src/main/` folder match no pattern in `CODEOWNERS`. `src/platform`, `scripts`, `resources` and `desktop_native` are Platform's.

**Packaging in one paragraph.** `electron-builder` produces dmg and zip (macOS), a portable build, an installer and appx (Windows), and deb, rpm, AppImage and snap (Linux). The Mac App Store build runs inside Apple's sandbox, and the code branches on it: no single-instance lock, no updater. A script run after packaging sets Electron's fuses (switches burnt into the binary): running as plain Node is off, the inspector arguments are off, loading code from outside the app archive is off.

<!-- chapter: Where is what -->

On GitHub: [`apps/desktop/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/).

```filetree
. apps/desktop/
.   src/entry.ts -- the real entry of the main process
.   src/main.ts -- every main-process service and the start-up order; open this first
.   src/preload.ts -- exposes window.ipc; 18 lines
.   src/preload.base.ts -- joins the five team preloads into one object
.   src/main/ -- main-process classes
.     window.main.ts -- the window, its security settings, the crash-and-reload on lock
.     messaging.main.ts -- main's side of the older message bus; the sync timer
.     native-messaging.main.ts -- browser manifests and the socket server
.     tray.main.ts, updater.main.ts, power-monitor.main.ts, menu/
.   src/app/ -- the renderer: the Angular app
.     services/services.module.ts -- the renderer's providers
.     services/init.service.ts -- the renderer's start-up order
.     app.component.ts -- reacts to messages from main: lock, deep links, OS events
.   src/platform/ -- owned by Platform
.     preload.ts -- the ipc.platform part of the door
.     main/electron-storage.service.ts -- the state file, served over the storageService channel
.     main/storage/ -- the two file backends and the write cache
.     main/desktop-credential-storage-listener.ts -- the OS keychain, served over the keytar channel
.     main/main-sdk.service.ts -- main's SDK client, without user keys
.     services/ipc.main.service.ts -- SDK IPC in main: endpoint and relay
.     services/ipc-renderer.service.ts -- SDK IPC in the renderer
.     services/electron-renderer-storage.service.ts -- the renderer's storage: every call goes to main
.   src/key-management/
.     preload.ts -- the ipc.keyManagement part of the door
.     biometrics/renderer-biometrics.service.ts -- forwards to main; answers the extension and CLI
.     biometrics/main-biometrics.service.ts -- picks the OS implementation
.     biometrics/os-biometrics-mac.service.ts -- Touch ID plus keychain
.     biometrics/native-v2/ -- Windows and Linux, through the Rust addon
.   src/autofill/ -- SSH agent, autotype, OS autofill and passkeys
.   src/services/ -- mixed services: main's messaging sender and SDK loader, and the deprecated DuckDuckGo message handlers
.   desktop_native/ -- the Rust workspace
.     napi/index.d.ts -- the addon's whole TypeScript surface
.     napi/src/ -- one thin Rust file per namespace
.     proxy/src/main.rs -- desktop_proxy
.     core/src/ipc/ -- the socket: paths, server, client, announcement
.     biometric/src/ -- Windows Hello and polkit
.     secure_memory/ -- keys held in protected memory
.     ssh_agent/ -- the SSH agent
.   macos/ -- the Xcode project for the macOS autofill extension
.   electron-builder.json -- what gets packaged for each OS
.   scripts/after-pack.js -- fuses and signing steps after packaging
```

<!-- chapter: Docs versus code -->

- **The dependency injection page describes a smaller main.** [It says](https://contributing.bitwarden.com/architecture/clients/dependency-injection) main "is primarily used for Electron behavior and native integrations" and registers a smaller set of services. True, but main also has state and account services, and since November 2026 organisation and policy services and an SDK client.
- **The biometric setup page describes an older setup.** [It says](https://contributing.bitwarden.com/getting-started/clients/browser/biometric) Linux is not supported, tells the reader to turn on a browser integration setting, and describes confirming in the desktop app. The code supports Linux through polkit, the setting is gone, and there is no confirmation step for browser extensions (the desktop's confirmation dialog remains only in the DuckDuckGo handler).
- **The lock states page predates the Linux persistent option.** It says the Linux biometric key is only ever held in memory. The code has an opt-in path that stores it in the Secret Service.
- **The memory hardening page links to an older location.** It links `EncryptedMemoryStore` in `core/src/secure_memory` at an older commit; at this commit the store is in its own crate, `secure_memory`.
- **A code comment describes an older setup.** A comment in `ipc.main.service.ts` says an extension opens two native messaging connections, "one for IPC and one for biometrics". The extension code has one call site of `connectNative`.
- **`CODEOWNERS` still lists two deleted files** from the old biometrics protocol.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **The app was not run.** The location of `data.json` on each OS, and what each OS prompt looks like, come from the code and Electron's defaults.
- **Whether the local socket is restricted beyond the folder it sits in.** The server code was searched for a check of the connecting program and none was found; file permissions on the socket were not examined.
- **The Rust internals of Windows Hello, the passkey plugin and the OS autofill bridges** were skimmed, not read line by line.
- **The Safari path for biometrics** (a Swift handler in the Safari app) was not read.
- **How the Linux process-isolation library reaches renderer processes outside Flatpak.**
