---
title: The web vault and the CLI
objective: The two simplest clients. The web vault is one tab with three places to keep things. The CLI is a new process for every command, with a session that survives in the shell.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.4. [Back to the map of the clients](2-0-clients-map.md).

These two clients have no second process to coordinate with, which makes them the easiest place to see the shared code at work.

- **The web vault is one JavaScript context.** One Angular app in one tab holds every service and one copy of the SDK. There is no web worker and no service worker.
- **On web, "disk" means `sessionStorage`.** State that other clients write to disk goes to `sessionStorage` on web, which the browser drops when the tab closes. Only state marked `disk-local` reaches `localStorage`.
- **The encrypted vault never touches browser storage on web.** Items, folders, collections and Sends are declared to live in JavaScript memory on web, so they have to be fetched again after a page load (INFERENCE; see below).
- **Two builds of the web vault exist.** The build workflow makes the cloud images and the standard self-hosted image from the commercial build, which wraps the open-source app and adds to it.
- **The CLI is plain Node with no Angular.** Each `bw` command is a new process that builds about 130 services by hand, does one thing, and exits.
- **A CLI session lives in the shell, not in a daemon.** `bw unlock` prints a random key. That key, in the `BW_SESSION` environment variable, lets the next process decrypt the user key that was left on disk.
- **The CLI is less standalone than it looks.** On every start it tries to reach the desktop app, so that `bw unlock` can use the desktop's biometric prompt.

```figure src=figures/2-4-web.svg title="The web vault: one tab and what it reaches"
The quoted names under each store are what the state system calls it. The same code that writes "disk" on desktop writes to sessionStorage here.
```

<!-- chapter: The web vault in one tab -->

**How it starts.** [`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/main.ts) starts Angular with one root module. The provider list is [`core.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/app/core/core.module.ts) (65 providers of its own, on top of the shared list every Angular client uses; see [page 2.1](2-1-monorepo.md)). Before the first screen, [`init.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/app/core/init.service.ts) runs these in order:

1. Load the SDK's WebAssembly.
2. Run state migrations, once for `sessionStorage` and once more for `localStorage`.
3. Start SDK IPC and shared unlock ([page 2.6](2-6-how-processes-talk.md)).
4. Try to unlock the active account with a stored key, if there is one.
5. Start server push, the lock timer, translations and the rest.

**Routing.** All open-source routes are in one file, [`oss-routing.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/app/oss-routing.module.ts): 944 lines, 113 `path:` entries. Addresses use the hash form (`/#/vault`).

**What only the web vault has** (found in its routes; not compared against every other client): the organisation admin console, billing and subscriptions, reports, emergency access, and in the commercial build the provider portal and Secrets Manager. `apps/web` also has the highest share of files that import Angular of any app: 489 of its 696 non-test TypeScript files under `src`.

**No workers.** No `new Worker`, `SharedWorker` or `navigator.serviceWorker` appears in `apps/web` or `bitwarden_license/bit-web`. Server push on web uses the socket connection; web push is wired to a class named `UnsupportedWebPushConnectionService`.

**Connector pages** are the only other contexts. Each is a small separate HTML page with a small script of its own, outside the Angular app. They exist so that an outside party has a plain address to send the browser back to. The five main ones:

| Connector page | Who lands on it | How it hands the result to the app |
|---|---|---|
| `sso-connector.html` | The company's login provider, after single sign-on | Redirects into the app's `/#/sso` route, or posts `authResult` for the extension |
| `duo-redirect-connector.html` | Duo, after two-step login | A `BroadcastChannel` named `duoResult` for the web vault, `postMessage` to the extension's content script, and a deep link for desktop and mobile |
| `webauthn-connector.html` | Nobody directly: the web vault and the desktop app embed it as an iframe to talk to a security key | `postMessage` to the parent page, or a deep link when the mobile app opens it |
| `redirect-connector.html` | Links in emails | Rewrites the address into a hash route |
| `proxy-cookie-redirect-connector.html` | Self-hosted setups only (per its source comment) | Sends the browser to the server's `api/sso-cookie-vendor` path on the same origin |

Two more pages exist for security keys: `webauthn-mobile-connector.html` for the mobile app, and `webauthn-fallback-connector.html`, which the browser extension opens in a new tab and which posts `webAuthnResult` to the extension's content script. (The connectors README describes this as the Firefox fallback; at this commit the extension's WebAuthn component service returns true for "open in new tab" on every browser.)

