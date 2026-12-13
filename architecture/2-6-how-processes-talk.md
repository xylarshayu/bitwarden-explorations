---
title: How the processes talk to each other
objective: The clients have two message systems under three sets of names. This page says which one carries what, who can address whom, and whether the link between the browser extension, the CLI and the desktop app is a link between equals.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.6. [Back to the map of the clients](2-0-clients-map.md).

Two words first. A **context** is one JavaScript runtime: the extension's background, one popup, one browser tab, the desktop app's main process, its renderer (the window), or one run of the CLI. **SDK IPC** is the newer of the two message systems: it is written in Rust in the SDK crate `bitwarden-ipc` and each context reaches it through a TypeScript class called `IpcService`.

- **Inside one app there is a hub.** In the browser extension the hub is the background. In the desktop app the hub is the main process. A popup can address only its own background. A web vault tab can address only the extension's background, through a content script, and nothing else.
- **Between apps, everything goes through the desktop app.** The extension and the CLI each start a small helper program, `desktop_proxy`, which connects to a socket that the desktop main process listens on. So the picture is hub and spoke twice over: a hub per app, and the desktop app as the hub between apps.
- **The extension and the CLI cannot reach each other.** The desktop main process forwards a message only when it is addressed to the desktop itself. Anything else is dropped.
- **The link to the desktop is not a link between equals when it is opened, and is one afterwards.** The extension or CLI always dials and the desktop only listens. Once connected, either side can send. What each side may ask of the other depends on the feature.
- **SDK IPC carries five things today and no vault data.** It carries a version check, biometric unlock, shared unlock, Flight Recorder log lines, and autotype requests from the desktop window to desktop main (behind a flag, and only one of the three autotype requests does anything yet). Vault items on a screen never travel over it ([page 2.7](2-7-where-a-screen-gets-its-data.md)).

