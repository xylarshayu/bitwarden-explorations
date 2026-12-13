---
title: "The server: a map"
objective: The one-page picture of the Bitwarden server. What the ten applications are, what they are built on, where the code lives, which small part the Platform team owns, and how much of all this someone working on the clients needs to know.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
---

<!-- chapter: Start here -->

The Bitwarden server is the part that stores each user's encrypted vault and hands it to their apps. It is written in C#, and it lives in one repository, `bitwarden/server`.

**The short version:**

- **The server is ten separate applications, not one (FACT).** Each is its own program with its own start-up file and its own container image. A client app talks to five of them.
- **Eight of the ten are built on one large library named `Core` (FACT).** `Core` holds nearly all the shared code: about 102,000 lines of C#. The two applications that do not use it are Notifications and Icons.
- **Inside each project, the code is sorted into one folder per team (FACT).** `src/Api/Vault`, `src/Core/Vault` and `src/Sql/dbo/Vault` all belong to the Vault team. Once you know a team's name, you can find its code in every layer.
- **Bitwarden has decided to break `Core` up (FACT).** New code goes into small libraries under `src/Libraries`. Fourteen exist today. `Core` is still there and still most of the server.
- **The Platform team owns a thin slice (FACT).** 69 files and 6,343 lines of the hand-written C#, which is 2.7%. Those files are push notifications, mail, the record of self-hosted installations and one single sign-on endpoint. Platform also owns the tools that install the server and migrate its database, which are outside that count.
- **For client-side work you need the server's outline and a handful of its contracts (INFERENCE).** The chapter "How much of the server you need" gives the list, in three groups: learn, read once, skip.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts. Nothing on this page was run. Line counts are of tracked `.cs` files, and each count says what it covers.
```

```callout tone=decision title="If you only work on the clients"
Read the next chapter's figure, then the chapter "How much of the server you need". Together they take about ten minutes. Everything else on this page is for the day a task sends you into the server.
```

**The six pages under this one, and the question each answers:**

| Page | The question | Read it when |
|---|---|---|
| [4.1 Life of one request](4-1-request-life.md) | What happens to one request inside the server, from the token to the database? It also teaches the C# you need to read a controller. | First. Every other page leans on it. |
| [4.2 Data access and migrations](4-2-data-and-migrations.md) | Why is every database call written twice, and why does one schema change touch sixteen files? | Before your first server change that stores something new. |
| [4.3 Push and live notifications](4-3-push-and-notifications.md) | How do a user's other devices hear that something changed? | Early. Platform owns both ends of this. |
| [4.4 Config and feature flags](4-4-config-and-flags.md) | What does `GET /config` return, and how does a feature flag get from the server to an `if` in a client? | Early. Client code reads flags every day. |
| [4.5 Mail](4-5-mail.md) | How does the server build and send an email? | When a task touches mail. Platform owns delivery. |
| [4.6 Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) | What differs between Bitwarden's own cloud and a server a customer installs, and which code is under a second licence? | When a bug report says "self-hosted". |

<!-- chapter: The map -->

The figure is the whole server as a stack. Something that stands on a slab is built on that slab's code. Step through it once: each step adds one idea.

```stepper figure=figures/4-server-map.svg title="Ten applications and what they stand on"
code: client Clients libs/common/src/platform/services/default-environment.service.ts | where a client keeps the address of each application
code: api Server src/Api/Startup.cs | start-up of the main API
code: identity Server src/Identity/Startup.cs | start-up of the sign-in application
code: events Server src/Events/Controllers/CollectController.cs | the one endpoint clients post events to
code: notifications Server src/Notifications/Notifications.csproj | its four project references, none of them Core
code: icons Server src/Icons/Icons.csproj | its three project references, none of them Core
code: core Server src/Core/Core.csproj | the large shared library
code: sharedweb Server src/SharedWeb/Utilities/ServiceCollectionExtensions.cs | the start-up code the eight share
code: dapper Server src/Infrastructure.Dapper/DapperServiceCollectionExtensions.cs | database access for SQL Server
code: ef Server src/Infrastructure.EntityFramework/EntityFrameworkServiceCollectionExtensions.cs | database access for the other three engines
code: libs Server src/Libraries/LIBRARY.md | the rules every small library follows
code: platform Server .github/CODEOWNERS | which paths belong to which team

# Ten applications come out of one repository
parts: api identity events admin billing eventsprocessor sso scim notifications icons
key: The server is ten programs. Each has its own folder, its own `Program.cs` to start it, and its own Dockerfile to package it.
changed: Nothing yet. The ten are on the page; the rest is faint.

An **application** here means a program that runs on its own and listens on its own port. Bitwarden's docs also call them services. The table in the next chapter says what each one does.

# A client calls five of them
parts: client e-client api identity events notifications icons
key: A Bitwarden app holds one address for each of Api, Identity, Events, Notifications and Icons, and calls them directly.
changed: The client appears, with one line to each application it calls.

