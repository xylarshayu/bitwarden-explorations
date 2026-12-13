---
title: "The server: push and live notifications"
objective: How the server tells a user's other devices that something changed. The one sending call, the engines behind it, the separate Notifications service that holds the WebSockets, how phones are reached, and what differs when the server is self-hosted.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: Start here -->

When you edit a vault item on one device, your other devices show the change within a second or two. This page explains how the server does that.

**The short version:**

- **A push is a hint, not data (FACT).** The server sends "item X changed at time T" with ids only. The device then fetches the item over the normal Api. No vault data travels in a push.
- **One call sends it (FACT).** Server code calls `IPushNotificationService.PushAsync(...)` once. Behind that call sit several **push engines**, and every registered engine gets a copy.
- **Connected clients and phones take different roads (FACT).** The web vault, the browser extension and the desktop app keep a WebSocket open to a separate service called **Notifications** (one exception: a Manifest V3 browser extension can use Web Push instead, see the Web Push section). Phones are woken through Azure Notification Hubs, which talks to Apple and Google.
- **Cloud and self-hosted differ only in the middle (FACT).** In Bitwarden's cloud the Api reaches the Notifications service through a queue. Self-hosted, the Api posts to it directly, and phone pushes are relayed through Bitwarden's cloud.
- **The device that made the change is told too (FACT).** Over the WebSocket the server does not filter it out. The client compares an id in the message with its own and drops the message.
- **Platform owns the sending machinery, not the message types (FACT).** The engines and the registration code are Platform's. Each team adds its own message types and decides when to send them.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts. Treat it as a reasoned guess.
```

## Three things share the word "notification"

They are separate, and the names are close enough to mix up.

| Name | What it is | Where it lives |
|---|---|---|
| **Push** | The sending call and its engines. Runs inside the Api (and any other service that sends). | `src/Core/Platform/Push` |
| **The Notifications service** | A separate small web service that holds the open WebSockets and forwards messages to them. | `src/Notifications` |
| **The Notification Center** | A product feature: messages the user reads inside the app, stored in database tables. It uses push to announce a new message. | `src/Core/NotificationCenter`, and the Api route `/notifications` |

The trap: the Api route `/notifications` belongs to the Notification Center. The Notifications **service** is a different process with its own address.

**The other server pages:** [The server map](4-0-server-map.md) · [Life of one request](4-1-request-life.md) · [Data access and migrations](4-2-data-and-migrations.md) · [Config and feature flags](4-4-config-and-flags.md) · [Mail](4-5-mail.md) · [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md)

<!-- chapter: One edit, step by step -->

Walk through one edit. The switch at the top turns "Cloud" off, and the same story is then told for a self-hosted server.

```stepper figure=figures/4-push-plan.svg title="One edit reaches the user's other devices"
switch: Cloud
code: api Server src/Core/Vault/Services/Implementations/CipherSyncPushService.cs | builds the PushNotification
code: e-queue Server src/Core/Platform/Push/Engines/AzureQueuePushEngine.cs | writes to the queue
code: e-poll Server src/Notifications/AzureQueueHostedService.cs | reads the queue
code: e-send Server src/Core/Platform/Push/Engines/NotificationsApiPushEngine.cs | POST /send
code: e-anh Server src/Core/Platform/Push/NotificationHub/NotificationHubPushEngine.cs | calls Notification Hubs
code: e-relay Server src/Core/Platform/Push/Engines/RelayPushEngine.cs | POST push/send to the cloud
code: notifications Server src/Notifications/HubHelpers.cs | routes on Target
code: e-ws Clients libs/common/src/platform/server-notifications/internal/signalr-connection.service.ts | the client end of the WebSocket
code: e-fetch Clients libs/common/src/platform/sync/core-sync.service.ts | syncUpsertCipher fetches the item

# A device saves an edit
parts: device-a e-edit api
key: Nothing is pushed until the database write has succeeded.
changed: The new version of the item is in the database.