```stepper figure=figures/2-6-topology.svg title="Who can address whom over SDK IPC"
code: popup apps/browser/src/platform/ipc/ipc-foreground.service.ts | IpcForegroundService
code: e-popup apps/browser/src/platform/ipc/transports/browser-foreground-ipc.transport.ts | the background's side of the port
code: web apps/web/src/app/platform/ipc/web-ipc.service.ts | WebIpcService
code: content apps/browser/src/platform/ipc/content/ipc-content-script.ts | the relay
code: e-content apps/browser/src/platform/ipc/transports/web-ipc.transport.ts | checks the sender, stamps the source
code: background apps/browser/src/platform/ipc/ipc-background.service.ts | IpcBackgroundService, routes by destination
code: e-native apps/browser/src/platform/ipc/transports/desktop-ipc.transport.ts | connectNative, retry, discover
code: proxy apps/desktop/desktop_native/proxy/src/main.rs | the helper program
code: e-socket apps/desktop/src/main/native-messaging.main.ts | the socket server
code: main apps/desktop/src/platform/services/ipc.main.service.ts | IpcMainService, the relay
code: renderer apps/desktop/src/platform/services/ipc-renderer.service.ts | IpcRendererService
code: cli apps/cli/src/platform/services/cli-ipc.service.ts | CliIpcService
code: e-cli apps/cli/src/platform/services/cli-desktop-ipc.transport.ts | spawns the proxy, frames messages

# A popup can address only the background
parts: popup e-popup background
key: Inside the extension the background is the hub: a popup has exactly one peer.
changed: The popup opens a long-lived port named `ipc-foreground-port`.
changed: The background gives that port a number and knows the popup as `BrowserForeground { id }`.

The popup, a popped-out window and the sidebar all behave the same way here. Each one opens a port to the background when it starts. The popup's transport refuses to send to any destination other than `BrowserBackground`.

When a Manifest V3 service worker restarts it loses every port, so it sends a wake message (`ipcForegroundWake`) and the open pages connect again.

# A web vault tab reaches the background through a relay
parts: web e-web content e-content background
key: A web page cannot call the extension directly, so a content script passes messages across, and the background decides who the sender is.
changed: The background knows the tab as `Web { tab_id, document_id }` plus its origin.

The web vault calls `window.postMessage` to its own origin. A content script that the extension placed in the page copies three fields (`destination`, `payload`, `topic`) into a new object and forwards it with `chrome.runtime.sendMessage`. The background accepts it only from a real tab, only when addressed to `BrowserBackground`, and stamps the source itself.

This path exists only on Manifest V3 builds, only when the feature flag `content-script-ipc-channel-framework` is on (its default in the code is off), and never on Firefox.

# The extension dials the desktop app
parts: background e-native proxy
key: The browser always opens the connection. The desktop app has no way to start one.
changed: The browser starts one `desktop_proxy` process for this extension.

The background calls `chrome.runtime.connectNative("com.8bit.bitwarden")`. The browser looks up a small manifest file that the desktop app wrote to disk, starts the program it names, and talks to it over standard input and output. Browsers call this native messaging. The program is `desktop_proxy`, a small Rust binary shipped inside the desktop app.

The extension needs the optional `nativeMessaging` permission for this. It retries every 10 seconds. Safari builds do not use this link at all: they talk to their own Swift app instead.

# The proxy connects to a socket that desktop main listens on
parts: proxy e-socket main
key: The proxy does almost nothing: it tells the desktop what started it (an extension, or the CLI), then copies bytes between the browser and the desktop.
changed: Desktop main gives the connection a client number and knows the extension as `BrowserBackground { id: { Id: n } }`.

When the proxy reaches the desktop it sends `{ "command": "connected" }` back to the extension. The extension then sends a version check (called discover) to the desktop renderer, and waits up to 5 seconds for each of the two. If `connected` does not come, it closes the port and retries later. If discover fails, it only logs the failure and keeps the connection.

# Desktop main relays to the renderer, which answers
parts: main e-renderer renderer
key: Main is the switchboard of the desktop side. The window (the renderer) is where requests are answered.
changed: A message for `DesktopRenderer` is passed on with a note of who really sent it.

For SDK IPC, main routes on the address alone. A message for `DesktopRenderer` is forwarded on the Electron channel `ipc.onMessage` together with the original sender. A message for `DesktopMain` is handled in main. The renderer sends its replies back through main the same way.

Separately, main copies every socket message to an older Electron channel, `nativeMessaging`. The renderer's listener there ignores SDK IPC messages and handles only the old DuckDuckGo protocol.

# The CLI dials the same socket
parts: cli e-cli proxy e-socket main
key: A CLI run is one more client of the desktop app, built the same way as the extension's link.
changed: The CLI starts its own `desktop_proxy --client=cli`.
changed: Desktop main knows this run as `Cli { id: { Id: n } }`.

The CLI connects at the start of every command. It starts the proxy and sends discover to the desktop window, checking for desktop version 2026.9.0 or newer. If the desktop app is missing or older, the CLI logs that and carries on. Biometric unlock is the only feature that uses the connection today.

# Main drops everything else
parts: drop main
key: The desktop app is the centre of a star. The extension and the CLI are spokes that cannot see each other.

A message that arrives from the socket addressed to anything other than `DesktopMain` or `DesktopRenderer` is thrown away. So the CLI cannot reach the extension through the desktop, and a web tab cannot reach the desktop at all at this level: it can address only the extension's background.
```

Arrows in the figure point from the side that opens the connection. Once a connection is open, messages go both ways along it. Browser differences: Firefox has everything except the web tab path. Safari has neither the web tab path nor the desktop link.

<!-- chapter: Two systems, three sets of names -->

The code has three sets of names for sending a message and two systems behind them. All three sets of names are in use at this commit. They are easy to confuse because the two older sets are one system.

| | What the code calls it | What it is | Gets a reply? | Addressed? | Encrypted? |
|---|---|---|---|---|---|
| **Oldest** | `MessagingService`, `BroadcasterService` | Only names now. `MessagingService` is a one-line alias for `MessageSender`. `BroadcasterService` is a deprecated wrapper over `MessageListener`. | No | No | No |
| **Current, inside one app** | `MessageSender`, `MessageListener`, `CommandDefinition` in `libs/messaging` | A broadcast of `{ command, ...payload }` to every context of the same app | No | No | No |
| **Newest, also between apps** | `IpcService` in TypeScript, `bitwarden-ipc` in the SDK | A message to one named endpoint, with request and reply built in | Yes | Yes | Yes (see the warning below) |