- **Api** takes almost every call: reading and saving vault items, organizations, settings.
- **Identity** signs the user in and hands out tokens.
- **Events** receives audit events, for example "this item was viewed".
- **Notifications** keeps a connection open and sends "something changed" down it.
- **Icons** returns the small website icon shown beside a vault item.

This is read from the address getters in the clients repository (FACT). The mobile apps live in other repositories and were not read.

Three of the lines run up the side of `Core`. They are going to the applications that stand on top of it. A client never calls `Core`, which is a library and not a program.

# The other five have other callers
parts: admin billing eventsprocessor sso scim
key: Five applications are not in a client's list of server addresses. A person, another company's system, or a queue is on the other end.
changed: Nothing new is drawn. The five without a line from the client are lit.

- **Admin** is a web portal for a person: Bitwarden staff in the cloud, the server's administrator on a self-hosted install.
- **Billing** receives calls from payment providers: Stripe, PayPal, BitPay and Apple.
- **EventsProcessor** has no caller. It reads audit events from a queue and stores them.
- **Sso** is reached by the user's web browser during company single sign-on.
- **Scim** is called by a company's directory system, to create and remove users. Okta is an example.

# Eight of them are built on Core
parts: core api identity events admin billing eventsprocessor sso scim
key: `Core` is one project of about 102,000 lines. It holds the data types, the business rules and the interfaces for all eight.
changed: The large slab appears under the eight.

"Built on" has an exact meaning: the application's project file lists `Core` as a reference, so its code can use everything public in `Core`. The chapter "Where the code lives" shows how to read that file.

# SharedWeb starts those eight the same way
parts: sharedweb
key: `SharedWeb` is a small library of start-up code: how to read settings, connect to the database and check a token. The same eight reference it.
changed: The thin slab between Core and the applications appears.

One file does most of it, `ServiceCollectionExtensions.cs`, 832 lines long. [Life of one request](4-1-request-life.md) walks through what it sets up.

# Two projects reach the database
parts: dapper ef e-db db
key: Every database call exists twice: once in `Infrastructure.Dapper` for SQL Server, once in `Infrastructure.EntityFramework` for PostgreSQL, MySQL and SQLite. A running server uses one of the two.
changed: Two blocks appear on Core, each with a line to its databases.

Both projects stand on `Core` because `Core` defines the interfaces and these two fill them in. `SharedWeb` references both, as well as `Core`, and picks one at start-up, from a setting. The figure draws the three side by side to keep the stack readable. [Data access and migrations](4-2-data-and-migrations.md) explains why there are two.

# Notifications and Icons do not use Core
parts: notifications icons libs
key: These two reference only a few small libraries. Neither references `Core`, `SharedWeb` or a database project.
changed: The two applications standing on the ground slab are lit, with the slab.

That makes them the two applications that already avoid `Core`, which is what the decision in the next step asks of new code. A client calls both.

# Fourteen small libraries: nine under Core, five on it
parts: libs libs-on-core core
key: `src/Libraries` holds fourteen small projects. Nine do not reference `Core`, and `Core` itself uses seven of those. The other five still reference `Core`, so they are drawn standing on it.
changed: The nine tiles on the ground are lit, and five small tiles appear on Core.

The five that still reference `Core` are `Invoicing`, `OrganizationAuthorization`, `OrganizationKeys`, `Subscriptions.Organization` and `Subscriptions.User`. Applications reference four of them directly, Api most of all. `Invoicing` is referenced only by the two `Subscriptions` libraries.

An architecture decision from June 2026 says new code goes here and `Core` is to be emptied over time. The chapter "Core, and the plan to break it up" has the detail.

# Platform's code is a thin slice of this
parts: platform
key: The dark pieces are what the Platform team owns: its part of `Core`, drawn to scale, and two of the fourteen libraries.
changed: Core's front wall is cut by folder, with Platform's piece dark. Two library tiles turn dark.