**Which server it talks to.** There is no settings screen for this on web. `WebEnvironmentService` compares the page's hostname with the known cloud regions (US, EU and a government region, plus any extra regions a build's config adds, such as QA). If none matches, the server is the page's own origin, which is how a self-hosted web vault finds its server.

<!-- chapter: Where the web vault keeps things -->

Every piece of state in the clients is declared with a location, `"disk"` or `"memory"` ([page 2.5](2-5-state-and-storage.md)). Web bends this in two ways.

| Declared as | Where it goes on web | Survives a refresh | Survives closing the tab |
|---|---|---|---|
| `"disk"` | `sessionStorage` | Yes | No |
| `"disk"` with `web: "disk-local"` (36 of 117 definitions) | `localStorage` | Yes | Yes |
| `"disk"` with `web: "memory"` (5 definitions: sync, Sends, collections, folders, items) | JavaScript memory | No | No |
| `"memory"` | JavaScript memory | No | No |

The whole rule is one small class:

```code lang=ts file=apps/web/src/app/platform/web-storage-service.provider.ts hl=5,7,8
  override get(
    defaultLocation: PossibleLocation,
    overrides: Partial<ClientLocations>,
  ): [location: PossibleLocation, service: AbstractStorageService & ObservableStorageService] {
    const location = overrides["web"] ?? defaultLocation;
    switch (location) {
      case "disk-local":
        return ["disk-local", this.diskLocalStorageService];
      default:
        // Pass in computed location to super because they could have
        // overriden default "disk" with web "memory".
        return super.get(location, overrides);
    }
  }
```

- **Line 5 is the web-only choice.** A state definition may carry a different location for web. Without one, the declared location stands.
- **Lines 7 and 8 are the `localStorage` case.** Everything else falls through to the shared provider, where "disk" is whatever the app registered as disk. On web that is `sessionStorage`.

**What this means for a user** (INFERENCE from the table; the app was not run):

- **After a refresh the user is logged in but locked.** The login tokens are in `sessionStorage`; the user key was in memory and is gone.
- **After closing the tab the user is logged out.** Preferences and the "remember this device" token for two-step login remain, because those are `disk-local`.
- **The vault is downloaded again after each load**, because the encrypted items were only in memory.

**The lock timeout on web.** The default is 15 minutes in a production build ("Never" in a development build). "Never" is offered only in development builds, and "Immediately" is not offered at all. In a production build even the secure-storage slot is plain memory, so there is nowhere for a never-lock key to persist.

<!-- chapter: Open source and commercial builds -->

The repository holds two licences. Everything outside `bitwarden_license/` is GPL. Everything inside it is under the Bitwarden licence. Each app can be built either way.

| Build | Root module or entry | What it adds |
|---|---|---|
| Web, open source | `apps/web` | Nothing: this is the base |
| Web, commercial | `bitwarden_license/bit-web` | Provider portal, Secrets Manager, more admin and reporting screens |
| CLI, commercial | `bitwarden_license/bit-cli` | Device approval commands, Secrets Manager commands |
| Extension, commercial | `bitwarden_license/bit-browser` | Its own popup and background entry files, and privileged access (PAM) code for leased credentials |

- **The commercial web app contains the open-source one.** Its root module imports the open-source `CoreModule` and routing module and adds its own routes on top. The order of imports matters and is commented.
- **The commercial build swaps the SDK package.** Its webpack config has one alias: `@bitwarden/sdk-internal` becomes `@bitwarden/commercial-sdk-internal`. No application code changes.
- **What ships.** The build workflow makes the `web-cloud` image (US cloud) and the standard self-hosted `web` image from the commercial build. Only the `web-oss` image is the open-source build.

[Chapter 1](2-1-monorepo.md) has the numbers: `bitwarden_license` is about 76,000 lines of TypeScript, not counting tests, stories and type declarations.

<!-- chapter: The web vault and the extension -->

A web page cannot call an extension directly. Both channels below go through `window.postMessage`, which an extension content script on the page picks up and passes to the background.

| Channel | Carries | Switched on |
|---|---|---|
| Older commands | "Is the extension installed?", "open the extension at this screen", and the results of single sign-on, Duo and security-key steps started by the extension | Always. The content script is listed in the manifest for every page. |
| SDK IPC | Shared unlock: unlocking one unlocks the other | Behind two feature flags that both default to off: one for the content script (`ContentScriptIpcChannelFramework`), one for shared unlock (`SharedUnlockPart2`). Never on Firefox. |

The extension answers "installed?" only after its background confirms the page is a known vault address. [Chapter 6](2-6-how-processes-talk.md) covers both channels in depth.

<!-- chapter: The CLI: a new process per command -->