```callout tone=warning title="Do not draw two systems where there is one"
`messagingService.send("lockVault")` and `messageSender.send("lockVault")` are calls on the same class. The file [`messaging.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/abstractions/messaging.service.ts) is three lines long: two comment lines and one statement, `export { MessageSender as MessagingService } from "@bitwarden/messaging";`.
```

There is also a fourth thing that is not one of these systems: plain request and reply using the platform's own API. Many features use it, because the broadcast system cannot return an answer.

- **In the extension, request and reply is `chrome.runtime.sendMessage` with a `sendResponse` callback.** The background's handler is in [`runtime.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/runtime.background.ts). The popup's vault list arrives this way ([page 2.7](2-7-where-a-screen-gets-its-data.md)).
- **In the extension, long-lived ports carry storage reads.** A popup reads some in-memory state from the background over a port named `session` ([page 2.5](2-5-state-and-storage.md)).
- **In the desktop app, request and reply is `ipcRenderer.invoke` answered by `ipcMain.handle`.** Storage, clipboard, biometrics, the keychain and about three dozen other channels work this way ([page 2.3](2-3-desktop.md)).

<!-- chapter: Broadcast inside one app -->

**What it does.** `MessageSender.send(command, payload)` tells every context of the same app that something happened. It returns nothing. Listeners subscribe to a stream and filter by command name.

```code lang=ts file=libs/messaging/src (example written for this page, not a quote from the code)
// A message is its command name plus whatever fields the payload has.
type Message<T> = { command: string } & T;

// A CommandDefinition is only a name with a type attached, so send() can type-check the payload.
const LOCK_VAULT = new CommandDefinition<{ userId: string }>("lockVault");

messageSender.send(LOCK_VAULT, { userId });
messageListener.messages$(LOCK_VAULT).subscribe((msg) => { /* msg.userId */ });
```

The code above is not an excerpt. It was written for this page to show the shape. `LOCK_VAULT` does not exist in the code. The names `Message`, `CommandDefinition`, `MessageSender.send` and `MessageListener.messages$` are real, and the real `Message` type is `{ command: string } & T` as shown, with `T` constrained to a record.

How far a send travels depends on how each app wires the sender:

| Context | Where a send goes | Where the wiring is |
|---|---|---|
| Extension background | Its own listeners, plus every open extension page through `chrome.runtime.sendMessage` | [`main.background.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/background/main.background.ts) |
| Popup and other extension pages | Its own listeners, plus the background and other open pages | [`services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/popup/services/services.module.ts) |
| Desktop renderer | Its own listeners, plus main, on the Electron channel `messagingService` | [`services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/app/services/services.module.ts) |
| Desktop main | The renderer, plus main's own switch statement in [`messaging.main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main/messaging.main.ts) | [`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts) |
| Web vault | The same tab only | [`jslib-services.module.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/angular/src/services/jslib-services.module.ts) |
| CLI | Nowhere. The CLI is given `MessageSender.EMPTY`. | [`service-container.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts) |

Things worth knowing before touching it:

- **A broadcast never crosses from one app to another.** It stops at the edge of the extension or the edge of the desktop app.
- **A message that came from another context is tagged as external.** `isExternalMessage(msg)` reads the tag. The tag exists so that security-sensitive handlers can recognise a message that came in from another context. The code comment adds that a missing tag is not proof that a message is local.
- **The extension background has a second, private sender.** `IntraprocessMessageSender` reaches only listeners in the background itself, and only code that holds the object can publish on it. Some background handlers (for example in `runtime.background.ts` and `notification.background.ts`) use it for sensitive follow-up commands, so that another context cannot send the same command.
- **The big receivers are switch statements.** The desktop app's root component subscribes once and switches over about four dozen command names. The class comment on `MessageListener` says to prefer state (an observable from a service) over a message where possible, and [ADR 0003](https://contributing.bitwarden.com/architecture/adr/observable-data-services) explains why.

<!-- chapter: SDK IPC -->

**What it does.** SDK IPC sends a message to one named endpoint and can wait for the reply. It can also send one payload to every member of a group (all open extension pages, or all connected browsers), though no feature uses that yet. The framing, the encryption and the matching of replies to requests are Rust code in the SDK. TypeScript supplies only the pipe.

**An endpoint is an address for one context.** In TypeScript terms:

```code lang=ts file=sdk-internal/crates/bitwarden-ipc/src/endpoint.rs (the Rust enum written out as a TypeScript type for this page, not a quote)
type HostId = "Own" | { Id: number };

type Endpoint =
  | { Web: { tab_id: number; document_id: string } }   // one document in one tab
  | { BrowserForeground: { id: number } }              // a popup, sidebar or extension page
  | { BrowserBackground: { id: HostId } }              // the extension's background
  | { Cli: { id: HostId } }                            // one run of the CLI
  | "DesktopRenderer"                                  // the desktop window
  | "DesktopMain";                                     // the desktop main process
```

- **`"Own"` means "the one I belong to".** A popup or web tab writes `BrowserBackground { id: "Own" }` because it has exactly one background.
- **`{ Id: n }` is a number the desktop app assigns.** The desktop can have several browsers and several CLI runs connected at once, and tells them apart by the number of the socket connection.
- **The Rust comments sort endpoints into three groups.** "Host endpoints" are "connection hubs" (`BrowserBackground`, `Cli`), "leaf endpoints" are "addressed by transport-assigned IDs" (`Web`, `BrowserForeground`), and "singleton endpoints" exist once (`DesktopMain`, `DesktopRenderer`). This grouping is about how an endpoint is addressed, not about who relays. At this commit no endpoint is reached through a CLI, and the relay between apps is desktop main, which the grouping lists as a singleton.

**What TypeScript supplies and what Rust does.**

| TypeScript (one small class per context) | Rust (`bitwarden-ipc`, the same in every context) |
|---|---|
| A `send(message)` function that picks the platform pipe from `message.destination` | Encrypts the payload before `send` is called |
| A call to `receive(...)` when bytes arrive, **with the source filled in** | Decrypts, and splits payloads larger than about 64 KiB into pieces and puts them back together. Nothing larger than 5 MiB can be sent. |
| Nothing else | Request and reply: each request gets its own reply topic, and a reply is accepted only from the endpoint the request went to |

```figure src=figures/2-6-envelope.svg title="What is on the wire"
An SDK IPC message is an encrypted payload inside a small plain header, inside a JSON wrapper, inside whatever pipe the platform offers. Relays read the header and never the payload.
```

```callout tone=risk title="The encryption does not prove who is on the other end"
The payload is encrypted with a Noise NN handshake (`Noise_NN_P256_AESGCM_SHA256`). NN means neither side proves its identity. The SDK's own comments say that "NN does not provide any sort of authentication" and that "active MITM attacks are not protected against". Two facts make this matter. First, the user key (the key that unlocks a vault) crosses this channel in biometric unlock replies and in shared unlock messages. Second, the source of a message is written by the TypeScript transport that received it, so the checks in those transports are part of the security boundary. FACT for the quotes and the two flows. Whether this is acceptable is a design question this page does not judge.
```

Each context has its own small `IpcService` subclass. All of them wait for the SDK to load, then build an `IpcClient` with in-memory sessions.

| Context | Class | Known to others as | Can send to |
|---|---|---|---|
| Extension background | `IpcBackgroundService` | `BrowserBackground` | Web tabs, popups, `DesktopMain`, `DesktopRenderer` |
| Popup, popped-out window, sidebar | `IpcForegroundService` | `BrowserForeground { id }` | `BrowserBackground` only |
| Web vault tab | `WebIpcService` | `Web { tab_id, document_id }` | `BrowserBackground` only |
| Desktop main | `IpcMainService` | `DesktopMain` | `DesktopRenderer`, each connected browser, each connected CLI |
| Desktop renderer | `IpcRendererService` | `DesktopRenderer` | `DesktopMain`, and browsers and CLIs through main |
| CLI | `CliIpcService` | `Cli { id }` | `DesktopMain`, `DesktopRenderer` only |

<!-- chapter: The link between apps -->

**Is the link between the extension and the desktop app a link between equals?** It depends on the layer, and the answer has three parts.

| Layer | Equal? | Why |
|---|---|---|
| **Opening the connection** | No | The extension or CLI dials. The desktop app only listens. If the desktop app starts second, it waits for the extension's next retry (every 10 seconds). |
| **Encryption** | Yes | Whichever side sends first starts the handshake. Neither side is special. |
| **What each side may ask** | Depends on the feature | Biometric unlock is one-way: the extension or CLI asks, the desktop renderer answers. Shared unlock is two-way by design: the SDK's doc comment says there is "no authoritative participant". |

**How the desktop side routes.** This is the heart of desktop main's relay, taken from `IpcMainService`:

```code lang=ts file=apps/desktop/src/platform/services/ipc.main.service.ts hl=2,11
// Forward to renderer process
if (ipcMessage.message.destination === "DesktopRenderer") {
  this.windowMain.win?.webContents.send("ipc.onMessage", {
    type: "forwarded-bitwarden-ipc-message",
    message: ipcMessage.message,
    originalSource: this.sourceFor(nativeMessage.clientId),
  } satisfies ForwardedIpcMessage);
  return;
}

if (ipcMessage.message.destination !== "DesktopMain") {
  return;
}
```

- **Line 2 is the relay.** A message for the renderer is handed on unchanged, with the real sender attached as `originalSource`.
- **Line 11 is the drop.** Nothing addressed elsewhere gets through, which is why the extension and the CLI cannot talk to each other.
- **`sourceFor` decides who the sender is.** It returns `Cli { id }` if the proxy announced itself with `--client=cli`, and `BrowserBackground { id }` otherwise.

**The web vault reaches the desktop app only one hop at a time.** No message travels from a web tab to the desktop. Shared unlock still links all three, because each app passes on what it learns: the SDK's doc comment draws the chain as two lines, Web Client syncs to Browser Extension which syncs to Desktop App, and CLI Client syncs to Desktop App. FACT for the comment. At this commit the CLI never starts a shared unlock peer, so the CLI line of that diagram is not wired up in the clients.

**Other things that share the desktop socket.** The DuckDuckGo browser can connect to the same socket with an older encrypted protocol of its own. It is marked deprecated in the code. The older Bitwarden protocol for biometrics between extension and desktop was deleted on 24 Nov 2026 (commit `8187d5f270`), so native messaging from a current extension carries SDK IPC only.

<!-- chapter: What rides on SDK IPC today -->

| Feature | Who asks | Who answers | Gate |
|---|---|---|---|
| **Discover** (a version check) | Extension on connect; CLI at the start of every command | Extension background, popup, web, desktop main, desktop renderer. The CLI answers nothing. | None |
| **Biometric unlock** | Extension background (not Safari), CLI | Desktop renderer. The reply carries the user key. | None. The old flag was removed with the old protocol. |
| **Shared unlock** (unlock one app, the others follow) | Extension background, web vault, desktop renderer | The extension talks to the web vault and to the desktop app. The web vault and the desktop app each talk only to the extension. | Flag `innovation-sprint-shared-unlock-part-2`, default off. Sharing with the desktop app also needs a setting in the extension that is off by default (a state migration turns it on for accounts that already had biometric unlock enabled), and sharing can be disabled for an account. The peer always starts; with the flag off it shares with nobody. |
| **Flight Recorder log lines** | Popup to its background; desktop renderer to main | Extension background, desktop main (they collect) | Collecting has no gate. Forwarding needs flag `pm-30935-flight-recorder-ts-logging`, default off. See [page 2.10](2-10-logging-and-flight-recorder.md). |
| **Autotype** (Windows) | Desktop renderer, when the user opens the menu to add a website or app to a login | Desktop main lists the running apps. Its two other handlers are stubs. | Flag `windows-desktop-autotype-ga` on and `windows-desktop-autotype` off. Both default to off. |

"Default off" means the default written in the client code. The server can turn a flag on for some or all users ([page 2.8](2-8-config-and-feature-flags.md)). What production serves was not checked.

**The direction of travel is one way.** Over the last three months the commit history shows each cross-app feature moving onto SDK IPC and the older protocol behind it being deleted: CLI biometrics (21 Sep), the popup transport (29 Oct), removal of the old biometrics protocol (24 Nov), Flight Recorder forwarding (8 Dec), the first autotype request (10 Dec). INFERENCE from those commits: new cross-context features are expected to use SDK IPC, and the broadcast system is kept for "something happened" signals inside one app.

<!-- chapter: Where is what -->

On GitHub: [`apps/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/apps) and [`libs/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs) in `clients`, [`messaging/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/messaging/), [`ipc/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/ipc/), and the SDK crate [`bitwarden-ipc/`](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-ipc/).

```filetree
. clients/libs/messaging/src/ -- the broadcast system: MessageSender, MessageListener, CommandDefinition, the external tag
. clients/libs/common/src/platform/
.   abstractions/messaging.service.ts -- the one-line alias that makes MessagingService the same as MessageSender
.   services/default-broadcaster.service.ts -- the deprecated BroadcasterService
.   ipc/ipc.service.ts -- base class every context's IpcService extends
.   ipc/ipc-message.ts -- the JSON wrapper types, and the function that rebuilds a message from a web page
. clients/apps/browser/src/
.   background/runtime.background.ts -- the background's command switch, and plain request and reply
.   platform/messaging/chrome-message.sender.ts -- broadcast across extension contexts
.   platform/ipc/ipc-background.service.ts -- the extension hub: picks a transport by destination
.   platform/ipc/transports/ -- one file per neighbour: web tab, popup, desktop
.   platform/ipc/content/ipc-content-script.ts -- the relay placed in web pages
.   platform/ipc/ipc-content-script-manager.service.ts -- registers that relay, behind the flag
. clients/apps/web/src/app/platform/ipc/web-ipc.service.ts -- the web vault's end
. clients/apps/desktop/src/
.   platform/preload.ts -- the platform part of the renderer's `ipc` bridge to main (other teams have their own preload files, combined in src/preload.base.ts)
.   platform/services/ipc.main.service.ts -- the relay between the renderer and outside clients
.   platform/services/ipc-renderer.service.ts -- the renderer's end
.   main/native-messaging.main.ts -- the socket server that desktop_proxy connects to
.   main/messaging.main.ts -- main's switch over broadcast commands
. clients/apps/desktop/desktop_native/proxy/src/main.rs -- desktop_proxy
. clients/apps/cli/src/platform/services/ -- cli-ipc.service.ts and cli-desktop-ipc.transport.ts
. sdk-internal/crates/bitwarden-ipc/src/
.   endpoint.rs -- the address model
.   ipc_client.rs -- receive loop: decrypt, reassemble, hand to a handler or a subscriber
.   crypto_provider/noise/ -- the encryption
.   wasm/ -- what TypeScript imports: IpcClient, IpcCommunicationBackend, discover
. sdk-internal/crates/bitwarden-shared-unlock/src/lib.rs -- the shared unlock protocol and its doc comment
```

<!-- chapter: Docs versus code -->

The main document on this subject is the [IPC deep dive](https://contributing.bitwarden.com/architecture/deep-dives/ipc) in contributing-docs ([`ipc.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/deep-dives/ipc.md)). Its text dates from August 2025; its diagrams were redrawn in July 2026 without changing what they show, and the code has moved on. A getting-started page on the native messaging test runner covers only the DuckDuckGo protocol.