The front wall of `Core` is divided to scale by lines of code. From left to right: AdminConsole, Billing, Auth, Dirt, Vault, everything else, and at the right end the part of `src/Core/Platform` that Platform owns, which is 4,310 of 101,694 lines. The folder holds 4,424 lines; the other 114 are one file, `PushType.cs`, which is left without an owner on purpose. The two dark tiles are `MailDelivery` and `Push.Infrastructure`. Platform also owns tools that are not in this figure; see "What Platform owns".
```

**What the figure leaves out (FACT):** the test projects (42 of the 90 projects), the tools under `util`, and the three licensed libraries. Api includes all three and Admin two of them, unless the build is marked open-source only. Billing always references one of them. The next two chapters cover them.

<!-- chapter: The ten applications -->

**The answer first:** five face the clients, three face other systems or people, and two exist for company sign-in and user management under a second licence.

| Application | What it does | Who calls it | Port on a dev machine |
|---|---|---|---|
| **Api** | The main API. Nearly everything a signed-in app does goes here. 84 controller files. | The clients | 4000 |
| **Identity** | Signs users in and issues tokens. Built on Duende IdentityServer, a library that implements OAuth 2 and OpenID Connect. | The clients | 33656 |
| **Events** | Receives audit events that clients record. Its main route is `collect`. | The clients | 46273 |
| **Notifications** | Keeps a SignalR connection open to each running app and sends short "something changed" messages down it. SignalR is Microsoft's library for server-to-client messages over WebSockets. It also has a few plain endpoints, mapped in its `Startup.cs`. | The clients | 61840 |
| **Icons** | Fetches a website's icon and caches it. It has one more route, `change-password-uri`, which the clients also call. | The clients | 50024 |
| **Admin** | A web portal for administrators. On a self-hosted server it also runs the database migrations. | A person, in a browser | 62911 |
| **Billing** | Receives webhooks from payment providers. A webhook is a call the provider makes to tell you something happened. | Stripe, PayPal, BitPay, Apple | 44519 |
| **EventsProcessor** | A background worker with no controllers. Takes audit events off an Azure queue and stores them. | Nobody. It reads a queue. | 54103 |
| **Sso** | Company single sign-on, with SAML 2.0 and OpenID Connect. | The user's browser, during sign-in | 51822 |
| **Scim** | Lets a company's directory system create and remove users and groups. SCIM is the standard protocol for that. | The company's directory system | 44559 |

The ports are from each application's `Properties/launchSettings.json` (FACT). The first eight live in `src`. Sso and Scim live in `bitwarden_license/src`, under the Bitwarden License; see [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md).

**A self-hosted server runs seven or eight of the ten (FACT).** Billing and EventsProcessor run only in Bitwarden's cloud, and Scim is optional.

## How a client knows the five addresses

A client keeps one base address for each application. In Bitwarden's cloud each has its own host name. On a self-hosted server there is one host name, and the client adds a path.

```code lang=typescript file="libs/common/src/platform/services/default-environment.service.ts, lines 409 to 431" hl=2,6,10,14,22
@note line=2: The second argument is the path used when the server has a single address, as a self-hosted server does.
@note line=17: Key Connector is a separate application that a company runs itself. Its code is not in the server repository.
  getApiUrl() {
    return this.getUrl("api", "/api");
  }

  getEventsUrl() {
    return this.getUrl("events", "/events");
  }

  getIconsUrl() {
    return this.getUrl("icons", "/icons");
  }

  getIdentityUrl() {
    return this.getUrl("identity", "/identity");
  }

  getKeyConnectorUrl() {
    return this.urls.keyConnector;
  }

  getNotificationsUrl() {
    return this.getUrl("notifications", "/notifications");
  }
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/default-environment.service.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/default-environment.service.ts#L409-L431)

This file is in `libs/common/src/platform`, which the clients' `CODEOWNERS` gives to Platform (FACT). So the list of server addresses is Platform's code on the client side.

## How every application starts

All ten start in nearly the same way. This is the whole of `Program.cs` for Events, the smallest one that uses `Core`.