**The shape.** [`bw.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/bw.ts) is 47 lines. It does four things: build a `ServiceContainer`, call its `init()`, register the commands, and hand `process.argv` to the `commander` library.

- **`ServiceContainer` is the hand-built service list.** [`service-container.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts) is 1,308 lines with 128 `= new` statements. No file under `apps/cli/src` imports Angular.
- **`init()` runs before the arguments are parsed.** It loads the SDK, runs migrations, tries to reach the desktop app, and tries to unlock. So every command pays for all of it. A TODO in the code says the unlock attempt should ideally run only for commands that need it.
- **Commands are plain classes.** Example: `bw get item` creates a `GetCommand`, passes it the services it needs from the container, and calls `run()`.
- **Vault items come from disk, not the server.** `get item` and `list items` read what the last `bw sync` stored. Some other subcommands call the server directly: organization members, organization collections and attachments. `get exposed` calls the Have I Been Pwned password API instead.
- **Standard output is for results.** Objects and lists print as JSON, and messages and single strings print as plain text, so scripts can read them. That is why the SDK's log level is set to errors only in the CLI.

**Where the CLI keeps things.** One file, `data.json`, in a per-user folder (for example `~/Library/Application Support/Bitwarden CLI` on macOS, or the folder named by `BITWARDENCLI_APPDATA_DIR`). Because two `bw` processes may run at once, every read and write takes a lock file first, retrying up to 50 times. "Memory" state lasts for one process, which is one command.

```stepper figure=figures/2-4-cli-session.svg title="How a CLI session survives from one process to the next"
code: p1 apps/cli/src/key-management/commands/unlock.command.ts
code: data apps/cli/src/platform/services/lowdb-storage.service.ts | data.json with file locking
code: e-write apps/cli/src/platform/services/node-env-secure-storage.service.ts | encrypts with the session key
code: p2 apps/cli/src/base-program.ts | exitIfLocked

# The user runs bw unlock
parts: shell p1
key: A new process starts, builds every service, and asks for the master password.

Example: the user types `bw unlock` and then their master password.

# The process makes a random session key
parts: p1
key: Before unlocking, the command asks the SDK for a fresh random key and puts it in its own environment as `BW_SESSION`.
changed: A session key exists, only in this process.

# Unlocking leaves the user key on disk, wrapped
parts: p1 e-write data
key: On the CLI, every unlock also saves the user key for later. The CLI's secure storage encrypts it with the session key and writes it into `data.json`.
changed: `data.json` holds an entry whose name starts with `__PROTECTED__`.

The user key is the key that decrypts the vault. The unlock library (`libs/unlock`) always saves it when the client is the CLI. It checks the client type, not the timeout; a comment there says the CLI "has fixed Never vault timeout".

# The process prints the session key and exits
parts: p1 e-print shell
key: The command prints the session key with a ready-made `export BW_SESSION=...` line. Then the process ends and its memory is gone.
changed: The session key now exists only where the user put it.

# The next command starts with the key in its environment
parts: shell e-env p2
key: The user runs `bw get item <id>`. A new process starts from nothing and finds `BW_SESSION` in its environment, or gets it from `--session`.

# It reads the wrapped user key and unlocks
parts: data e-read p2
key: The process reads the `__PROTECTED__` entry, decrypts it with the session key, and has the user key again.
changed: This process is unlocked.

This is tried twice: once in `init()`, and again just before the command runs, because `--session` is only known after the arguments are parsed.

# It decrypts the item and prints it
parts: data e-read p2
key: The item comes from `data.json`, is decrypted in this process, and is printed as JSON. The process exits.
```

- **Without the session key the file is useless.** The user key on disk is encrypted with a key that exists only in the shell.
- **`bw lock` and closing the shell end the session** in different ways: one removes the stored key, the other loses the session key. INFERENCE for the second.

<!-- chapter: bw serve and the desktop link -->

**`bw serve` turns the CLI into a local web server.** It listens on `localhost:8087` by default. The open-source build exposes 17 routes that call the same command classes, and the commercial build adds 38 more for device approval and Secrets Manager. Example: `GET /object/item/<id>` runs the same `GetCommand`. It is one long-lived process, so memory state lasts as long as the server.

- **Cross-origin requests from web pages are refused.** Any request that carries an `Origin` header gets a 403. The `Host` header must also be one of `localhost`, `127.0.0.1`, `[::1]` or the bound host name, with the port (the port may be left out on 80 and 443). `--disable-origin-protection` turns off both checks, and `--hostname all` turns off the host check.

