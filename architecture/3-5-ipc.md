---
title: 3.5 IPC, the crate that lets Bitwarden apps talk to each other
objective: Which Bitwarden processes can send messages to which, what the Rust crate bitwarden-ipc does and what it leaves to TypeScript, how one request travels from the browser extension to the desktop app, and what the encryption does and does not protect.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **IPC here means messages between Bitwarden's own processes on one machine. [FACT]** Examples: the browser extension asks the desktop app to do a fingerprint check; the extension popup sends its logs to the extension background.
- **The Rust crate `bitwarden-ipc` is the same code on every end. [FACT]** It encrypts, splits large messages, matches replies to requests and runs handlers. It does not move a single byte between processes. Moving bytes is TypeScript's job, one small class per app.
- **The shape is a tree, not one hub (the process others connect to) with spokes. [FACT]** Web tabs and the popup connect to the extension background. Extension backgrounds and CLI processes connect to the desktop main process. A hub does not pass messages between its spokes. The one exception is the desktop main process, which passes messages in both directions between the outside (extension, CLI) and its own window.
- **The two ends of a link are equal in the protocol and unequal in the plumbing. [FACT]** Either end can start the encryption handshake, send a request or register a handler. But only one end opens the connection, and the two ends use different kinds of address for each other.
- **The encryption stops a process that only listens. It does not stop one that sits in the middle and rewrites. [FACT]** The crate says so in its own comments. Who sent a message is a label written by the receiving side's TypeScript, not something the encryption proves.
- **No vault items travel this way today, but the user key does. [FACT]** It is in the biometric unlock reply and in shared-unlock messages. What travels: version checks, biometric unlock, shared unlock (behind a flag), logs for the Flight Recorder (Bitwarden's in-app diagnostic log, behind a flag), and the list of running apps for autotype (behind a flag).
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md).

<!-- chapter: 1. Who talks to whom -->

## The links that exist

An **endpoint** is one running copy of the SDK that can send and receive IPC messages. There are six kinds. Each has its own `IpcClient`, the object the Rust crate exposes to TypeScript.

Step through the figure. Each step adds one link and says who opens it.

```stepper figure=figures/3-5-topology.svg title="The IPC links between Bitwarden processes"
code: web [Clients] apps/web/src/app/platform/ipc/web-ipc.service.ts | WebIpcService
code: cs [Clients] apps/browser/src/platform/ipc/content/ipc-content-script.ts | the relay script the extension injects into every https page
code: popup [Clients] apps/browser/src/platform/ipc/ipc-foreground.service.ts | IpcForegroundService
code: bg [Clients] apps/browser/src/platform/ipc/ipc-background.service.ts | IpcBackgroundService
code: cli [Clients] apps/cli/src/platform/services/cli-ipc.service.ts | CliIpcService
code: proxy-ext [Clients] apps/desktop/desktop_native/proxy/src/main.rs | desktop_proxy
code: proxy-cli [Clients] apps/desktop/desktop_native/proxy/src/main.rs | desktop_proxy
code: main [Clients] apps/desktop/src/platform/services/ipc.main.service.ts | IpcMainService
code: renderer [Clients] apps/desktop/src/platform/services/ipc-renderer.service.ts | IpcRendererService
docs: bg [Docs] docs/architecture/deep-dives/ipc.md

# Six kinds of endpoint
parts: web popup bg cli main renderer
key: Every solid box runs the same Rust code. None of them is a server for the others in the protocol sense.

Each solid box loads the WASM SDK and creates one `IpcClient`. The second line in each box is the name the Rust crate uses for it.

The two tinted boxes are the ones other processes connect to: the extension background and the desktop main process.

Mobile apps are not here. The crate has no mobile binding.

# The popup connects to its background
parts: popup bg e-popup-bg
key: The popup opens a named browser port to the background. The background gives each open page a number and uses it as the address.

The popup, the sidebar and any other extension page call `chrome.runtime.connect` with the port name `ipc-foreground-port`.

The background numbers the ports as they arrive (`nextId++`). A page is then `BrowserForeground { id: 3 }`, for example. The page addresses the background as `BrowserBackground { id: Own }`: "my own background".

This link has no feature flag.

# A web vault tab connects through a content script
parts: web cs bg e-web-cs e-cs-bg
key: The web vault cannot call the extension directly. A small script the extension injects into every https page relays in both directions.

The web vault calls `window.postMessage`. The content script, running in the same tab, passes the message on with `chrome.runtime.sendMessage`. Replies come back with `chrome.tabs.sendMessage` and another `postMessage`.

The content script has no SDK. It copies messages. It rebuilds each message from the page from known fields first, so a page cannot attach extra properties.

The background builds the address of the tab from what the browser reports about the sender: tab id, document id and origin.

The extension registers this script on every https page (`https://*/*`), not only on the web vault, and re-injects it into https tabs that are already open ([`ipc-content-script-manager.service.ts lines 8 to 63`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/browser/src/platform/ipc/ipc-content-script-manager.service.ts#L8-L63)). Any https page can therefore send to the extension background. The background labels such a message `Web` with that page's origin ([`web-ipc.transport.ts lines 49 to 62`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/browser/src/platform/ipc/transports/web-ipc.transport.ts#L49-L62)). A handler that cares which page is asking must check that origin.