```code lang=csharp file="src/Events/Program.cs, lines 1 to 20" hl=11,14
@note line=1: `using` imports a namespace, not a file. It is closest to `import * as` in TypeScript.
@note line=3: Every server namespace starts with `Bit.`.
@note line=7: `Main` is where the program begins, like the top of `main.ts`.
@note line=11: Comes from `Bitwarden.Server.Sdk`, a package that is not in this repository. All ten applications call it.
@note line=14: Names the class in `Startup.cs`, the file beside this one. `<Startup>` is a type argument, as in TypeScript.
@note line=16: Comes from one of the fourteen small libraries, `SerilogFileLogging`.
using Bit.Core.Utilities;

namespace Bit.Events;

public class Program
{
    public static void Main(string[] args)
    {
        Host
            .CreateDefaultBuilder(args)
            .UseBitwardenSdk()
            .ConfigureWebHostDefaults(webBuilder =>
            {
                webBuilder.UseStartup<Startup>();
            })
            .AddSerilogFileLogging()
            .Build()
            .Run();
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Events/Program.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Events/Program.cs#L1-L20)

**Three files tell you what an application is (FACT):**

- **`Program.cs` starts the program.** It is short in every application and rarely worth reading twice.
- **`Startup.cs` is the real table of contents.** Its `ConfigureServices` method lists what the application can use, and its `Configure` method lists what happens to each request, in order.
- **The `Controllers` folder holds the endpoints.** One class per group of routes. EventsProcessor and Notifications have none: the first is a worker, and the second serves SignalR hubs plus a few endpoints that its `Startup.cs` maps directly.

**`Bitwarden.Server.Sdk` is the one piece you cannot read here (FACT).** `global.json` pins it at version 1.8.0. It supplies shared set-up; feature flags are the part these pages could confirm from the server's side, on [4.4](4-4-config-and-flags.md). Its source was not read.

<!-- chapter: Where the code lives -->

**The answer first:** applications and libraries are in `src`, licensed code is in `bitwarden_license`, tools are in `util`, tests are in `test`. One solution file lists all 90 projects.

```filetree
. server/
.   bitwarden-server.slnx -- the solution file: one list of all 90 projects, 42 of them tests
.   global.json -- pins the .NET version and Bitwarden.Server.Sdk
.   src/ -- open-source code, under the AGPL
.     Api/ -- application
.     Identity/ -- application
.     Events/ -- application
.     Notifications/ -- application
.     Icons/ -- application
.     Admin/ -- application
.     Billing/ -- application
.     EventsProcessor/ -- application
.     Core/ -- library: nearly all the shared code
.     SharedWeb/ -- library: start-up code for eight applications
.     Infrastructure.Dapper/ -- library: database access for SQL Server
.     Infrastructure.EntityFramework/ -- library: database access for PostgreSQL, MySQL and SQLite
.     Libraries/ -- fourteen small libraries
.     Sql/ -- the SQL Server schema: 786 .sql files
.   bitwarden_license/src/ -- code under the Bitwarden License
.     Sso/ -- application
.     Scim/ -- application
.     Commercial.Core/ -- library
.     Commercial.Infrastructure.EntityFramework/ -- library
.     Services/Pam/ -- library
.   util/ -- tools, not part of a running cloud server
.     Migrator/ -- applies SQL Server migration scripts
.     MySqlMigrations/ -- generated migrations; PostgresMigrations and SqliteMigrations sit beside it
.     Setup/ -- the installer for a self-hosted server
.     Seeder/ -- fills a development database with test data
.   test/ -- the test projects, mostly one or two per project above. bitwarden_license/test holds the rest
.   AppHost/ -- starts the whole server on a development machine
.   dev/ -- scripts and a docker-compose file for a development machine
```

The tree lists the folders worth knowing, not every folder. `src` also holds two small libraries, `HttpExtensions` and `Pam.Domain`, and `util` holds sixteen folders in all.

## A project is a folder with a `.csproj` file

A **project** is the unit the compiler builds. Its `.csproj` file plays the part of a `package.json`: it names the packages and the other projects this one may use. The **solution** file, `bitwarden-server.slnx`, is only a list of projects, so an editor can open them together.

To see what a project stands on, read the `ProjectReference` lines. These are all of them for Notifications.

```code lang=xml file="src/Notifications/Notifications.csproj, lines 24 to 29" hl=2-5
@note line=2: Four references, each to a project under `src/Libraries`. No line names `Core`, `SharedWeb` or a database project.
@note line=4: `Push.Infrastructure` is Platform's. It holds one enum that the sender and this application share.
  <ItemGroup>
    <ProjectReference Include="..\Libraries\Clients\Clients.csproj" />
    <ProjectReference Include="..\Libraries\GlobalSettingsBridge\GlobalSettingsBridge.csproj" />
    <ProjectReference Include="..\Libraries\Push.Infrastructure\Push.Infrastructure.csproj" />
    <ProjectReference Include="..\Libraries\SerilogFileLogging\SerilogFileLogging.csproj" />
  </ItemGroup>
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Notifications/Notifications.csproj) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Notifications/Notifications.csproj#L24-L29)

**Two C# words that follow from projects (FACT):**

- **`public` means any project that references this one can use it.**
- **`internal` means only this project can use it.** TypeScript has no direct match. The nearest is a symbol a package does not export.

## Inside a project: one folder per team

The big projects are split the same way. The top folders are team names, and the same names come back in every layer.

```filetree
. src/Core/ -- 101,694 lines of C#
.   AdminConsole/ -- 24,695 lines. Organizations, members, policies
.   Billing/ -- 21,175 lines
.   Auth/ -- 12,237 lines. Sign-in, two-step login, devices
.   Dirt/ -- 9,602 lines. Reports and event logs. The team is Data Insights and Reporting
.   Vault/ -- 4,742 lines. Vault items, which the code calls ciphers
.   Platform/ -- 4,424 lines. Push, mail, installations
.   KeyManagement/ -- 3,025 lines
.   Tools/ -- 2,667 lines. Send, import and export
.   Settings/ -- GlobalSettings.cs, the server's configuration
.   Constants.cs -- the list of feature flags
.   Services/ -- older shared services with no team folder
.   Models/ -- older shared models with no team folder
```

The tree shows the eight largest team folders and four shared places. `Core` has 28 top-level folders in all.

**The same team name in four layers, with Vault as the example (FACT):**