**The link to the desktop app.** During `init()`, the CLI looks for the desktop app's `desktop_proxy` program, starts it with `--client=cli`, and sends a "discover" request over SDK IPC. A failure is only logged. When it works, `bw unlock` with no password asks the desktop app for the user key behind the desktop's biometric prompt. [Chapter 3](2-3-desktop.md) follows that path hop by hop.

- **The desktop app must be 2026.9.0 or newer** and have biometric unlock on for the same account, per the CLI's README.
- **`BITWARDEN_DESKTOP_PROXY_PATH`** overrides where the CLI looks for the proxy.

**How it is packaged.** Webpack bundles it for Node, and a tool called `pkg` turns the bundle into one executable per OS. It is also published to npm as `@bitwarden/cli` (the package name and the publish workflow's job say so; the publishing steps are in a workflow outside this repository). Both licences are built for every OS.

<!-- chapter: Where is what -->

On GitHub: [`web/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/) and [`cli/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/).

```filetree
. apps/web/
.   src/main.ts -- starts Angular
.   src/app/app.module.ts -- the open-source root module
.   src/app/core/core.module.ts -- the web vault's own providers, including storage
.   src/app/core/init.service.ts -- the start-up order
.   src/app/oss-routing.module.ts -- every open-source route
.   src/app/platform/ -- owned by Platform
.     web-storage-service.provider.ts -- the disk-local rule
.     web-environment.service.ts -- which server, from the page's address
.     web-migration-runner.ts -- migrations for both browser stores
.     web-sdk-load.service.ts -- loads the SDK's WebAssembly
.     ipc/web-ipc.service.ts -- SDK IPC through postMessage
.   src/connectors/ -- the connector pages, with a README
.   webpack.base.js -- every entry, the dev server and its proxy
.   config/ -- per-environment settings baked in at build time
. bitwarden_license/
.   bit-web/src/app/app.module.ts -- the commercial root module
.   bit-web/webpack.config.js -- the commercial build and the SDK alias
.   bit-cli/src/ -- the commercial CLI's additions
. apps/cli/
.   src/bw.ts -- the entry
.   src/service-container/service-container.ts -- every service, the data folder, init()
.   src/program.ts -- login, unlock, sync and other top-level commands
.   src/vault.program.ts -- list, get, create, edit, delete
.   src/commands/get.command.ts -- a typical command class
.   src/base-program.ts -- output formats and the locked check
.   src/commands/serve.command.ts -- the local web server
.   src/oss-serve-configurator.ts -- its routes
.   src/platform/ -- owned by Platform
.     services/lowdb-storage.service.ts -- data.json with locking
.     services/node-env-secure-storage.service.ts -- BW_SESSION encryption
.     services/cli-ipc.service.ts -- SDK IPC for the CLI
.     services/cli-desktop-ipc.transport.ts -- starts desktop_proxy and frames messages
. libs/state/src/core/state-definitions.ts -- where web: "disk-local" and web: "memory" are set
```

<!-- chapter: Docs versus code -->

- **The clients overview describes `bitwarden_license` as the licensed web vault.** [It says](https://contributing.bitwarden.com/architecture/clients/) the folder is the licensed version of the web vault. At this commit the folder has eight packages, including commercial CLI and extension builds.
- **The overview calls the `node` library deprecated.** The CLI still imports it.
- **The IPC deep dive does not mention the CLI.** [It says](https://contributing.bitwarden.com/architecture/deep-dives/ipc) IPC is available in the extension's background and the web vault, and that it will be in all TypeScript clients when fully rolled out. It does not name the CLI. At this commit the CLI has its own IPC service that talks to the desktop app.
- **"Disk means session storage on web" is documented in the code repository**, in the README of `libs/state`, not in the contributing docs. It matches the code.
- **A comment in `init()` mentions a flag that is no longer read there.** It says reading the flag needs migrated storage. The flag check it refers to was added in [#23333](https://github.com/bitwarden/clients/pull/23333) and removed from that method in [#24587](https://github.com/bitwarden/clients/pull/24587); the comment remains.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, contributing-docs `07fbe909cc`, both dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was built or run.** What a user sees after a refresh or a closed tab is reasoned from where each piece of state is kept.
- **Whether the two feature flags for the web-to-extension IPC are on for anyone in production.** Only the defaults in the client code were read.
- **How the self-hosted web image is served**, and the security headers a production server sends.
- **How `pkg` packs the SDK's WebAssembly file into the single executable.**
- **Whether `bw serve` unlocks again per request.**
- **Whether the npm package is built from the open-source or the commercial bundle.** That is decided in a workflow outside these repositories.