This link needs three things: a Manifest V3 extension, a browser other than Firefox (the Firefox background does not listen), and the feature flag `content-script-ipc-channel-framework`, which defaults to off.

# The extension starts a helper process to reach the desktop app
parts: bg proxy-ext main e-bg-proxy e-proxy-main
key: The extension opens the link. The browser starts desktop_proxy, and the proxy connects to a socket the desktop app is listening on.

The background calls `connectNative("com.8bit.bitwarden")`. The browser starts `desktop_proxy`, a small Rust program installed with the desktop app, and talks to it over standard input and output.

`desktop_proxy` connects to a local socket named `bw` (a Unix socket, or a named pipe on Windows). The desktop main process created that socket with `NativeIpcServer.listen("bw")`.

The desktop app never dials out. If it is not running, there is nothing to connect to.

The extension needs the `nativeMessaging` permission. The Safari extension does not use this link.

# The CLI does the same thing itself
parts: cli proxy-cli main e-cli-proxy e-proxy2-main
key: The CLI starts its own desktop_proxy with --client=cli. The desktop app sees one more client on the same socket.

No browser is involved, so the CLI spawns the proxy directly and speaks the same framing: a 4-byte length, then JSON, at most 1 MiB per frame.

The proxy announces what kind of client it carries. The desktop main process uses that to label messages as coming from `Cli { id: Id(n) }` or `BrowserBackground { id: Id(n) }`, where `n` is the number of the socket connection.

# Inside the desktop app, main and renderer are two endpoints
parts: main renderer e-main-renderer
key: The desktop main process and its window each have an IpcClient. They talk over Electron's own channel.

The renderer sends with `ipcRenderer.send("ipc.send")`. The main process sends with `webContents.send("ipc.onMessage")`.

There is one of each, so their addresses carry no number: `DesktopMain` and `DesktopRenderer`.

Example: autotype uses this link. The window asks the main process for the list of running apps (`AutotypeListRunningAppsRequest`), on Windows when the flag `windows-desktop-autotype-ga` is on and the older `windows-desktop-autotype` flag is off.

# The desktop main process relays to and from its window
parts: bg proxy-ext main renderer e-bg-proxy e-proxy-main e-main-renderer
key: Messages between the extension or CLI and DesktopRenderer pass through the main process in both directions, still encrypted. This is the only relay in the system.

When a message arrives from the socket and its destination is `DesktopRenderer`, the main process forwards it to the window and attaches `originalSource`, the label for who sent it.

The reverse works the same way. When the window sends to `BrowserBackground { id: Id(n) }` or `Cli { id: Id(n) }`, the main process wraps the message and sets `originalSource` to `DesktopRenderer`. The extension or CLI takes that field as the source.