| Layer | Folder | What is in it |
|---|---|---|
| Endpoints | `src/Api/Vault` | Controllers and the request and response models |
| Rules and types | `src/Core/Vault` | Services, entities, repository interfaces |
| Database access | `src/Infrastructure.Dapper/Vault` and `src/Infrastructure.EntityFramework/Vault` | The two implementations of each repository |
| Schema | `src/Sql/dbo/Vault` | Tables and stored procedures |

**Not everything has a team folder (FACT).** 758 hand-written `.cs` files, 46,669 lines, match no team in `CODEOWNERS`. The largest share is in `Core` folders with no team name, such as `Services`, `Models`, `Utilities` and `SecretsManager`: 354 files, 17,640 lines. The rest is spread over Api (117 files), the two database projects, Admin, SharedWeb, Icons, Notifications, `src/Libraries`, `HttpExtensions` and the licensed libraries.

<!-- chapter: Core, and the plan to break it up -->

**The answer first:** `Core` is where shared code has always gone. Bitwarden decided in June 2026 to stop adding to it and to move code out a piece at a time. Today the move has started and `Core` is still about 44% of the hand-written C#.

**Why `Core` is a problem, in the words of the decision record (FACT):**

- **Almost every application depends on it.** The record says "any change to `Core` technically constitutes a change to every service".
- **Some of it has no clear owner.**
- **Its settings object knows about every feature.** One class, `GlobalSettings`, 967 lines, holds the configuration for all of them.

**What was decided (FACT).** The record is ADR 0032, "Break up the Core project", status Accepted, dated 25 June 2026. ADR stands for architecture decision record.

- **New feature code goes into its own project under `src/Libraries`.**
- **Shared infrastructure goes first.** The record calls these "Platform-level utilities" and names "push notifications, mailing, database foundations" as the ones to move out early, "since many features will depend on them".
- **Some shared set-up moves into `Bitwarden.Server.Sdk` instead.**
- **Existing code moves when a team is already working on it.** There is no big migration project.
- **The stated goal:** "The long-term goal is to eliminate `Core` entirely."

Read the record: [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0032-break-up-core.md)

## The fourteen libraries today

```filetree
. src/Libraries/
.   LIBRARY.md -- the rules a library follows
.   MailDelivery/ -- sends one email through a provider. Platform's. 1,546 lines
.   Push.Infrastructure/ -- one enum shared by the push sender and Notifications. Platform's. 24 lines
.   Subscriptions.Organization/ -- the largest, 2,865 lines
.   Subscriptions.User/
.   Invoicing/
.   OrganizationAuthorization/
.   OrganizationKeys/
.   CurrentUser/
.   Clients/
.   Data/
.   ExceptionHandling/
.   GlobalSettingsBridge/ -- fills a few options classes from the `globalSettings` configuration section, in place of the `GlobalSettings` object
.   SerilogFileLogging/
.   SsrfProtection/ -- stops the server from being tricked into calling private addresses
```

The fourteen hold 8,047 lines of C# together (FACT). `Core` holds 101,694.

**The rules in `LIBRARY.md`, in short (FACT):**

- **Everything in a library is `internal` unless there is a reason.** The file says the smallest reasonable public surface is two methods: `AddFoo(...)`, which registers the library, and `MapFooEndpoints(...)`, which attaches its HTTP endpoints.
- **A library takes its own small settings class.** It does not read the big `GlobalSettings`.
- **A reference to `Core` is allowed for now, and counted as debt.** The file says: "Treat every `Core` reference as a debt entry, not a permanent choice."

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Libraries/LIBRARY.md)

**What this means when you read server code (INFERENCE):**

- **Two styles sit side by side.** Older code is a class in `Core` with a matching interface. Newer code is a small project that an application switches on with an `AddFoo` method, and sometimes a `MapFooEndpoints` method for its routes. [Life of one request](4-1-request-life.md) shows both.
- **A namespace does not tell you the project.** Code that moved out of `Core` often kept its `Bit.Core...` namespace, which the record allows. Search by file name, not by namespace.
- **Platform's server code is the part most likely to move.** Mail delivery has already left `Core`. The push sender and the mail builder are still in `src/Core/Platform`.

<!-- chapter: How much of the server you need -->

**The answer first (INFERENCE):** very little of its inside, and most of its edge. Someone working on the clients needs to know what is on the other end of five connections, be able to read one controller, and know where five kinds of thing are defined. That is a few thousand lines out of about 230,000.

This chapter is a judgement. It is built from the facts on the seven server pages, and nothing in Bitwarden's docs says it. Page [1.4 Teams, and who owns what](1-4-teams-and-ownership.md) gives the same answer in shorter form.

**Three facts behind the answer:**

- **The server cannot read a vault.** Encryption, decryption, local state and the SDK all run on the device. The server checks who is asking, stores what it is given and passes messages on. Most of Platform's client code has no server half at all.
- **Platform owns 2.7% of the server's hand-written C#.** Any change outside that slice is reviewed by another team, or falls in a file that `CODEOWNERS` gives to no team.
- **The client-side code that does talk to the server is mostly Platform's.** The address list, the config service, the sync service and the server notifications service all sit in `libs/common/src/platform` in the clients repository (FACT).