The desktop app sends an ordinary `PUT /ciphers/{id}` to the Api. ("Cipher" is Bitwarden's name for a vault item.) The Api checks the request and writes the row. Only then does it think about other devices. [Life of one request](4-1-request-life.md) follows this part in detail.

# The Api describes the change once
parts: api
key: One PushNotification object says what changed and who should hear about it, in ids only.
changed: Nothing has left the Api yet.

The Vault team's `CipherSyncPushService` builds a `PushNotification`: a type (`SyncCipherUpdate`), a target (this user), a small payload (item id, user id, organization id, revision date, collection ids) and a flag that says "leave out the device that made this change". It hands that object to `IPushNotificationService.PushAsync`.

# Every engine gets a copy
needs: switch
parts: api e-queue queue e-anh anh
key: In the cloud, with the queue configured, two engines are registered: one writes to a queue for connected clients, one calls Azure Notification Hubs for phones.
changed: One message is waiting in the queue.
changed: One call has gone to Azure Notification Hubs.

`MultiServicePushNotificationService` loops over the registered engines. In a release build it does not wait for the engines to finish, so a slow or failing delivery does not hold up the save. (The per-user branch for organization items does one or two database lookups first, and those are awaited.)

# Every engine gets a copy, self-hosted
off: Every engine gets a copy
parts: api e-send notifications e-relay relay
key: Self-hosted there is no queue: the Api posts straight to its own Notifications service, and sends a second copy to Bitwarden's cloud for phones.
changed: One POST has gone to the install's own Notifications service.
changed: One POST has gone to Bitwarden's push relay, if the relay is switched on.

The two engines here are `NotificationsApiPushEngine` and `RelayPushEngine`. The installer turns the relay on by default and it can be turned off; then the server sends phones no pushes.

# The Notifications service picks it up
needs: switch
parts: queue e-poll notifications
key: The Notifications service knows envelopes, not vault items: it reads the target and forwards the rest untouched.
changed: The message has left the queue.

A background loop in the Notifications service reads up to 32 messages at a time and sleeps 5 seconds when the queue is empty. For each message it looks at `Target` and `TargetId` to choose which connections should receive it.

# The Notifications service receives it
off: The Notifications service picks it up
parts: e-send notifications
key: Same routing code, different door: a POST /send endpoint that exists only when the server is self-hosted.

The Api first gets a token from Identity as an internal client, then calls `POST /send`. The endpoint requires that token.

# Connected devices get the message
parts: notifications e-ws device-b
key: The server sends to every connected device of the user, including the one that made the edit; that device recognises its own id and drops the message.
changed: Each connected device has received type, payload and context id.

The message travels over SignalR, Microsoft's library for WebSocket messaging. The client method that receives it is called `ReceiveMessage`.

# Phones are reached through Apple and Google
needs: switch
parts: anh e-mobile phone
key: Azure Notification Hubs picks phones by tags, and the tag expression itself leaves out the device that made the edit.
changed: The user's phones have been woken with type and payload.

Each phone registered its push token with the Api earlier. The Api stored it in Notification Hubs with tags such as `userId:…` and `deviceIdentifier:…`.

# Phones are reached through Bitwarden's cloud
off: Phones are reached through Apple and Google
parts: relay e-mobile phone
key: The phone apps are registered with Bitwarden's own Notification Hubs, so a self-hosted server asks Bitwarden's cloud to send for it.
changed: The cloud has forwarded the push, with the user or organization id prefixed by the installation id.

The self-hosted server proves who it is with its installation id and key. The cloud never sees vault data here either: for a vault change the payload is still ids and a date.

# The device fetches the item
parts: device-b e-fetch api
key: A push only says "item X changed"; the item itself always comes over the normal Api.
changed: The other device shows the new version.

The client compares the revision date in the push with its local copy. If the push is newer (and, for an edit, the device already holds the item) it calls the Api for that one item and stores it.
```

```callout tone=info title="What was checked for this figure"
Every arrow between server and client parts is a call I read in the code (FACT). The last hop, from Notification Hubs through Apple or Google to the phone, happens outside the public code. The "self-hosted" story assumes the default install with the push relay on. I did not run either setup.
```

<!-- chapter: The sending side -->

**The answer first:** any server code that wants to tell devices about a change builds one `PushNotification<T>` and calls one method. It never chooses a transport.

## The one method

```code lang=csharp file="src/Core/Platform/Push/IPushNotificationService.cs  lines 34 to 35"
    Task PushAsync<T>(PushNotification<T> pushNotification)
        where T : class;
```

```callout tone=info title="Reading the C#"
- `Task` is C#'s `Promise<void>`. `Task<Foo>` is `Promise<Foo>`. `async` and `await` work as in TypeScript.
- `PushAsync<T>` is a generic method, as in TypeScript. `where T : class` is a constraint: `T` must be a reference type (an object), not a number or a struct.
- Names that start with `I` are interfaces. Methods that return a `Task` end in `Async` by convention.
```

## What goes into a PushNotification

| Field | Meaning |
|---|---|
| `Type` | Which kind of message, from the `PushType` enum. Example: `SyncCipherUpdate`. |
| `Target` | Who should receive it: `User`, `Organization` or `Installation`. |
| `TargetId` | The id of that user, organization or installation. |
| `Payload` | A small object with ids and dates. Its shape depends on the type. |
| `ExcludeCurrentContext` | `true` means "do not notify the device that made this request". |
| `ClientType` | Optional. Limits delivery to one kind of client, for example only browsers. |

Here is the real call for an item that belongs to one user:

```code lang=csharp file="src/Core/Vault/Services/Implementations/CipherSyncPushService.cs  lines 106 to 120" hl=3-5,14
        await _pushNotificationService.PushAsync(new PushNotification<SyncCipherPushNotification>
        {
            Type = pushType,
            Target = NotificationTarget.User,
            TargetId = cipher.UserId.Value,
            Payload = new SyncCipherPushNotification
            {
                Id = cipher.Id,
                UserId = cipher.UserId,
                OrganizationId = cipher.OrganizationId,
                RevisionDate = cipher.RevisionDate,
                CollectionIds = collectionIds,
            },
            ExcludeCurrentContext = true,
        });
```

```callout tone=info title="Reading the C#"
- `new Foo { A = 1, B = 2 }` is an **object initializer**. Read it as the TypeScript object literal `{ a: 1, b: 2 }`, but for a named class.
- `Guid` is a UUID. Almost every id on the server is a `Guid`.
- `cipher.UserId` has type `Guid?`, a **nullable** value. `.Value` unwraps it. It is like `userId!` in TypeScript, except that it throws at run time when the value is null, which is why the code checks `.HasValue` first.
- A field named `_pushNotificationService` with a leading underscore is a private field that was filled in by the constructor. That is dependency injection: the class asks for an interface, and the framework supplies the object.
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherSyncPushService.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherSyncPushService.cs#L106-L120)

**Items shared in an organization take a different branch (FACT).** The same method sends organization items in one of two ways, chosen by the feature flag `pm-35168-org-cipher-push-fanout`. With the flag off it sends one push to the whole organization, to connected clients only (it sets a temporary hidden field, `NonMobileOnly`, that the two phone engines skip). With the flag on it looks up which users can see the item and sends one push per user. The comment in the code gives the reason: phone registrations do not know about collections, so a single organization-wide push to phones would reach people who cannot see the item.

## The message types

`PushType` is an enum with 30 values, numbered 0 to 29 (FACT). Each value carries an attribute that names the payload class and the owning team (five of them say `not-specified` instead of a team). Three examples:

| Value | Name | Owning team | What the client does |
|---|---|---|---|
| 0 | `SyncCipherUpdate` | Vault | Fetches that one item. |
| 11 | `LogOut` | Auth | Logs the user out. Two reasons are exceptions: a KDF change is skipped, and a key rotation triggers a full sync instead. |
| 15 | `AuthRequest` | Auth | Shows "approve this login?" on an already logged-in device. |

The file is [`src/Core/Platform/Push/PushType.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Platform/Push/PushType.cs). The clients keep a matching enum in [`libs/common/src/enums/notification-type.enum.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/notification-type.enum.ts). The numbers match. Two names differ (FACT): 25 is `PolicyChanged` on the server and `SyncPolicy` in the clients, and 26 is `AutoConfirm` on the server and `AutoConfirmMember` in the clients.

## The engines

An engine is one way of delivering a push. All engines implement the same one-method interface, `IPushEngine`.

| Engine | What it does | Registered when |
|---|---|---|
| `AzureQueuePushEngine` | Writes the message to an Azure Storage queue named `notifications`. | Cloud, when the queue's connection string is set |
| `NotificationHubPushEngine` | Calls Azure Notification Hubs, which reaches phones and Web Push browsers. | Cloud |
| `NotificationsApiPushEngine` | Calls `POST /send` on the Notifications service. | Self-hosted, when the internal Identity key and the internal Notifications URL are set |
| `RelayPushEngine` | Calls `POST push/send` on Bitwarden's cloud Api. | Self-hosted, when the relay is configured |
| `NoopPushEngine` | Does nothing. | Never by `AddPush`. `MultiServicePushNotificationService` filters it out if it is present. With no engines at all, a push only logs a warning. |

Which engines exist is decided once, at startup, in one method. This is the shape of it, shortened:

```code lang=csharp file="src/Core/Platform/Push/PushServiceCollectionExtensions.cs  lines 23 to 81, shortened" hl=4,8,12,17,20
    public static IServiceCollection AddPush(this IServiceCollection services, GlobalSettings globalSettings)
    {
        services.TryAddSingleton<IPushNotificationService, MultiServicePushNotificationService>();
        if (globalSettings.SelfHosted)
        {
            if (/* PushRelayBaseUri and Installation.Key are set */)
            {
                services.TryAddEnumerable(ServiceDescriptor.Singleton<IPushEngine, RelayPushEngine>());
            }
            if (/* InternalIdentityKey and the internal Notifications URL are set */)
            {
                services.TryAddEnumerable(ServiceDescriptor.Singleton<IPushEngine, NotificationsApiPushEngine>());
            }
        }
        else
        {
            services.TryAddEnumerable(ServiceDescriptor.Singleton<IPushEngine, NotificationHubPushEngine>());
            if (/* the notifications queue connection string is set */)
            {
                services.TryAddEnumerable(ServiceDescriptor.Singleton<IPushEngine, AzureQueuePushEngine>());
            }
        }
        return services;
    }
```

```callout tone=info title="Reading the C#"
- `services` is the dependency injection container. `TryAddSingleton<IFoo, Foo>()` means "when someone asks for `IFoo`, give them the one shared `Foo`". The `Try` means it does nothing if `IFoo` is already registered.
- `TryAddEnumerable` adds one more `IPushEngine` to a list instead. `MultiServicePushNotificationService` asks for `IEnumerable<IPushEngine>` and receives all of them. That list is how every registered engine gets a copy.
- `this IServiceCollection services` as the first parameter makes this an **extension method**. Callers write `services.AddPush(globalSettings)` as if `AddPush` were a method of the container. You will see `AddSomething(...)` methods like this all over the server: each one wires up one feature.
- `globalSettings.SelfHosted` is the single boolean that separates a self-hosted server from Bitwarden's cloud. [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) covers it.
- The three `/* ... */` conditions are my summaries. The real lines call `CoreHelpers.SettingHasValue(...)`.
```

**The send is fire-and-forget in production (FACT).** `MultiServicePushNotificationService` awaits the engines only in a debug build. In a release build it starts them and returns at once. The interface's own doc comment says the task is "NOT" guaranteed to have sent the notification when it resolves.

<!-- chapter: The Notifications service -->

**The answer first:** the Notifications service is a small, separate web service whose only job is to hold open WebSockets and forward messages to the right ones. It has about 930 lines of C# and does not use the server's big shared library, `Core` (FACT).

```filetree
. src/Notifications/
.   Program.cs -- starts the web service
.   Startup.cs -- wires SignalR, token checks, the two hubs and the endpoints
.   NotificationsHub.cs -- the hub logged-in clients connect to, at /hub
.   AnonymousNotificationsHub.cs -- a second hub for a device that is not logged in yet, at /anonymous-hub
.   HubHelpers.cs -- the routing: which connections get a message
.   AzureQueueHostedService.cs -- cloud way in: a loop that reads the queue
.   SendEndpoint.cs -- self-hosted way in: POST /send
.   InboundNotification.cs -- the envelope as it arrives
.   OutboundNotification.cs -- what is sent on to clients: type, payload, context id
.   HeartbeatHostedService.cs -- sends "Heartbeat" to everyone every 120 seconds
```

Open the folder: [src/Notifications](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Notifications)

## How a client connects

- **The address (FACT):** the client opens a WebSocket to the Notifications service at `/hub`. In a self-hosted install with only a base URL configured, the client derives this as `/notifications/hub` on that base URL.
- **The token (FACT):** it sends the same access token it uses for the Api. The service reads it from the `Authorization` header, or from an `access_token` query parameter when there is no header.
- **The wire format (FACT):** the clients choose SignalR with MessagePack, a compact binary format. The server accepts SignalR's default JSON too.
- **Groups (FACT):** when a connection opens, the hub reads the user id, the client type and the organization ids from the token and puts the connection into groups, for example `Organization_{id}`. A message for an organization is sent to that group.

## The routing

This is the decision for user and organization targets. Three things are left out: the one special case (login approvals), the `Installation` target (sent to a group named `Installation_{id}`) and the error branch:

```code lang=csharp file="src/Notifications/HubHelpers.cs  lines 62 to 81" hl=3,12,16
        switch (notification.Target)
        {
            case NotificationTarget.User:
                if (notification.ClientType is { } clientType && clientType != ClientType.All)
                {
                    await _hubContext.Clients
                        .Group(NotificationsHub.GetUserGroup(notification.TargetId, clientType))
                        .SendAsync(_receiveMessageMethod, notification.ToOutbound(), cancellationToken);
                }
                else
                {
                    await _hubContext.Clients.User(notification.TargetId.ToString())
                        .SendAsync(_receiveMessageMethod, notification.ToOutbound(), cancellationToken);
                }
                break;
            case NotificationTarget.Organization:
                await _hubContext.Clients
                    .Group(NotificationsHub.GetOrganizationGroup(notification.TargetId, notification.ClientType))
                    .SendAsync(_receiveMessageMethod, notification.ToOutbound(), cancellationToken);
                break;
```

```callout tone=info title="Reading the C#"
- `notification.ClientType is { } clientType` is a **pattern match**. It means "if `ClientType` is not null, call the non-null value `clientType`". The TypeScript equivalent is a null check followed by a `const`.
- `_receiveMessageMethod` is the string `"ReceiveMessage"`. SignalR calls the client-side handler registered under that name.
- `Clients.User(id)` is built into SignalR: every connection whose user id is `id`. Here the user id is the token's `sub` claim, chosen by a small class named `SubjectUserIdProvider`.
```

**There is no per-type logic, with one exception (FACT).** The service never switches on `PushType`. The exception is type 16, `AuthRequestResponse`: the answer to "approve this login?". The device waiting for that answer is not logged in, so it cannot be on the normal hub. It listens on the anonymous hub, in a group named after the login request id, and the service sends the answer there.

## The device that made the change

The server does not filter it out on this road (FACT). It forwards a `ContextId`: the calling device's identifier, taken from the device claim in its access token, or from its `Device-Identifier` request header when the token has none. The client does the filtering:

```code lang=ts file="clients: libs/common/src/platform/server-notifications/internal/default-server-notifications.service.ts  lines 182 to 186" hl=3
  private async processNotification(notification: NotificationResponse, userId: UserId) {
    const appId = await this.appIdService.getAppId();
    if (notification == null || notification.contextId === appId) {
      return;
    }
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/server-notifications/internal/default-server-notifications.service.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/server-notifications/internal/default-server-notifications.service.ts#L182-L186)

## More than one copy of the service

SignalR connections live in the memory of one process. If the service runs as several copies, a message that arrives at one copy must reach connections held by another. The code supports a Redis "backplane" for that, switched on by one setting (FACT). Whether Bitwarden's cloud uses it is a deployment setting that is not in the repo (not checked).

<!-- chapter: Phones, the relay and Web Push -->

**The answer first:** phones do not keep a WebSocket open. The operating system wakes the app when Apple's or Google's push service says so, and the server reaches those services through Azure Notification Hubs.

## How a phone gets on the list

1. **The app gets a push token** from Apple (APNs) or Google (FCM).
2. **It sends the token to the Api:** `PUT /devices/identifier/{identifier}/token`.
3. **The Api registers it in Notification Hubs** with tags: the user id, the client type, each organization id, and the device identifier.

Sending is then a query over tags. For a user-targeted push that excludes the calling device, the engine asks Notification Hubs for "everything tagged with this user id, and not tagged with this device identifier" (FACT, `NotificationHubPushEngine.cs`).

**What reaches the phone (FACT):** two values, `type` and `payload`, where the payload is the same small object as before, written as JSON. The server does not encrypt it. For vault changes it holds ids and a date. Notification Center messages are the exception: their payload includes a title and body text, written by the server.

## Self-hosted: the relay

A self-hosted server uses the same official phone apps, and those apps are registered with Bitwarden's Notification Hubs. So the self-hosted server sends its phone pushes to Bitwarden's cloud, which forwards them.

```diagram title="A phone push from a self-hosted server"
sequenceDiagram
  participant S as Self-hosted Api
  participant I as Cloud Identity
  participant C as Cloud Api
  participant H as Azure Notification Hubs
  participant P as Phone
  S->>I: get a token as installation.{id}
  I-->>S: token with scope api.push
  S->>C: POST push/send (type, ids, payload)
  C->>H: send to tags prefixed with the installation id
  H->>P: via APNs or FCM
```

- **Who the self-hosted server is (FACT):** every install has an installation id and key, issued by Bitwarden. It uses them to get a token from the cloud Identity service, as the client `installation.{id}`.
- **The cloud endpoint (FACT):** `PushController` in the Api, at `/push`. It only works in the cloud and only for tokens with the scope `api.push`. It hands the push to `NotificationHubPushEngine` through a second interface, `IPushRelayer`, which `AddPush` registers only in the cloud.
- **Which ids are prefixed (FACT):** when a phone registers, the cloud prefixes its user id, device id, device identifier and organization ids with the installation id. When the cloud sends, it prefixes the user or organization id the push is aimed at.
- **Why (INFERENCE):** the prefix keeps one install's ids apart from another's in the shared hubs, and stops one installation from addressing another's users. The code comment only says relayed notifications "need identifiers prefixed with the installation they are from".
- **One loose end (INFERENCE):** the device identifier used to leave out the sending phone is not prefixed on send (`PushController.SendAsync` passes it through unchanged), but it was stored prefixed at registration. Read literally, the exclusion cannot match on this road, so a self-hosted user's phone that made the change probably gets its own push. The relay `push/send` tests at this commit send no device identifier, so they do not exercise this case. Treat it as something to confirm, not as a known bug.
- **Phone registration is relayed the same way (FACT):** `push/register`, `push/delete`, `push/add-organization` and `push/delete-organization`.

## Web Push

Web Push is the browser standard for pushes that arrive even when no page is open. Bitwarden decided to adopt it for non-phone clients in ADR 0019.

- **What exists today (FACT):** the server can register a browser with Notification Hubs (`PUT /devices/identifier/{identifier}/web-push-auth`) and sends to it through the same Notification Hubs engine. There is no separate Web Push engine.
- **Who uses it (FACT):** only the browser extension, and only when it runs as a Manifest V3 extension with a service worker. The web vault and the default wiring used by desktop choose SignalR.
- **How the client knows (FACT):** the server's `/config` response has a `push` section. Its `pushTechnology` field is the number 1 (WebPush), with a public key beside it, only when the feature flag `web-push` is on and a key is configured. Otherwise it is 0 (SignalR). See [Config and feature flags](4-4-config-and-flags.md).
- **Self-hosted (FACT):** Web Push registrations are not relayed. The relay registration service returns early for them, with a code comment that self-hosted clients use SignalR.

<!-- chapter: Who owns what, and where the docs differ -->

## Ownership

| Part | Owner | How we know |
|---|---|---|
| The sending call, the engines, `PushNotification<T>` (`src/Core/Platform/Push`) | Platform | `CODEOWNERS` rule `**/*Platform*` |
| Phone and browser registration (`src/Core/Platform/PushRegistration`) | Platform | same rule |
| The registration endpoints the devices call (`DevicesController`) | Auth | `CODEOWNERS` line `src/Api/Controllers/DevicesController.cs` |
| The relay endpoints (`src/Api/Platform/Push`) | Platform | same rule |
| The shared `NotificationTarget` enum (`src/Libraries/Push.Infrastructure`) | Platform | its own `CODEOWNERS` line |
| `PushType.cs`, the list of message types | Nobody, on purpose | `CODEOWNERS` lists it with no owner, with the comment that anyone may edit it without Platform review |
| Each team's sending code, for example `CipherSyncPushService` | That team (here Vault) | the `**/Vault` rule |
| The Notifications service (`src/Notifications`) | No rule names it | Only its Dockerfile and entrypoint script (owned by `team-appsec` and `dept-shot`) and its `packages.lock.json` (a rule with no owner) match a rule (FACT). That Platform looks after it in practice is an INFERENCE from the fact that it is the other half of Platform's push code. |

**The client side (INFERENCE):** the client half of this feature is Platform's too (`libs/common/src/platform/server-notifications`). The contract between the halves is small. It is the hub addresses (`/hub`, and `/anonymous-hub` for login approvals, which Auth's client code uses), the method names (`ReceiveMessage`, `Heartbeat`, and `AuthRequestResponseRecieved`, misspelled the same way on both sides), the three fields of a message, MessagePack, and the numbers in `PushType`. Those are what the client side has to keep in step with the server.

## Where Bitwarden's docs and the code differ

The contributing docs have a push deep dive. It matches the overall shape, and differs from the code at this commit in several details (FACT, compared file by file):

- **File names.** The docs point at `src/Core/Services/IPushNotificationService.cs` and at classes named `…PushNotificationService`. The code now has `src/Core/Platform/Push/` and classes named `…PushEngine`.
- **One service, several engines.** The docs describe cloud and self-hosted as two different implementations of the service. The code has one service that fans out to engines.
- **Web Push is not in the deep dive.** It says there are two delivery methods. (ADR 0019 covers the decision to adopt Web Push.)
- **The anonymous hub, installation targets and client-type targeting** are not in the deep dive. Organization targets get one passing mention.
- **Phone registration verb and file path.** The docs say phones register with a `POST`. The code's current verb is `PUT`, with `POST` kept as an obsolete alias. The docs link `PushController` at `src/Api/Controllers/`; it now lives in `src/Api/Platform/Push/Controllers/`.
- **The relay can be turned off.** The deep dive describes self-hosted phone pushes as always relayed. In the code the relay is a setting, on by default in the installer.

## Not checked

- Nothing was run. Every statement comes from reading code.
- The phone apps live in other repos and were not read.
- Production settings (how many Notification Hubs, whether the Redis backplane is on) are not in the repo.
- That the edit is a `PUT /ciphers/{id}` was checked in the SDK (`sdk-internal`, `cipher_client/edit.rs`). A user without edit permission can change only the folder and favourite, through `PUT /ciphers/{id}/partial`. Whether a given client app calls the SDK for this edit or its own TypeScript API code was not traced.
- How fast a push arrives, and when the phone apps register their token, were not measured or read.
- The desktop app's wiring was read only as far as the shared default; the CLI's own source (`apps/cli/src`) has no reference to the server notifications code, so I take it that it has no live updates (INFERENCE).

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `bitwarden/sdk-internal` | `3bc96009` | 11 Dec 2026 |