What marks a relayed message is its envelope type, `forwarded-bitwarden-ipc-message`, which carries the `originalSource` field. A message the main process sends itself has the plain type `bitwarden-ipc-message`, and the receiver labels it `DesktopMain` ([`ipc.main.service.ts lines 111 to 170`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/desktop/src/platform/services/ipc.main.service.ts#L111-L170), [`ipc-message.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/ipc/ipc-message.ts#L3-L12)).

The main process cannot read the payload. The encryption session is between the extension background and the renderer. It can read the destination and the topic, which are not encrypted.

Biometric unlock uses this path today: the extension background and the CLI send their requests to `DesktopRenderer`.

# What is not connected
parts: web popup cli renderer
key: A hub does not forward between its spokes. If no arrow joins two boxes, they cannot exchange IPC messages.

- **A web tab cannot reach the desktop app.** The extension background does not relay.
- **The popup cannot reach the desktop app.** Same reason.
- **The CLI and the extension cannot reach each other.** The desktop main process relays only to and from its own window.
- **Two browser extensions cannot reach each other.** Same reason.

The crate has a place reserved for forwarding (`BroadcastResolution::Delegate`, "Reserved for hop-to-hop delivery"). It rejects it today.
```

## The direct answer: hub and spoke, or something else?

- **It is a tree with two levels of hub. [FACT]** The extension background is a hub for web tabs and extension pages. The desktop main process is a hub for extension backgrounds, CLI processes and its own window. An extension background is at once a hub (to its pages) and a spoke (of the desktop app).
- **A hub here is the end that many others connect to. It is not a router. [FACT]** The Rust crate has no routing and no forwarding. Every send names one destination, and the TypeScript class for that app either has a transport for that destination or throws "Destination not supported". The one forwarder is the desktop main process's TypeScript, which relays in both directions between the socket and its window, and marks each relayed message with the envelope type `forwarded-bitwarden-ipc-message`.
- **The link between two hubs is not a link between equals in the plumbing. [FACT]** The extension opens it; the desktop app waits. The extension addresses the desktop as `DesktopMain` or `DesktopRenderer`, with no number. The desktop addresses the extension as `BrowserBackground { id: Id(n) }`.
- **It is a link between equals in the protocol. [FACT]** Both ends run the same `IpcClient`. Either can start a handshake, register a handler, or send a request. Example: the desktop main process's backend can resolve a broadcast to every connected extension (`AllBrowserBackground`), though no feature broadcasts today.

<!-- chapter: 2. Endpoints: the address on every message -->

## What an address looks like

Every message carries a destination of type `Endpoint`. This is the definition, with the comments shortened.

```code lang=rust file=crates/bitwarden-ipc/src/endpoint.rs
@note line=1: `enum` in Rust is a tagged union. A value is exactly one of the variants below.
@note line=3: A variant with named fields. In TypeScript: `{ Web: { tab_id: number, document_id: string } }`.
@note line=5: `HostId` is `Own` or `Id(n)`. See the table below.
@note line=7: A variant with no fields. In TypeScript it is the string `"DesktopRenderer"`.
pub enum Endpoint {
    /// A web endpoint identified by a Chrome tab ID and a document ID.
    Web { tab_id: i32, document_id: String },
    BrowserForeground { id: i32 },
    BrowserBackground { id: HostId },
    Cli { id: HostId },
    DesktopRenderer,
    DesktopMain,
}
```

Full text: [`endpoint.rs lines 19 to 62`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/endpoint.rs#L19-L62).

| Endpoint | What it is | How it is addressed |
|---|---|---|
| `Web { tab_id, document_id }` | One web page in one tab, normally the web vault | By the browser's tab id. The document id changes on navigation, so a message for a page that has since navigated away is not delivered. |
| `BrowserForeground { id }` | One open extension page: popup, sidebar, or a full tab | By the port number the background assigned |
| `BrowserBackground { id }` | The extension's background (service worker) | `Own` from a page of that extension or a web tab. `Id(n)` from the desktop app, where `n` is the socket connection. |
| `Cli { id }` | One `bw` process | `Id(n)` from the desktop app |
| `DesktopRenderer` | The desktop app's window | No id. There is one. |
| `DesktopMain` | The desktop app's main process | No id. There is one. |

## What "connection hubs" means in that file

The comment above `Endpoint` sorts the six into three groups: "Host endpoints ... Connection hubs" (`BrowserBackground`, `Cli`), "Leaf endpoints" (`Web`, `BrowserForeground`) and "Singleton endpoints" (`DesktopMain`, `DesktopRenderer`).

- **The comment describes a role in the topology. [FACT]** It says "Endpoints are categorized by their role in the connection topology", and documents `HostId` as identifying "a host endpoint, one that manages connections for other endpoints" ([`endpoint.rs lines 1 to 27`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/endpoint.rs#L1-L27)).
- **In the apps today, the grouping tracks addressing more closely than traffic. [INFERENCE]** The two "host" variants are the two that carry a `HostId`, which allows both "mine" (`Own`) and "number n" (`Id(n)`). The role holds for the extension background and not for the CLI, as the next bullet shows.
- **The CLI is called a hub in the comment and is not one in the apps. [FACT]** `CliIpcService` accepts two destinations, `DesktopMain` and `DesktopRenderer`, and nothing connects to a CLI process.
- **The desktop main process is a hub in practice and the comment calls it a singleton. [FACT]** Both are true. "Singleton" says how it is addressed.
- **Nothing in the crate links one hub to another. [FACT]** The link between the extension background and the desktop app exists because the extension's TypeScript has a transport for it.

## Source: who a message came from

A received message also carries a `Source`. It has the same six variants. `Source::Web` adds one field, `origin`, the web origin of the page.

- **The sender does not state its own source. [FACT]** An outgoing message has three fields: `payload`, `destination`, `topic`. There is no "from".
- **The receiving side's TypeScript writes the source. [FACT]** Example: the extension background fills in `tab_id`, `document_id` and `origin` from the `sender` object the browser gives it. The desktop main process writes `BrowserBackground { id: Id(n) }` or `Cli { id: Id(n) }` from the socket connection number and the proxy's announcement.
- **So a source is as trustworthy as the transport that labelled it. [FACT]** The crate's own comment on `RpcRequestInfo` says how far it can be trusted "depends on that backend". Encryption does not prove it.
- **A handler that cares who is asking must check the source itself. [FACT]** The crate hands the source to every handler and does no filtering of its own.

<!-- chapter: 3. What the crate does and what TypeScript does -->

## The split

| Layer, top to bottom | What it does | Who writes it |
|---|---|---|
| Features | Biometrics, shared unlock, Flight Recorder: define request types and handlers | Feature crates, such as `bitwarden-shared-unlock` and `bitwarden-logging` |
| `discover`, `broadcast` | Ask a peer "are you there, and what version?"; send one message to a group | `bitwarden-ipc` |
| RPC | `request()` sends and waits for the reply. A registry maps request names to handlers. | `bitwarden-ipc` |
| Typed messages | Turn a Rust value into JSON bytes and a topic string, and back | `bitwarden-ipc` |
| Fragmentation | Split a payload too large for one encrypted message into pieces, and rebuild it. Up to 5 MiB. | `bitwarden-ipc` |
| `CryptoProvider` | Handshake, encrypt, decrypt. The one in use is Noise (a standard encrypted-channel protocol, chapter 5). | `bitwarden-ipc` (Key Management owns the `noise/` folder) |
| `SessionRepository` | Keep the encryption session for each peer | `bitwarden-ipc` (in memory in every app today) |
| `CommunicationBackend` | Actually deliver bytes to another process | **TypeScript**, one class per app |

The bottom row is an interface. The crate defines it and each app implements it.

```code lang=rust file=crates/bitwarden-ipc/src/traits/communication_backend.rs
@note line=1: A `trait` is an interface. `Send + Sync + 'static` are requirements on the implementing type: safe to share between threads and not borrowing short-lived data.
@note line=2: Associated types: each implementation picks its own error type and receiver type.
@note line=5: Deliver one message. `impl Future<...>` means "an async function".
@note line=10: Hand back a receiver that yields every incoming message.
pub trait CommunicationBackend: Send + Sync + 'static {
    type SendError: Debug + Send + Sync + 'static + IpcErrorKind;
    type Receiver: CommunicationBackendReceiver;

    fn send(
        &self,
        message: OutgoingMessage,
    ) -> impl std::future::Future<Output = Result<(), Self::SendError>> + Send + Sync;

    fn subscribe(&self) -> impl std::future::Future<Output = Self::Receiver> + Send + Sync;
}
```

The excerpt leaves out `resolve`, which answers "who is in this broadcast group right now?". Full text: [`communication_backend.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/traits/communication_backend.rs#L30-L76).

## The TypeScript half, in one example

For WASM, the crate ships a ready-made backend, `IpcCommunicationBackend`, that takes a JavaScript object with a `send` function. TypeScript pushes incoming messages into it with `receive`. This is the browser background's `send`, shortened:

```code lang=ts file=apps/browser/src/platform/ipc/ipc-background.service.ts
@note line=2: `Endpoint` variants with fields arrive as objects, so the check is `"Web" in destination`.
@note line=6: Variants without fields arrive as strings.
@note line=14: No transport for this destination: the send fails. Nothing is forwarded.
send: async (message: OutgoingMessage): Promise<void> => {
  if (typeof message.destination === "object" && "Web" in message.destination) {
    await this.webTransport.send(message);
    return;
  }
  if (message.destination === "DesktopMain" || message.destination === "DesktopRenderer") {
    await this.desktopTransport.send(message);
    return;
  }
  if (typeof message.destination === "object" && "BrowserForeground" in message.destination) {
    await this.foregroundTransport.send(message);
    return;
  }
  throw new Error("Destination not supported.");
},
```

Full text: [`ipc-background.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/browser/src/platform/ipc/ipc-background.service.ts#L37-L74). The real code also checks that each transport exists.

There are six of these classes in use, one per endpoint kind. All six create their client the same way:

```code lang=ts file=apps/desktop/src/platform/services/ipc.main.service.ts
await super.initWithClient(IpcClient.newWithSdkInMemorySessions(this.communicationBackend));

await ipcRegisterDiscoverHandler(this.client, {
  version: this.app.getVersion(),
});
```

- **`newWithSdkInMemorySessions` means Noise encryption with sessions kept in WASM memory. [FACT]** A process restart forgets every session.
- **A TypeScript class for storing sessions exists and is not used. [FACT]** `IpcSessionRepository` carries the comment "Currently not used. In-memory sessions are used instead."
- **Five of the six register the discover handler. [FACT]** The CLI does not: it only asks.

<!-- chapter: 4. One request, start to finish -->

## Defining a request

A request type is a struct plus four lines that name its reply type and its name on the wire. This is the built-in "discover" request.

```code lang=rust file=crates/bitwarden-ipc/src/discover/mod.rs
@note line=1: A struct with no fields. The request carries no data.
@note line=3: The reply.
@note line=7: `impl Trait for Type`: "DiscoverRequest is an RpcRequest".
@note line=8: An associated type. It ties the reply type to the request type, so `request()` returns the right type without a cast.
@note line=9: The string the receiver uses to find the handler.
@note line=16: The handler.
@note line=19: `_request` and `_info` start with an underscore because they are unused.
pub struct DiscoverRequest;

pub struct DiscoverResponse {
    pub version: String,
}

impl RpcRequest for DiscoverRequest {
    type Response = DiscoverResponse;
    const NAME: &str = "DiscoverRequest";
}

pub struct DiscoverHandler {
    response: DiscoverResponse,
}

impl RpcHandler for DiscoverHandler {
    type Request = DiscoverRequest;

    async fn handle(&self, _request: Self::Request, _info: RpcRequestInfo) -> DiscoverResponse {
        self.response.clone()
    }
}
```

Full text: [`discover/mod.rs lines 24 to 61`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/discover/mod.rs#L24-L61). The `#[derive(...)]` lines, doc comments and the `DiscoverHandler::new` constructor are left out.

Every other request follows this pattern. Example: `GetBiometricsStatusRequest` in the `bitwarden-shared-unlock` crate.

## What happens on the wire

Example: the extension background asks the desktop window for its version. The desktop main process is in the path as a relay.

```diagram title="One discover request from the extension to the desktop window"
sequenceDiagram
  participant A as Extension background
  participant M as Desktop main (relay)
  participant R as Desktop renderer
  A->>A: subscribe to topic RpcResponseMessage:uuid
  Note over A,R: No session with this peer yet, or the session is older than 300 s
  A->>M: HandshakeStart
  M->>R: forwarded, with originalSource
  R->>M: HandshakeFinish
  M->>A: forwarded
  Note over A,R: Both ends now hold the same keys
  A->>M: encrypted request, topic RpcRequestMessage
  M->>R: forwarded
  R->>R: look up handler by request_type, run it
  R->>M: encrypted reply, topic RpcResponseMessage:uuid
  M->>A: forwarded
  A->>A: source equals destination? then return the reply
```

- **The requester subscribes before it sends. [FACT]** Each request gets its own reply topic, `RpcResponseMessage:` plus a fresh UUID, so the reply cannot arrive before anyone is listening and two requests cannot take each other's reply.
- **All requests travel on one fixed topic, `RpcRequestMessage`. [FACT]** The receiver reads `request_type` from the payload and looks for a handler registered under that name. If there is none, the reply is the error `NoHandlerFound`.
- **A reply counts only if it comes from the endpoint the request went to. [FACT]** A message on the reply topic from anyone else is logged and skipped.

```code lang=rust file=crates/bitwarden-ipc/src/ipc_client_ext.rs
@note line=1: `loop` runs until a `break`. `break received` makes `received` the value of the whole loop.
@note line=4: `.await` waits. `?` returns early from the function on an error, such as cancellation.
@note line=7: The check. `source` is the label written by the receiving transport (chapter 2).
let received = loop {
    let received = response_subscription
        .receive(cancellation_token.clone())
        .await
        .map_err(|e| RequestError::Receive(e.into()))?;

    if received.source.to_endpoint() == destination {
        break received;
    }

    tracing::warn!(
        source = ?received.source,
        ?destination,
        "Ignoring RPC response from a source other than the request destination"
    );
};
```

Full text: [`request() in ipc_client_ext.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/ipc_client_ext.rs#L103-L176).

```callout tone=warning title="request() has no timeout of its own"
**A request waits until a reply arrives, the caller cancels, or the send or receive fails. [FACT]** The third argument is an optional cancellation token. Pass none and a lost message means a wait that never ends.

The callers set their own bound. Example: the CLI passes `AbortSignal.timeout(5_000)` to its discover call. The helper `wait_for_peer` retries discover with a 5-second limit per attempt and a 250 ms pause between attempts.
```

<!-- chapter: 5. Encryption between two endpoints -->

## What is used

The crypto provider in every app is Noise with the NN pattern. Noise is a published framework for building encrypted channels. "NN" means neither side has a long-term key: both make a fresh key pair for each handshake.

| Fact | Value | Where |
|---|---|---|
| Default cipher suite | `Noise_NN_P256_AESGCM_SHA256` | `noise/handshake.rs` |
| Handshake | Two messages: `HandshakeStart`, then `HandshakeFinish` | `noise/handshake.rs` |
| New handshake | On the next send after the session is 300 seconds old | `noise/crypto_provider.rs` |
| Handshake timeout | 2 seconds | `noise/crypto_provider.rs` |
| Largest encrypted message | 65,535 bytes including a 16-byte tag. Larger payloads are fragmented first. | `noise/mod.rs` |
| Largest payload | 5 MiB | `fragmentation/mod.rs` |

## What it protects and what it does not

The module comments state this plainly. From [`noise/mod.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/crypto_provider/noise/mod.rs#L1-L8): "Security is provided against passive attackers of both traffic and to some extent to subsequent key compromise, but active MITM attacks are not protected against." From [`noise/handshake.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/crypto_provider/noise/handshake.rs#L1-L6): "NN does not provide any sort of authentication ... a MITM with active tampering is possible and accepted."

| Question | Answer |
|---|---|
| Can a process that only reads the bytes in transit learn the payload? | No. It sees lengths, timing, the destination and the topic. **[FACT]** |
| Can a process in the middle that rewrites the handshake read everything? | Yes. It can run one handshake with each side. The design accepts this and relies on the transport to prevent it. **[FACT]** |
| Does the encryption prove who the other end is? | No. Neither side has an identity key. **[FACT]** |
| Is the topic encrypted? | No. Only the payload is. **[FACT]** |
| What if one side restarts? | It no longer has the session. It drops the frame it cannot decrypt and sends `CryptoInvalidated`. The other side does a new handshake on its next send. The dropped message is not sent again. **[FACT]** |

- **The first row matters for the desktop relay. [FACT]** The desktop main process forwards frames between the extension and the window. With Noise, it forwards ciphertext.
- **The second row is why the transports matter. [INFERENCE]** The links in chapter 1 are a browser port, the browser's native messaging, a per-user local socket, Electron's own channel and, for web tabs, `window.postMessage` inside the page. Any script running in that page can read and post those window messages, which makes the web link the most exposed one. The protection against a process in the middle is whatever those give.
- **Key Management owns this code, not Platform. [FACT]** CODEOWNERS assigns `crates/bitwarden-ipc/src/crypto_provider/noise/` to the Key Management team. The rest of the crate is Platform's.

<!-- chapter: 6. What travels over IPC today -->

## The messages

| What | Message | From, to | Gate |
|---|---|---|---|
| "Are you there, what version?" | `DiscoverRequest`, reply `DiscoverResponse { version }` | Extension background to `DesktopRenderer` and CLI to `DesktopRenderer`, on connect; popup to its background and desktop renderer to `DesktopMain`, through `wait_for_peer` before Flight Recorder forwarding starts | None for the first two; the Flight Recorder flag for the others |
| Biometric status, unlock, authenticate | `GetBiometricsStatusRequest`, `UnlockBiometricsRequest`, `AuthenticateBiometricsRequest` | Extension background and CLI to `DesktopRenderer` | None |
| Shared unlock: one app unlocking unlocks the others | `SharedUnlockSync` on topic `password-manager.shared-unlock.sync` | Web tab with its extension background; extension background with `DesktopRenderer` when the user allows sharing with desktop | Flag `innovation-sprint-shared-unlock-part-2`, default off |
| Flight Recorder log batches | `FlightRecorderBatch` on topic `platform.flight-recorder.batch`, and the request `ReadFlightRecorderRequest` | Popup to its background; desktop renderer to desktop main | Forwarding of TypeScript logs: flag `pm-30935-flight-recorder-ts-logging`, default off |
| Autotype | `AutotypeListRunningAppsRequest` (called today); `AutotypeSetEnabledRequest` and `AutotypeSetKeyboardShortcutRequest` (handlers only, no caller) | Desktop renderer to `DesktopMain`. Caller `DesktopAppPairingService` in the window; handlers registered by `MainDesktopAutotypeService` in the main process. | Windows desktop, flag `windows-desktop-autotype-ga` on and flag `windows-desktop-autotype` off; both default off |

All rows are **[FACT]** at the commits below. Shared unlock: topic and flag in `bitwarden-shared-unlock/src/message.rs` and `feature-flag.enum.ts`. Flight Recorder: topic in `bitwarden-logging/src/ipc.rs`, flag checked in `flight-recorder-forwarding.service.ts`. Autotype: [`bitwarden-autotype wasm.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-autotype/src/wasm.rs#L535-L577) and [`desktop-app-pairing.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/apps/desktop/src/autofill/services/desktop-app-pairing.service.ts#L48-L56). A fourth autotype request, `AutotypeGetCredentialsRequest`, goes the other way (main to `DesktopRenderer`); its reply would carry a vault item's username and password. Its handler registration, `registerAutotypeRenderHandlers`, and its caller, `autotypeRequestGetCredentials`, are not called anywhere in clients, so it is unused at this commit. Flight Recorder has its own page: [3.6 Logging and Flight Recorder](3-6-flight-recorder.md).

## What does not travel over IPC

- **No vault items travel this way today. [FACT]** The message types defined in the SDK crates are the ones in the table above. The only one whose reply carries vault data, `AutotypeGetCredentialsRequest`, is not used in clients.
- **The Safari extension does not talk to the desktop app through this crate. [FACT]** `IpcBackgroundService` skips the desktop transport on Safari.
- **The unlock key does travel. [FACT]** A biometric unlock reply and a shared-unlock message carry the user key. That is why the limits in chapter 5 are worth knowing.

<!-- chapter: 7. Limits and sharp edges -->

## Things that will surprise you once

- **A send to an endpoint this app has no transport for throws at once. A send to an endpoint that is not running may wait. [FACT]** The first handshake waits 2 seconds for an answer. The web vault checks "is the extension installed?" before sending for that reason.
- **One handshake at a time per client. [FACT]** A lock inside the crypto provider covers sends and the decrypting of received messages. A handshake to a peer that never answers holds up that client's other IPC traffic for the 2 seconds.
- **No delivery guarantee. [FACT]** There are no acknowledgements and no resends. RPC gives you a reply or nothing.
- **The crate does not check that an incoming message was meant for this endpoint. [FACT]** A test in `behavior_tests.rs` pins this. The TypeScript backends do some of that. Example: `WebIpcService` ignores messages whose destination is not a `Web` endpoint.
- **Subscribers that fall behind lose messages. [FACT]** Inside the client, incoming messages go into a broadcast channel that holds 50 (`CHANNEL_BUFFER_CAPACITY`). In the WASM build, the backend in front of it has its own channel of 20. A subscriber more than 50 messages behind loses the oldest ones and gets a `Lagged` error on its next receive. Inside `request()` that error ends the request.
- **Frames to and from the desktop app are capped at 1 MiB by the native messaging framing. [FACT]** The crate's own cap is 5 MiB, split into pieces of about 64 KiB, so the pieces fit.
- **Large messages from web pages share a smaller budget. [FACT]** The reassembler keeps separate limits for web sources, because any page in a tab can send.
- **There is a timeline for debugging. [FACT]** `timeline.rs` records sent and received messages, requests, handlers and handshakes as spans. They show up as custom tracks in the Chrome DevTools Performance panel (WASM only).

<!-- chapter: 8. Where is what -->

## In the SDK

```filetree
. crates/bitwarden-ipc/ -- Platform. 8,151 lines of Rust.
  . src/endpoint.rs -- Endpoint, Source, HostId
  . src/message.rs -- OutgoingMessage, IncomingMessage and the typed versions
  . src/ipc_client.rs -- IpcClientImpl: the processing loop, send, subscribe, handling of incoming requests. 1,948 lines, most of them tests.
  . src/ipc_client_trait.rs -- the IpcClient trait
  . src/ipc_client_ext.rs -- send_typed, subscribe_typed, request()
  . src/traits/
    . communication_backend.rs -- the interface TypeScript implements
    . crypto_provider.rs -- the interface for encryption
    . session_repository.rs -- the interface for keeping sessions
  . src/crypto_provider/noise/ -- Key Management. The Noise handshake and transport.
  . src/fragmentation/ -- splitting and reassembly, with limits per source
  . src/rpc/ -- RpcRequest, RpcHandler, the handler registry, the request and response messages
  . src/discover/ -- DiscoverRequest and wait_for_peer
  . src/broadcast.rs -- BroadcastGroup: all extension pages, or all connected extensions
  . src/timeline.rs -- spans for the DevTools timeline
  . src/wasm/ -- what TypeScript sees: IpcClient, IpcCommunicationBackend, ipcRequestDiscover
  . src/behavior_tests.rs -- tests that pin down behaviours like "no destination filtering"
. crates/bitwarden-shared-unlock/ -- biometrics requests and shared unlock, built on this crate
. crates/bitwarden-logging/src/ipc.rs -- Flight Recorder messages
. crates/bitwarden-autotype/src/wasm.rs -- autotype requests
```

## In clients

```filetree
. libs/common/src/platform/ipc/
  . ipc.service.ts -- IpcService, the base class every app extends
  . ipc-message.ts -- the JSON envelope: bitwarden-ipc-message and forwarded-bitwarden-ipc-message
  . ipc-session-repository.ts -- session storage in TypeScript state. Not used.
. apps/browser/src/platform/ipc/
  . ipc-background.service.ts -- the extension background's endpoint
  . ipc-foreground.service.ts -- the popup's endpoint
  . ipc-content-script-manager.service.ts -- registers the content script when the flag is on
  . content/ipc-content-script.ts -- the relay injected into every https page
  . transports/ -- one file per link: web, browser foreground, browser background, desktop
. apps/web/src/app/platform/ipc/web-ipc.service.ts -- the web vault's endpoint
. apps/desktop/src/platform/services/
  . ipc.main.service.ts -- the desktop main process's endpoint, and the relay
  . ipc-renderer.service.ts -- the desktop window's endpoint
. apps/desktop/src/main/native-messaging.main.ts -- listens on the socket bw
. apps/desktop/desktop_native/proxy/ -- desktop_proxy, the helper process
. apps/cli/src/platform/services/
  . cli-ipc.service.ts -- the CLI's endpoint
  . cli-desktop-ipc.transport.ts -- spawns desktop_proxy and frames messages
```

```callout tone=decision title="Practical takeaways"
- **Read first: the tree in chapter 1.** Before adding a message, check that an arrow joins the two processes. If none does, the work is a new transport in TypeScript, not a new message in Rust.
- **Read first: a source is a label.** A handler that returns anything sensitive should check `info.source`, and for web sources the `origin`.
- **Read next: the request pattern in chapter 4.** A new request is a struct, an `impl RpcRequest`, a handler, and a WASM function for each side.
- **Read next: pass a cancellation token.** `request()` will wait as long as you let it.
- **Can wait: Noise internals.** Key Management owns them. Know the limits in chapter 5; the handshake code can wait.
```

<!-- chapter: 9. Docs versus code, and what was not checked -->

## Where the docs and the code disagree

The page compared is [`the IPC deep dive in contributing-docs`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/deep-dives/ipc.md).

| The docs say | The code does |
|---|---|
| The source is "added by the receiver" so "you can assume that it is correct and trustworthy" | The crate's own comments say trust "depends on that backend". On the relayed path the label is written by the desktop main process and accepted by the far end. |
| Messages are "protected from eavesdropping or tampering" | Noise NN protects against a listener. The module comments say active tampering in the middle "is possible and accepted". The topic and destination are not encrypted. |
| The diagram shows `NoEncryptionCryptoProvider` as the one `CryptoProvider` implementation | Every app uses the Noise provider. `NoEncryptionCryptoProvider` is used in the crate's tests. |
| IPC is available in the extension background and the web vault | Six endpoint kinds exist, including the popup, both desktop processes and the CLI. |
| Replies arrive on a fixed topic | Each request has its own reply topic. |
| Persisting sessions is a job "implemented by the platform-specific parts" | Every app uses `newWithSdkInMemorySessions`, which keeps sessions in SDK memory. The TypeScript `IpcSessionRepository` is "Currently not used". |
| An incoming message has `source: Endpoint` | The code has a separate `Source` type. `Source::Web` adds `origin`. |
| `WebIpcService` and `IpcBackgroundService` "implement" `JsCommunicationBackend` | TypeScript constructs `IpcCommunicationBackend` (the name JavaScript sees for `JsCommunicationBackend`) and passes it an object with `send`. |

Two smaller ones inside the code:

- **A comment in `ipc.main.service.ts` says a browser extension opens two native-messaging connections, one for IPC and one for biometrics. [FACT]** The separate biometrics connection was removed from the extension in November 2026 (clients #24587, merged 24 Nov 2026). At the commit read, the only `connectNative` call in the extension is the IPC one in `desktop-ipc.transport.ts`, so the comment describes a connection the extension no longer opens. **[FACT]**
- **The crate's `CLAUDE.md` points at `examples/` and `tests/` folders. [FACT]** They do not exist. The tests are inside `src/`.

## In flight

These are **[FACT, checked 13 Dec 2026]** with `gh pr view`. The three drafts were still open drafts on that date.

- **Draft: move biometrics and shared unlock handlers from the desktop window to the desktop main process** (clients #24581 with sdk-internal #1836). If it lands, the relay in chapter 1 carries less.
- **Draft: a dedicated port for web vault IPC** (clients #23193) in place of `runtime.sendMessage`.
- **Recently merged in the crate:** a response topic per request (#1409), the CLI endpoint (#1498), handlers see the source (#1590), source-checked replies (#1599), fragmentation (#1642), broadcast (#1652), the DevTools timeline (#1662), `wait_for_peer` (#1701).

## Not checked

- **Nothing was run.** No message was sent between two real apps. Every claim is read from code.
- **`desktop_proxy` and the Rust socket server in the desktop app** were read only far enough to confirm the socket name, the announcement and the framing limit on the CLI side.
- **How screens such as the extension popup get their vault data** was not traced. Every IPC message type in the SDK crates and every IPC caller in clients was listed, and none in use carries vault items.
- **Whether the transports prevent a process in the middle** (chapter 5) was not analysed. That is a question about the browser, the operating system and Electron.
- **Firefox and Safari behaviour** is read from the `isFirefox()` and `isSafari()` branches only.
- **Browser runtime limits** (Chrome's message size limit for native messaging, browser support for `sender.documentId`) were not exercised.
- **The draft pull requests** may change or merge after 13 Dec 2026.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