| The doc says | The code at this commit |
|---|---|
| The diagram shows `NoEncryptionCryptoProvider` | Every context uses the Noise provider. The no-encryption one is compiled only for tests (or with the `test-support` feature). |
| IPC is available in the extension background and the web vault | It is also wired in the popup, desktop main, desktop renderer and the CLI |
| Messages are "protected from eavesdropping or tampering" | True against someone who only listens. The SDK's own comments say an active attacker in the middle is not covered. |
| One reserved reply topic, `RpcResponseMessage` | One reply topic per request, `RpcResponseMessage:<request id>`, and the reply must come from the endpoint the request went to |
| A destination is "an enum", with no list of its variants, and nothing on relaying through desktop main, discover, or splitting large messages | The six endpoint variants, the relay, discover and splitting all exist |

One more: the autofill deep dive tells content script authors to use `BrowserMessagingService`. No class of that name exists in the clients.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything on this page is FACT (read in the code at those commits) unless it is marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Feature flag values in production.** Only the defaults in the client code were read.
- **How Chrome and Firefox deliver `runtime.sendMessage`.** The statement that a broadcast reaches every open extension page rests on the browsers' documented behaviour, not on a test.
- **The inside of `desktop_proxy` and of the socket server in Rust.** Only their role, the `connected` message and the announcement of what started the proxy were confirmed. [Chapter 3](2-3-desktop.md) covers the native code.
- **Safari's Swift bridge and the DuckDuckGo handler.**
- **Whether any handler other than shared unlock checks the origin of a web tab.** Shared unlock compares it with the user's vault URL. The discover handler answers any page. With the flag on, the relay content script is registered for every `https://` page.