## Learn these

These are the places where client code and server code are two halves of one thing. Each is a page.

| What | Why it matters on the client side | Page |
|---|---|---|
| **The five applications a client calls** | Every network bug starts with "which of the five was that?" | This page, "The map" |
| **`GET /config`** | The client's config service reads it. It carries feature flag values, the server's version and its addresses. | [4.4](4-4-config-and-flags.md) |
| **Feature flags** | A flag is a string on the server and the same string on the client. Client code checks flags every day. | [4.4](4-4-config-and-flags.md) |
| **Push and live notifications** | The server's push code and the clients' notification services are both Platform's. This is the one feature where you may change both sides. | [4.3](4-3-push-and-notifications.md) |
| **The token, and what a 401 or 403 means** | Every request carries a token from Identity. Knowing what is in it explains most "why was this refused" questions. | [4.1](4-1-request-life.md), chapters "The token" and "Errors and response shapes" |
| **Cloud and self-hosted** | Every client must work against both, and they differ in addresses, flags and push. | [4.6](4-6-cloud-self-hosted-licensed.md), first four chapters |

**One reading skill goes with this list (INFERENCE):** open a controller, find the method for a route, and read its request and response models. That is how you confirm what a client call sends and gets back. [Life of one request](4-1-request-life.md) teaches it, with a table that maps each piece of C# to TypeScript.

## Read once

Worth one pass so the words are familiar. Come back when a task needs them.

- **The rest of the request's path.** Filters, services, repositories. [4.1](4-1-request-life.md).
- **The two data access paths.** You need this the first time you add a column or a table, because the change is written for four database engines. [4.2](4-2-data-and-migrations.md).
- **Mail.** Platform owns delivery, so a mail bug may land on the team. [4.5](4-5-mail.md).
- **The plan to break up `Core`.** It explains why new server code looks different from old. The previous chapter.

## Skip until a task sends you there

- **Billing, Admin, Sso and Scim.** Other teams' products. None of them is in the clients' list of server addresses.
- **The team folders other than Platform.** AdminConsole, Auth, Billing, Vault, Tools and the rest. Read one controller when you need to know what an endpoint returns, and stop there.
- **The SQL.** 635 stored procedures, owned by database operations and the feature teams.
- **The generated migrations.** Three projects of machine-written code, more than half a million lines each.
- **Licensing.** Which code is under which licence, and the signed licence file. [4.6](4-6-cloud-self-hosted-licensed.md) has it when you need it.

## When client work needs a server change

Examples of the small server changes that client-side work brings with it (INFERENCE, from where each thing is defined):

| You want to | The server change | Who reviews it |
|---|---|---|
| Put client code behind a new feature flag | One line in `src/Core/Constants.cs` | No team is named for that file |
| Send a new kind of push message | One entry in `PushType.cs`, plus the code that sends it | `PushType.cs` is left without an owner on purpose, so no Platform review is needed. The sending code belongs to the feature's team. |
| Tell the clients one more fact before sign-in | A property on the config response | No team is named for the config endpoint |
| Call a new endpoint | A controller method, in the feature team's folder | That team |

The first three are covered step by step on pages [4.4](4-4-config-and-flags.md) and [4.3](4-3-push-and-notifications.md).

<!-- chapter: What Platform owns -->

**The answer first:** four things that run on the server, three tools, and the main build and test workflows. On GitHub the team is `@bitwarden/team-platform-dev`.

A `CODEOWNERS` file maps paths to teams. GitHub asks the named team to review any change to a matching file. When several lines match a file, the last one wins. This is Platform's block.

```code lang=text file=".github/CODEOWNERS, lines 107 to 121" hl=9,15
@note line=4: This workflow file is no longer in the repository. The line is left over.
@note line=9: The rule that does most of the work. Any file or folder with "Platform" in its name, at any depth.
@note line=14: A typo in the source. It is quoted as written.
@note line=15: A path with no team after it. This takes the file back out of the rule on line 9, so anyone can add a push type.
# Platform team
.github/workflows/build.yml @bitwarden/team-platform-dev
.github/workflows/build_target.yml @bitwarden/team-platform-dev
.github/workflows/cleanup-after-pr.yml @bitwarden/team-platform-dev
.github/workflows/cleanup-rc-branch.yml @bitwarden/team-platform-dev
.github/workflows/repository-management.yml @bitwarden/team-platform-dev
.github/workflows/test-database.yml @bitwarden/team-platform-dev
.github/workflows/test.yml @bitwarden/team-platform-dev
**/*Platform* @bitwarden/team-platform-dev
src/Libraries/Push.Infrastructure @bitwarden/team-platform-dev
src/Libraries/MailDelivery @bitwarden/team-platform-dev
test/Libraries/MailDelivery.Test @bitwarden/team-platform-dev

# The PushType enum is expected to be editted by anyone without need for Platform review
src/Core/Platform/Push/PushType.cs
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/CODEOWNERS) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/CODEOWNERS#L107-L121)

Three more lines, higher in the same file, give Platform the tools: `util/Migrator/**` (line 16), `util/MsSqlMigratorUtility/**` (line 27) and `util/Setup/**` (line 28, shared with `@bitwarden/dept-shot`).

**Where those rules land (FACT):**

```filetree
. server/
.   src/Api/Platform/ -- three controllers: installations, push, and the SSO cookie vendor
.   src/Core/Platform/
.     Installations/ -- the record of each self-hosted server
.     Mail/ -- both ways to build an email: the older mail service and the newer Mailer
.     Push/ -- sends push notifications. PushType.cs in here is open to every team
.     PushRegistration/ -- tells the push provider which device belongs to which user
.   src/Infrastructure.Dapper/Platform/ -- database access for installations, SQL Server
.   src/Infrastructure.EntityFramework/Platform/ -- the same, for the other engines
.   src/Sql/dbo/Platform/ -- the Installation table, its view and four stored procedures
.   src/Libraries/MailDelivery/ -- hands one email to a provider
.   src/Libraries/Push.Infrastructure/ -- one shared enum
.   util/Migrator/ -- the program that applies SQL Server migration scripts
.   util/MsSqlMigratorUtility/ -- a command-line wrapper around the Migrator
.   util/Setup/ -- the installer for a self-hosted server, shared with dept-shot
.   .github/workflows/ -- build.yml, test.yml, test-database.yml and three more
```

**The four things, in one line each:**

- **Push.** Tells a user's other devices that something changed. [4.3](4-3-push-and-notifications.md).
- **Mail delivery, and the newer mail builder.** [4.5](4-5-mail.md).
- **Installations.** Each self-hosted server registers with Bitwarden's cloud and gets an id and a key. [4.6](4-6-cloud-self-hosted-licensed.md).
- **The SSO cookie vendor.** One endpoint, marked self-hosted only. It reads an SSO cookie, which may be split into shards, and redirects to a `bitwarden://` link that carries the cookie value. This description is from the comments in the controller; the flow was not traced.

## How big the slice is

| Measure | Platform | Whole | Share |
|---|---|---|---|
| Hand-written C# in `src` and `bitwarden_license/src` | 69 files, 6,343 lines | 3,471 files, 231,804 lines | 2.7% |
| `src/Core` only | 4,310 lines | 101,694 lines | 4.2% |
| `src/Libraries` only | 1,570 lines in 2 libraries | 8,047 lines in 14 | 19.5% |

**How this was counted (FACT):** every tracked `.cs` file under the two folders was matched against `CODEOWNERS`, last matching line wins, and the lines of files that name Platform were added up. Tests and the tools under `util` are outside this count. The 6,343 lines are 4,310 in `src/Core`, 1,570 in the two libraries, 407 in `src/Api/Platform` and 56 in the two database projects.

**Page 1.4 gives 0.6% for the same question, and the two numbers measure different things (FACT).** That number divides by the source lines of every tracked file in the repository, which includes SQL, Markdown, tests and the generated migrations. The generated migrations alone are over 1.5 million lines. The 2.7% here divides by hand-written production C# only.

## What sounds like Platform's and is not

These are server parts that client-side platform code depends on directly, and `CODEOWNERS` gives none of them to Platform (FACT).

| Path | What it is | Owner in `CODEOWNERS` |
|---|---|---|
| `src/Api/Controllers/ConfigController.cs` | The `GET /config` endpoint | No team named |
| `src/Core/Constants.cs` | The list of feature flags | No team named |
| `src/Core/Settings/GlobalSettings.cs` | The server's configuration | No team named |
| `src/SharedWeb` | Start-up code for eight applications | No team named |
| `src/Notifications` | The application that holds the live connections | No team named for its code |
| `src/Icons` | The icons application | No team named for its code |
| `src/Api/Controllers/DevicesController.cs` | Where a device registers for push | Auth |
| `AppHost` | Starts the server on a development machine | Billing and the tech leads, jointly |

**Who looks after the unowned ones in practice is not written down (INFERENCE).** Notifications is the other half of Platform's push code, so Platform is the likely answer for it. For the rest, ask.

**In the clients repository the picture is the opposite (FACT).** There the config service, the address list, sync and server notifications are all under `libs/common/src/platform`, which is Platform's.

<!-- chapter: Finding things -->

**The answer first:** almost everything can be found with a text search for the right kind of string. This table says which string.

| You have | Search for | Where it will be |
|---|---|---|
| A URL path, for example `/api/ciphers/{id}` | `[Route("ciphers")]` | A controller in `src/Api`. The first part of the path, `/api`, is the application and is not in the code. |
| A URL path that no `[Route]` matches | `MapGroup("/` in `src/Api/Startup.cs` | Newer endpoints are not in controllers. `Startup.cs` mounts each group, and the endpoints are in a `Map...Endpoints` method, mostly under `src/Libraries`. |
| A feature flag key, for example `my-feature` | The quoted string | `src/Core/Constants.cs` on the server, `feature-flag.enum.ts` in the clients |
| A setting from an environment file, for example `globalSettings__selfHosted` | `SelfHosted` | A property in `src/Core/Settings/GlobalSettings.cs`. Two underscores are one level of nesting. |
| A stored procedure name, for example `Cipher_ReadByOrganizationId` | The name | A `.sql` file under `src/Sql/dbo`, and a repository under `src/Infrastructure.Dapper` that calls it. The four basic ones (`_Create`, `_ReadById`, `_Update`, `_DeleteById`) are the exception: one shared base class builds those names from the table name, so the search finds only the `.sql` file. |
| An interface, for example `IPushNotificationService` | `class .* : IPushNotificationService`, or the `Add...` method that registers it | The implementation, usually in the same folder as the interface |
| An error message from a response | The quoted text | A `throw new BadRequestException("...")` in a service or command |
| The owner of a file | The path | `.github/CODEOWNERS`. Read from the bottom up: the last matching line wins. |

The examples in the left column are examples of the form, not a list of what exists.

**Two habits that save time (INFERENCE):**

- **Start from `Startup.cs`, not from `Program.cs`.** To learn what an application can do, read the `services.Add...` lines in `ConfigureServices`. Each one is a feature being switched on.
- **Follow `Add...` methods to find implementations.** C# code asks for an interface and never names the class. The `Add...` method is where the two are tied together.

**Running the server (FACT, not done for these pages):** Bitwarden's setup guide starts the server on a development machine through the `AppHost` project, which uses a Microsoft tool named .NET Aspire to start the database, the storage emulators and the applications together. [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md) lists the ports and the settings for running it as a self-hosted server.

<!-- chapter: Docs, gaps and commits -->

## Where to read more

- **Bitwarden's server architecture docs:** [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/server/index.md)
- **ADR 0032, the decision to break up `Core`:** [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0032-break-up-core.md)
- **Bitwarden's guide to running the server on a development machine:** [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/server/guide.md)
- **The solution file, for the full list of projects:** [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/bitwarden-server.slnx)
- **The whole set of pages:** [Start here](0-start-here.md) · [The clients: a map](2-0-clients-map.md) · [The Rust SDK: a map](3-0-sdk-map.md)

## Where the docs and the code differ

| The docs say | The code today | Which to trust |
|---|---|---|
| ADR 0032: a library that grows into its own service moves to `src/Services/[Name]`. | No application has moved. All eight open-source ones are at `src/<Name>`. The only top-level `Services` folder of the kind the record describes is `bitwarden_license/src/Services/Pam`, and it holds a library. | The code. The record describes where things are going. |
| ADR 0032: new libraries "should not depend on" `Core`. | Five of the fourteen still reference `Core`. `LIBRARY.md` allows it for now and calls each one debt. | Both. The rule is the aim; the exception is written down. |
| The architecture docs describe commands and queries: one small class per action. | Newer code follows this. Three large older classes remain and are still used: `CipherService`, `OrganizationService`, `UserService`. | The code, file by file. [4.1](4-1-request-life.md) shows both styles. |
| The messaging docs describe a transactional outbox for sending messages between services. | A text search of `src` and `bitwarden_license/src` for "outbox" finds nothing. | The code. The doc describes a target. |
| The API standards doc says no service implements the standards yet. | Consistent with the code. | Both. |
| `CODEOWNERS` gives Platform a workflow named `cleanup-after-pr.yml`. | The file does not exist. | The code. The line is left over. |

## Not checked

- **Nothing was run.** No application was started and no project was built.
- **`Bitwarden.Server.Sdk`.** It is a package, not source in this repository. What `UseBitwardenSdk()` sets up is described on [4.4](4-4-config-and-flags.md) only as far as the server's own code shows. Whether it also sets up logging was not confirmed.
- **How the ten applications are deployed in Bitwarden's cloud.** That is not in these repositories.
- **Whether a client ever calls Admin, Billing, Sso or Scim directly.** The claim that it does not rests on the address list in the clients repository, which has no entry for Admin, Billing or Sso. It has a Scim address, which the web app's admin console shows to an administrator.
- **The mobile apps.** They are in other repositories and were not read.
- **GitHub's own evaluation of `CODEOWNERS`.** The ownership numbers come from a matcher written for these pages, with case-sensitive matching and last-line-wins.
- **Who reviews files that no `CODEOWNERS` line names.** Branch protection settings are not in the repository.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `bitwarden/sdk-internal` | `3bc96009` | 11 Dec 2026 (read for [4.4](4-4-config-and-flags.md) only) |
