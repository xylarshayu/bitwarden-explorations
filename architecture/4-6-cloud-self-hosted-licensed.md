---
title: "The server: cloud, self-hosted and licensed code"
objective: One codebase runs in Bitwarden's cloud and on a customer's own machine. This page shows what one setting changes, what a self-hosted server is made of, what it still asks Bitwarden's cloud, and which code sits under a second licence.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: Start here -->

Bitwarden runs the server itself, as a service at `bitwarden.com`. That is **the cloud**. A customer can also download the same server and run it on their own machine. That is **self-hosted**. Both are built from this one repository.

**The short version:**

- **One setting decides which of the two a server is (FACT).** It is `GlobalSettings.SelfHosted`, a true-or-false value read at startup. No separate build exists for self-hosted.
- **The setting swaps what is behind the code, not the code (FACT).** In the cloud, the server uses Azure services for queues, files and phone notifications. Self-hosted, it uses one database and one folder on disk.
- **A self-hosted server is a set of containers behind one web server (FACT).** The web server is nginx. It is the only part that listens on a public port, and it sends each request to the right application by the first part of the path.
- **About 130 endpoints work in only one of the two (FACT for the 69 attributes; the endpoint total is an approximate count).** An attribute checks the setting. It is used 69 times, and 17 of those uses sit on a whole controller and cover every endpoint in it. In Api and Identity the wrong side gets an HTTP 400 with a short message.
- **A self-hosted server still talks to Bitwarden's cloud in a few named cases (FACT).** Checking its installation id when it is installed, sending notifications to phones, and, when cloud communication is turned on, fetching licence updates and syncing Families sponsorships. The Admin application also asks `selfhost.bitwarden.com` for the latest version.
- **"Licence" means two different things here (FACT).** One is the licence on the source code. The other is a signed file that a paying self-hosted customer uploads to unlock paid features. This page keeps them apart.
- **Most of the server is under the AGPL v3.0. One folder is not (FACT).** The folder `bitwarden_license` holds five projects under the Bitwarden License v1.0, which the licence FAQ calls a "source available" license.
- **A build without that folder is possible, with a compile-time symbol named `OSS` (FACT).** Nothing in the repository's automation builds it that way (INFERENCE).

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts. Nothing on this page was run: no server was installed, in either form. How Bitwarden's own cloud is deployed is not in these repositories, so every statement about the cloud is about what the code does when the setting is off.
```

```callout tone=decision title="If you only work on the clients"
Four things on this page reach the clients. The rest is background.

- **A self-hosted server has one address.** The client adds `/api`, `/identity`, `/notifications`, `/events` and `/icons` to it. The cloud has one host name per application. See "What a self-hosted server is made of".
- **Some endpoints of Api and Identity answer 400 on one side.** The message is "Only allowed when self hosted." or "Only allowed when not self hosted." See "The switch in the code".
- **A self-hosted server never asks LaunchDarkly.** Its feature flags come from values in the server's code or its configuration. A flag turned on in LaunchDarkly does not reach self-hosted servers. See [Config and feature flags](4-4-config-and-flags.md).
- **The clients have the same two-licence split.** The clients repository has its own `bitwarden_license` folder. See "Licensed code".
```

**The other server pages:** [The server map](4-0-server-map.md) · [Life of one request](4-1-request-life.md) · [Data access and migrations](4-2-data-and-migrations.md) · [Push and live notifications](4-3-push-and-notifications.md) · [Config and feature flags](4-4-config-and-flags.md) · [Mail](4-5-mail.md)

<!-- chapter: One server, two places to run it -->

The figure shows the same server twice. The switch is **Self-hosted**: on is a server installed by a customer, off is Bitwarden's cloud.

```stepper figure=figures/4-two-homes.svg title="One server, two places to run it"
switch: Self-hosted
code: client Clients libs/common/src/platform/services/default-environment.service.ts | where a client keeps the server's addresses
code: nginx Server util/Setup/Templates/NginxConfig.hbs | the routes of a self-hosted install
code: apps Server util/Setup/Templates/DockerCompose.hbs | the containers of a self-hosted install
code: db Server src/SharedWeb/Utilities/ServiceCollectionExtensions.cs | where the database and the stores are chosen
code: disk Server src/Core/Settings/GlobalSettings.cs | where the folder paths are built
code: relay Server src/Core/Platform/Push/Engines/RelayPushEngine.cs | sends a push to Bitwarden's cloud
code: hubs Server src/Core/Platform/Push/PushServiceCollectionExtensions.cs | where the push route is chosen
code: ld Server src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs | turns LaunchDarkly off when self-hosted
code: extra Server src/Billing/Startup.cs | the Billing application

# The same applications, built from the same code
parts: client apps
key: The server is ten small web applications. Which ones run, and what they store their data in, depends on one setting.
changed: Nothing yet.

The ten are Api, Identity, Notifications, Events, Icons, Admin, Sso, Scim, Billing and EventsProcessor. [The server map](4-0-server-map.md) says what each one does.

# Self-hosted: nginx is the only door
needs: switch
parts: client e-in nginx e-route apps
key: A self-hosted server has one address. nginx receives every request and passes it to an application by the first part of the path, for example `/api/` or `/identity`.
changed: The request is inside the right application.

Each application listens on port 5000 inside its own container. Only nginx is reachable from outside (FACT, the install template).

# Cloud: each application has its own address
off: Self-hosted: nginx is the only door
parts: client e-direct apps
key: In the cloud, a client calls `api.bitwarden.com`, `identity.bitwarden.com`, `notifications.bitwarden.com` and so on. The list is built into the clients.
changed: The request is inside the right application.

What stands in front of the applications in Bitwarden's cloud is not in the repository. The figure draws nothing there.

# One database and one folder hold everything
needs: switch
parts: apps e-db db e-disk disk
key: Vault data, the event log, login grants and the cache all go into one database. Files go into `/etc/bitwarden`.
changed: The data is stored on the customer's machine.

The standard install starts SQL Server in a container, unless the operator turns that off and points the server at a SQL Server of their own. The smaller "lite" install can also use PostgreSQL, MySQL or MariaDB, or SQLite.

# A database, plus Azure storage for the rest
off: One database and one folder hold everything
parts: apps e-db db e-azure azure
key: The cloud keeps vault data in SQL Server. Queues, files, the event log and login grants each go to a different Azure storage service.
changed: The data is stored in the database and in Azure.

Examples: emails waiting to be sent sit in an Azure Storage queue, attachments in Azure Blob storage, the event log in Azure Table storage.

# Phone notifications leave through Bitwarden's cloud
needs: switch
parts: apps e-relay relay
key: A self-hosted server does not send to phones itself. It sends each notification to Bitwarden's cloud, which passes it on.
changed: Bitwarden's cloud has a small message: a type, some ids and the device to wake.

[Push and live notifications](4-3-push-and-notifications.md) follows this path end to end and shows what the message holds.

# Phone notifications go to Azure Notification Hubs
off: Phone notifications leave through Bitwarden's cloud
parts: apps e-hub hubs
key: The cloud sends phone notifications to Azure Notification Hubs, which hands them to Apple and Google.
changed: Notification Hubs has the message.

The cloud also receives the relayed notifications of every self-hosted server and sends them the same way.

# Two applications are not installed, and flags are fixed
needs: switch
parts: apps missing
key: A self-hosted install has no Billing and no EventsProcessor. It never contacts LaunchDarkly, the service that holds feature flag values.
changed: Nothing. These are the gaps.

Scim is installed only if the operator turns it on. So a self-hosted server runs seven or eight of the ten.

# Cloud only: Billing, EventsProcessor and LaunchDarkly
off: Two applications are not installed, and flags are fixed
parts: extra e-ld ld
key: Billing receives payment events from Stripe and others. EventsProcessor writes the event log from a queue. LaunchDarkly supplies feature flag values.
changed: Nothing. These exist only on this side.

That the cloud runs all ten applications is an INFERENCE: the repository builds a container image for each, and the cloud's deployment is not in it.
```

**What the figure leaves out (FACT unless marked):**

- **Three more containers of a self-hosted install.** `web` serves the web vault, `attachments` serves the files of Send (Bitwarden's feature for sharing a file or text by link), and `mssql` is the database, when the built-in one is used. An optional `key-connector` comes from another repository.
- **Mail.** Both sides send mail through a provider outside the server. See [Mail](4-5-mail.md).
- **Redis.** The cloud can use Redis as a cache and to connect several Notifications instances. A self-hosted server uses the database as its cache.
- **Payment providers.** Stripe, Braintree and others are called only from the cloud (INFERENCE: a self-hosted install has no Billing application, and the billing calls were not traced one by one).

<!-- chapter: The switch in the code -->

## Where the setting comes from

`GlobalSettings` is the class that holds the server's configuration. One of its properties is the switch:

```code lang=csharp file="src/Core/Settings/GlobalSettings.cs, lines 28 to 29"
@note line=1: `{ get; set; }` declares a property with a default getter and setter. A `bool` with no initial value is `false`, so a server is "cloud" unless told otherwise.
@note line=2: Marks the smaller one-container install, "Bitwarden lite" (the code reports it as the "lite" flavour). It is set outside this repository.
    public bool SelfHosted { get; set; }
    public bool LiteDeployment { get; set; }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Settings/GlobalSettings.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Settings/GlobalSettings.cs#L28-L29)

The installer for self-hosted servers writes a file of environment variables. The value is in its first lines:

```code lang=csharp file="util/Setup/EnvironmentFileBuilder.cs, lines 21 to 27" hl=4,6
@note line=1: A dictionary literal. `["key"] = "value"` sets one entry.
@note line=4: Two underscores stand for a level of nesting: this sets `globalSettings.selfHosted`.
@note line=6: Where phone notifications are sent. The code has no default for this value; the installer supplies it.
        _globalValues = new Dictionary<string, string>
        {
            ["ASPNETCORE_ENVIRONMENT"] = "Production",
            ["globalSettings__selfHosted"] = "true",
            ["globalSettings__baseServiceUri__vault"] = "http://localhost",
            ["globalSettings__pushRelayBaseUri"] = "https://push.bitwarden.com",
        };
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/Setup/EnvironmentFileBuilder.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/Setup/EnvironmentFileBuilder.cs#L21-L27)

## Three ways the code uses it

**1. At startup, to pick an implementation.** This is the most common use. The server asks for a thing by its interface, and startup code decides which class answers.

```code lang=csharp file="src/SharedWeb/Utilities/ServiceCollectionExtensions.cs, lines 99 to 117" hl=1,10,12,16-18
@note line=1: The database engine is a second, separate setting. SQL Server gets the hand-written data access code (Dapper). Every other engine gets Entity Framework.
@note line=12: `AddSingleton<Interface, Class>()` means: whenever code asks for this interface, give it one shared instance of this class. "Noop", short for no operation, is the usual programming name for a class that does nothing.
@note line=16: The event log, in Azure Table storage.
@note line=18: Login grants, in Azure Cosmos DB.
        if (provider != SupportedDatabaseProviders.SqlServer)
        {
            services.AddPasswordManagerEFRepositories(globalSettings.SelfHosted);
        }
        else
        {
            services.AddDapperRepositories(globalSettings.SelfHosted);
        }

        if (globalSettings.SelfHosted)
        {
            services.AddSingleton<IInstallationDeviceRepository, NoopRepos.InstallationDeviceRepository>();
        }
        else
        {
            services.AddSingleton<IEventRepository, TableStorageRepos.EventRepository>();
            services.AddSingleton<IInstallationDeviceRepository, TableStorageRepos.InstallationDeviceRepository>();
            services.AddKeyedSingleton<IGrantRepository, Core.Auth.Repositories.Cosmos.GrantRepository>("cosmos");
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs#L99-L117)

The two data access paths in the first lines are the subject of [Data access and migrations](4-2-data-and-migrations.md).

**2. On an endpoint, to refuse one side.** An attribute is a label in square brackets above a class or method. This one runs before the endpoint's code:

```code lang=csharp file="src/Core/Utilities/SelfHostedAttribute.cs, lines 8 to 25" hl=11,15
@note line=1: `: ActionFilterAttribute` means "extends". A filter is code the framework runs around an endpoint.
@note line=6: Runs before the endpoint's own method.
@note line=11: Api and Identity turn a `BadRequestException` into an HTTP 400 response with this message.
public class SelfHostedAttribute : ActionFilterAttribute
{
    public bool SelfHostedOnly { get; set; }
    public bool NotSelfHostedOnly { get; set; }

    public override void OnActionExecuting(ActionExecutingContext context)
    {
        var globalSettings = context.HttpContext.RequestServices.GetRequiredService<GlobalSettings>();
        if (SelfHostedOnly && !globalSettings.SelfHosted)
        {
            throw new BadRequestException("Only allowed when self hosted.");
        }
        else if (NotSelfHostedOnly && globalSettings.SelfHosted)
        {
            throw new BadRequestException("Only allowed when not self hosted.");
        }
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Utilities/SelfHostedAttribute.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Utilities/SelfHostedAttribute.cs#L8-L25)

- **It is written `[SelfHosted(NotSelfHostedOnly = true)]` or `[SelfHosted(SelfHostedOnly = true)]` (FACT).** The first form is used 58 times under `src`, the second 11 times (counted with `grep`).
- **The route still exists on the wrong side (FACT).** The request is matched and the filter throws. In Api and Identity the caller gets 400, not 404.
- **Admin and Billing do not turn the exception into a 400 (FACT).** They only log it, so the request fails with an error page or a server error. 18 of the 69 uses are in those two applications.
- **69 uses are not 69 endpoints (FACT).** 17 of the uses are on a controller class and cover every method in it. Example: `PushController` carries one attribute for its five endpoints. Counting methods gives about 130 endpoints, and that total is approximate.
- **Example, cloud only:** the endpoints under `/push` that receive relayed notifications from self-hosted servers.
- **Example, self-hosted only:** the endpoint where an administrator uploads the organization's licence file.

**3. In settings, to fill in addresses and folders.** When no explicit value is configured, a self-hosted server works out its own:

```code lang=csharp file="src/Core/Settings/GlobalSettings.cs, lines 140 to 151" hl=9,11
@note line=9: In the cloud there is no guess. Every address must be configured.
@note line=11: `name` is a container name such as `api` or `identity`. Inside a self-hosted install the applications reach each other this way.
    public string BuildInternalUri(string explicitValue, string name)
    {
        if (!string.IsNullOrWhiteSpace(explicitValue))
        {
            return explicitValue;
        }
        if (!SelfHosted)
        {
            return null;
        }
        return string.Format(CultureInfo.InvariantCulture, "http://{0}:5000", name);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Settings/GlobalSettings.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Settings/GlobalSettings.cs#L140-L151)

Two methods next to it do the same for public addresses (`<vault address>/<name>`) and for folders (`/etc/bitwarden` plus a suffix).

**How widespread it is (FACT, counted with `grep`):** the setting is read, as `.SelfHosted`, on 130 lines in 77 C# files under `src`. The text `SelfHosted` appears on 292 lines in 127 files, which also counts names such as `SelfHostedOrganizationLicensesController`.

## What changes, side by side

FACT for the "self-hosted" column and for what the code does when the setting is off. That Bitwarden's cloud is configured to use each Azure service is INFERENCE.

| What | Cloud | Self-hosted |
|---|---|---|
| Main database | SQL Server | SQL Server in the standard install; a choice of four engines in lite |
| Event log | Azure Table storage, written by EventsProcessor from a queue | A table in the main database (INFERENCE for the table) |
| Login grants | Azure Cosmos DB | The main database (INFERENCE) |
| Attachments and Send files | Azure Blob storage | A folder, `/etc/bitwarden/core/attachments` |
| Phone notifications | Azure Notification Hubs | Relayed through Bitwarden's cloud |
| Live notifications to web and desktop | A queue that the Notifications application reads | A direct HTTP call to the Notifications application |
| Mail queue | An Azure Storage queue, for seven kinds of email, most of them sent in bulk | None. Mail is sent at once. |
| Feature flags | LaunchDarkly | Values from the code or the configuration. The LaunchDarkly key is cleared at startup. |
| Request rate limits | On | Off |
| Payments | Stripe and others, through the Billing application | Not installed |
| Licence | The cloud signs licence files | The server only checks them |
| Database changes on upgrade | Not run by the Admin application | The Admin application runs them when it starts |

<!-- chapter: What a self-hosted server is made of -->

There are two ways to install a self-hosted server. Both run the same application code.

| | Standard install | Bitwarden lite |
|---|---|---|
| Shape | One container per application, started together with Docker Compose | One container that runs all the applications |
| Built from | This repository, `util/Setup` | Another repository, `bitwarden/self-host` |
| Database | SQL Server, in its own container | SQL Server, PostgreSQL, MySQL or MariaDB, or SQLite |
| Applications | Api, Identity, Sso, Admin, Icons, Notifications, Events; Scim if enabled | Api, Identity, Admin, Icons, Notifications by default; Events, Scim and Sso can be enabled |

The lite column was read from `bitwarden/self-host` at commit `7b1587fa2db6`, not from the three repositories this page is built on, and was not re-checked.

## The installer

`util/Setup` is a small command-line program. It builds nothing. It asks a few questions and writes configuration files from templates.

```filetree
. util/Setup/ -- the installer for the standard install
.   Program.cs -- the commands: install, update, printenv
.   EnvironmentFileBuilder.cs -- writes the environment files, including selfHosted=true
.   Templates/
.     DockerCompose.hbs -- the list of containers
.     NginxConfig.hbs -- the routes
.     EnvironmentFile.hbs -- the shape of an environment file
.     AppId.hbs -- app-id.json, a small file used by two-step login with security keys
```

**What `install` does, in order (FACT):**

1. **It asks for an installation id and key.** The operator gets them from a form at `bitwarden.com/host`.
2. **It asks Bitwarden's cloud whether the id is valid.** If the cloud does not know the id, or has disabled it, the install stops.
3. **It creates certificates, the nginx routes, the environment files and the container list.** Secrets such as the key that lets the applications trust each other are generated at random here.

## The routes

A client needs only one address for a self-hosted server. nginx does the rest (FACT, `NginxConfig.hbs`):

| Path | Goes to | Path prefix |
|---|---|---|
| `/` | the web vault | |
| `/api/` | Api | removed before the application sees it |
| `/identity` | Identity | kept |
| `/notifications/` | Notifications | removed |
| `/events/` | Events | removed |
| `/icons/` | Icons | removed |
| `/admin` | Admin | kept |
| `/sso` | Sso | kept |
| `/scim/` | Scim, if enabled | removed |
| `/attachments/send/` | the files of Send | |
| `/attachments/` (anything else) | nothing: 404 | |

- **"Removed" and "kept" are an INFERENCE from how nginx treats a trailing slash** in its `proxy_pass` lines.
- **Vault attachments no longer have a public path (FACT).** A change dated 4 December 2026 ([pull request #9052](https://github.com/bitwarden/server/pull/9052)) left only Send files there. The template's comment says vault attachments "are downloaded through the API".

**The client side of the same table (FACT, the clients repository).** When a user enters one server address, the client builds the others by adding a suffix:

```code lang=ts file="clients: libs/common/src/platform/services/default-environment.service.ts, lines 476 to 491" hl=6-7,11-12
@note line=2: An explicit address for this one service wins.
@note line=6: One base address: add `/api`, `/identity`, `/notifications`, `/events` or `/icons`.
@note line=15: Otherwise, the US cloud.
  private getUrl(key: keyof Urls, baseSuffix: string) {
    if (this.urls[key] != null) {
      return this.urls[key];
    }

    if (this.urls.base) {
      return this.urls.base + baseSuffix;
    }

    // For self-hosted environments, try to use webVault URL as base before falling back to production
    if (this.region === Region.SelfHosted && this.urls.webVault) {
      return this.urls.webVault + baseSuffix;
    }

    return DEFAULT_REGION_CONFIG.urls[key];
  }
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/default-environment.service.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/default-environment.service.ts#L476-L491)

**How a client knows which kind of server it has (FACT, the clients repository):**

- **The web vault is told when it is built.** A self-hosted web vault is a separate build with `ENV=selfhosted`.
- **The other clients go by the chosen region.** `isCloud()` is true unless the user picked "Self-hosted" and typed an address.
- **`GET /config` does not say "self-hosted" outright.** It returns the server's version, its addresses and its flag values. See [Config and feature flags](4-4-config-and-flags.md).

<!-- chapter: What a self-hosted server still asks Bitwarden -->

A self-hosted server holds its own data. It still contacts Bitwarden's cloud in a few named cases.

## The installation

An **installation** is the cloud's record of one self-hosted server: an id, a secret key, an email address and an "enabled" flag. The code calls it `Installation`, and the Platform team owns it.

- **The cloud creates it (FACT).** `POST /installations` on the cloud's Api. The operator gets an id and key from a form at `bitwarden.com/host`. (INFERENCE: the form calls that endpoint. The form is not in these repositories.)
- **The self-hosted server stores the id and key in its settings (FACT).** A self-hosted server with no installation id refuses to start.
- **The id and key work as a login for the server itself (FACT).** With them, a self-hosted server gets a token from the cloud's Identity application, valid for 24 hours.

```code lang=csharp file="src/Identity/IdentityServer/ClientProviders/InstallationClientProvider.cs, lines 34 to 52" hl=3,5,8-10,12
@note line=1: An object initializer: `new Client { A = 1, B = 2 }` creates the object and sets its properties.
@note line=3: `$"..."` is string interpolation, like a template literal.
@note line=5: The key is the secret. The cloud compares hashes.
@note line=8: The only three things this token may be used for.
@note line=12: "Client credentials" is the OAuth way for a program, not a person, to log in.
@note line=13: 24 hours, in seconds.
        return new Client
        {
            ClientId = $"installation.{installation.Id}",
            RequireClientSecret = true,
            ClientSecrets = { new Secret(installation.Key.Sha256()) },
            AllowedScopes = new[]
            {
                ApiScopes.ApiPush,
                ApiScopes.ApiLicensing,
                ApiScopes.ApiInstallation,
            },
            AllowedGrantTypes = GrantTypes.ClientCredentials,
            AccessTokenLifetime = 3600 * 24,
            Enabled = installation.Enabled,
            Claims = new List<ClientClaim>
            {
                new(JwtClaimTypes.Subject, installation.Id.ToString()),
            },
        };
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/ClientProviders/InstallationClientProvider.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/ClientProviders/InstallationClientProvider.cs#L34-L52)

This class is registered only in the cloud. [Life of one request](4-1-request-life.md) explains tokens and scopes.

```diagram title="A self-hosted server calling Bitwarden's cloud"
sequenceDiagram
  participant S as Self-hosted server
  participant I as Cloud: Identity
  participant P as Cloud: push.bitwarden.com
  participant A as Cloud: Api
  S->>I: POST /connect/token<br/>as installation.{id}, with the key
  I-->>S: a token, good for 24 hours
  S->>P: POST /push/send<br/>a notification for one phone
  S->>A: GET /licenses/organization/{id}<br/>only when an admin starts a billing sync
```

**Two details the diagram needs (FACT, with one INFERENCE):**

- **The push relay has its own address.** The server sends to the setting `pushRelayBaseUri`, which the installer writes as `https://push.bitwarden.com`. The route it calls, `push/send`, is the one `PushController` in Api serves, so the relay is most likely Api's code at that address (INFERENCE: the cloud's deployment is not in the repo).
- **Fetching a licence is called billing sync in the code, and it runs on demand.** An organization admin starts it. No scheduled job does.

## Every outside call

FACT for each row; the "needed?" column is my reading.

| Call | To | Needed? |
|---|---|---|
| Check the installation id | The cloud's Api, once, during `install` | Yes, for the standard installer |
| Get a token as the installation | The cloud's Identity | Only for the next three rows |
| Relay phone notifications, and register phones | `push.bitwarden.com`, under `/push` | No. Without it, phones get no notifications and sync when the app is opened. |
| Fetch an updated licence (billing sync) | The cloud's Api, under `/licenses` | No. Off by default, and it runs only when an admin starts it. A licence file can be uploaded by hand. |
| Sync Families sponsorships (a free Families plan that an employer pays for) | The cloud's Api, once a day | No. Off by default. |
| Check for a newer server version | `selfhost.bitwarden.com`, from the Admin application's home page | No |
| Feature flags from LaunchDarkly | Never | |

Other outside calls go to third parties and happen only when the feature is used. Examples: the breach check at Have I Been Pwned, and two-step login with Duo or a YubiKey.

**After install, a self-hosted server can run with no connection to Bitwarden (INFERENCE).** The installation id must be present, and nothing found in the code checks it online again. Licence files are verified offline.

<!-- chapter: Two things called "licence" -->

The word is used for two unrelated things. Mixing them up makes the code confusing.

| | The source licence | The licence file |
|---|---|---|
| What it is | The legal terms on the code in the repository | A signed JSON file for one organization or one user |
| Who it concerns | Anyone who reads, builds or runs the code | A paying customer who self-hosts |
| Where it lives | `LICENSE.txt` and the folder `bitwarden_license` | `/etc/bitwarden/core/licenses` on the self-hosted server |
| In code | No code. One compile-time symbol, `OSS`. | `OrganizationLicense`, `UserLicense`, `LicensingService` |
| Next chapter | "Licensed code" | The rest of this chapter |

## The licence file

Paid features on a self-hosted server are unlocked by a file. The server cannot ask a payment system, because it has none.

- **The cloud creates and signs the file (FACT).** It holds a private certificate. The file lists what the organization has paid for: seats, and one true-or-false value per feature.
- **The self-hosted server only checks it (FACT).** A public certificate, `licensing.cer`, is compiled into the server. A self-hosted server refuses to sign anything.
- **The file is tied to one installation (FACT).** A licence whose installation id does not match the server's is rejected.
- **An administrator uploads it in the web vault (FACT).** The endpoint is `POST /organizations/licenses/self-hosted`, self-hosted only.
- **The server re-checks its licences on a timer (FACT).** User licences every 6 hours, organization licences every 12 hours. The same jobs do nothing in the cloud.
- **Newer files carry a signed token; older ones carry a plain signature (FACT).** The check accepts both.

In the cloud, the same feature switches come from the organization's subscription and no file is involved (INFERENCE: the cloud's billing code was not traced for this page).

<!-- chapter: Licensed code -->

## Two licences on the source

```code lang=text file="LICENSE.txt, lines 1 to 5"
Source code in this repository is covered by one of two licenses: (i) the GNU
Affero General Public License (AGPL) v3.0 (ii) the Bitwarden License v1.0. The
default license throughout the repository is AGPL v3.0 unless the header
specifies another license. Bitwarden Licensed code is found only in the
/bitwarden_license directory.
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/LICENSE.txt) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/LICENSE.txt#L1-L5)

- **AGPL v3.0 is the default (FACT, `LICENSE.txt`).** The licence FAQ, `LICENSE_FAQ.md`, says the GPL licences are "endorsed as "open source" by the Open Source Initiative".
- **The Bitwarden License (FACT, quoted).** The FAQ calls it a "source available" license and says it "does not qualify as an open source license under the OSI definition". Section 2.1 of `LICENSE_BITWARDEN.txt` grants a licence to use the Commercial Modules "for the sole purposes of internal development and internal testing, and only in a non-production environment".
- **Production use (FACT, quoted from the FAQ):** "The right to use the software in a production environment, or environments directly supporting production, requires a paid Bitwarden subscription."

## What is in the folder

```filetree
. bitwarden_license/ -- everything here is under the Bitwarden License
.   src/
.     Commercial.Core/ -- logic for Secrets Manager (Bitwarden's product for the secrets that programs use), and the services for Providers (companies that manage other organizations)
.     Commercial.Infrastructure.EntityFramework/ -- database access for Secrets Manager, on the Entity Framework path
.     Sso/ -- an application: enterprise single sign-on with SAML 2.0 and OpenID Connect
.     Scim/ -- an application: creates and removes users and groups from a company directory
.     Services/Pam/ -- Privileged Access Management: time-limited access to shared credentials
.   test/ -- the tests for all of the above
```

| Project | Kind | Lines of C# | Owner in `CODEOWNERS` |
|---|---|---|---|
| `Commercial.Core` | library, loaded by Api, Admin and Billing | 4,901 | mostly none: 40 of 48 files match no rule |
| `Commercial.Infrastructure.EntityFramework` | library | 2,161 | none |
| `Sso` | application | 3,852 | Auth |
| `Scim` | application | 2,570 | Admin Console |
| `Services/Pam` | library, loaded by Api | 11,158 | PAM |

- **Two of the five are whole applications (FACT).** Sso and Scim are among the ten applications on the server map. Remove the folder and they are gone.
- **The other three are libraries that applications load (FACT).** Api loads all three. Admin loads the two `Commercial` ones, and Billing loads `Commercial.Core`. `Commercial.Core` adds services (it has no controllers). `Pam` adds services and endpoints. `Commercial.Infrastructure.EntityFramework` adds only database access. This is where the `OSS` symbol comes in.
- **Not everything commercial is in the folder (INFERENCE).** Example: the interfaces and database tables for Secrets Manager and PAM are in the AGPL part. The licensed folder holds the logic that makes them work.

## The `OSS` symbol

C# can leave code out at compile time. `#if NAME` keeps the lines that follow only when the symbol `NAME` was defined for the build. There is no equivalent in plain TypeScript; the closest thing is a bundler replacing `process.env.X` and dropping dead branches.

```code lang=csharp file="src/Api/Startup.cs, lines 222 to 233" hl=1-2,4-5
@note line=1: Kept only when the build defines `OSS`.
@note line=2: Registers do-nothing stand-ins for six services, among them `IProviderService` and the Secrets Manager repositories. The name is spelled "Oos" in the code.
@note line=4: The normal build: real services from the licensed projects.
#if OSS
        services.AddOosServices();
#else
        services.AddCommercialCoreServices();
        services.AddCommercialSecretsManagerServices();
        services.AddSecretsManagerEfRepositories();
        services.AddPamServices();
        services.Configure<PamRotationOptions>(Configuration.GetSection("globalSettings:pam:rotation"));
        Jobs.JobsHostedService.AddCommercialSecretsManagerJobServices(services);
        services.AddPamJobServices();
        services.AddOpenApiEndpointDataSource(MapPamRotationAttemptCipherEndpoints);
#endif
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Startup.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Startup.cs#L222-L233)

The project file makes the same choice for which projects to compile in:

```code lang=xml file="src/Api/Api.csproj, lines 35 to 43" hl=2
@note line=2: A `.csproj` file is the project's build definition, like a `package.json` with build rules. This condition reads: "when the build's symbols do not include OSS".
@note line=4: A project reference is a dependency on another project in the same repository.
  <Choose>
    <When Condition="!$(DefineConstants.Contains('OSS'))">
      <ItemGroup>
        <ProjectReference Include="..\..\bitwarden_license\src\Commercial.Core\Commercial.Core.csproj" />
        <ProjectReference Include="..\..\bitwarden_license\src\Commercial.Infrastructure.EntityFramework\Commercial.Infrastructure.EntityFramework.csproj" />
        <ProjectReference Include="..\..\bitwarden_license\src\Services\Pam\Pam.csproj" />
      </ItemGroup>
    </When>
  </Choose>
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Api.csproj) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Api.csproj#L35-L43)

**The facts about the `OSS` build:**

- **The symbol is used in three files of production code (FACT).** The startup files of Api and Admin, and Api's list of scheduled jobs. Eight `#if` lines in all.
- **The way to turn it on is one sentence in the licence FAQ (FACT).** Pass `/p:DefineConstants="OSS"` to `dotnet` when building. The contributing docs do not mention `DefineConstants` or an `OSS` server build (their one use of "OSS" is about the web vault).
- **No workflow in the repository passes that option (FACT).** A search of `.github` for `DefineConstants` finds nothing.
- **So the `OSS` build is not compiled or tested by the repository's automation (INFERENCE).** A test step is named "Test OSS solution", and it runs the tests outside `bitwarden_license` in the normal build.
- **The Billing application references a licensed project with no condition (FACT).** It cannot be built without the folder.
- **There is one solution file for everything (FACT).** No separate "open source" solution exists.

**The default is the licensed build.** A developer who clones the repository and builds it gets the commercial code, and so does every official container image (INFERENCE for the images: no build step defines `OSS`).

## The same split in the clients

The clients repository has its own `bitwarden_license` folder (FACT). Example: `bit-web` is the web vault with the commercial features, and the web app has two build scripts, `build:oss` and `build:bit`. The clients' own pages cover that side.

<!-- chapter: Cloud regions -->

Bitwarden's cloud is not one place. A **region** is a separate copy with its own addresses. (INFERENCE: each has its own database, and an account exists in one region only. The code has nothing that links two regions.)

| Region | Domain | Where it shows up |
|---|---|---|
| US | `bitwarden.com` | The default everywhere |
| EU | `bitwarden.eu` | Offered next to US in the clients and in the self-hosted installer |
| Gov | `bitwarden-gov.com` | In the server's and the clients' lists. The clients show it only when the feature flag `FedRampGovRegion` is on. Some features are blocked there, for example Families sponsorships. |

- **The server knows its own region from a setting (FACT).** `BaseServiceUri.CloudRegion`. It hands the value to clients in `GET /config`.
- **The clients carry the full address list for each region (FACT).** `PRODUCTION_REGIONS` in the clients' environment service. Example for US: `api.bitwarden.com`, `identity.bitwarden.com`, `notifications.bitwarden.com`, `events.bitwarden.com`, `icons.bitwarden.net`.
- **A self-hosted server is installed against one region (FACT).** The installer asks "Enter your region (US/EU)", checks the installation id against that region's Api, and writes the region into the `cloudRegion` setting.
- **The installer in this repository does not carry the region any further (FACT).** It always writes the US push relay address, and it writes no address for the installation token, which then defaults to the US Identity. Whether Bitwarden's install script in the `bitwarden/self-host` repository changes those for an EU install was not checked.
- **Nothing in the server copies data between regions (INFERENCE).** No such code was found. Each region looks like an independent deployment of the same code.

<!-- chapter: Both on your machine -->

A local server is a "cloud" server by default: `SelfHosted` is false. Most development needs nothing else.

Some work needs a self-hosted server too. Example: testing how a licence file is uploaded, or how a phone notification is relayed. The docs describe running both side by side (FACT: the Api, Identity and self-hosted web vault ports are in the self-hosted guide, and the others are from each application's `launchSettings.json` and the clients' dev server):

| | Cloud-configured | Self-hosted-configured |
|---|---|---|
| Api | `localhost:4000` | `localhost:4001` |
| Identity | `localhost:33656` | `localhost:33657` |
| Notifications | `localhost:61840` | `localhost:61841` |
| Web vault (the dev server in the clients repository) | `localhost:8080` | `localhost:8081` |
| Database | its own | a second one |

- **Every self-hosted port is the cloud port plus one (FACT).** This holds for the six applications that have a self-hosted launch profile.
- **The switch for local work is `developSelfHosted` (FACT).** Six applications have a second launch profile, for example "Api-SelfHost", that sets it: Api, Identity, Notifications, Events, Admin and Sso. Billing, EventsProcessor, Icons and Scim have none. The Aspire AppHost (the program that starts the whole local server) sets it for all applications when its own `SelfHost` secret is true.
- **The self-hosted one needs an installation (FACT).** Make up an id and key, and add a row for them to the `Installation` table of the cloud-configured database, so the two can talk.
- **The web vault needs its self-hosted build (FACT).** `npm run build:bit:selfhost:watch` in `apps/web`.
- **To test a paid feature, get a licence file from your cloud-configured server and upload it to the self-hosted one (FACT).**

The docs open the guide with a note that sets expectations: "It is **not** required for most development work."

<!-- chapter: Who owns what -->

Read from the server's `CODEOWNERS` file. On GitHub, the last matching rule wins. (FACT for the rules; the owner column is INFERENCE from applying them.)

| What | Where | Owner |
|---|---|---|
| The installation: entity, endpoints, database access | paths containing `Platform`, for example `src/Api/Platform/Installations` | Platform |
| The self-hosted installer | `util/Setup` | `dept-shot` and Platform together. Its `Dockerfile` and `entrypoint.sh` follow the next row. |
| Every `Dockerfile`, `entrypoint.sh` and `docker-compose.yml` | anywhere, except `dev/docker-compose.yml` and the `docker-compose.yml` under `.devcontainer`, which later rules leave without an owner | AppSec and `dept-shot` |
| The build and test workflows | `.github/workflows/build.yml`, `test.yml`, `test-database.yml` and three more | Platform |
| The settings class, the `[SelfHosted]` attribute | `src/Core/Settings/GlobalSettings.cs`, `src/Core/Utilities/SelfHostedAttribute.cs` | No rule matches these two files |
| The licence file code | paths containing `Billing` | Billing |
| Sso | `bitwarden_license/src/Sso` | Auth |
| Scim | `bitwarden_license/src/Scim` | Admin Console |
| PAM | any file or folder whose name starts with `Pam` | PAM |
| The rest of `bitwarden_license` | `Commercial.Core`, `Commercial.Infrastructure.EntityFramework` | Mostly no rule matches |
| nginx and the static file server for self-hosted | `util/Nginx`, `util/Server` | No rule matches, apart from the Docker files (`Dockerfile`, `entrypoint.sh` and `.dockerignore` in `util/Nginx`, `.dockerignore` in `util/Server`). `util/Server` has no Dockerfile: its image is built from `util/Attachments`. |

**In one sentence:** Platform owns the installation record, shares the installer, and owns the build workflows; the files that define the switch match no rule.

**Five rules in the file point at paths that do not exist (FACT).** Two are the rules for the Scim tests, which name `bitwarden_license/src/test/...`; the real folder is `bitwarden_license/test/...`. So the Scim tests have no owner. The other three are `src/Core/Identity`, `src/Core/IdentityServer` and the workflow `cleanup-after-pr.yml`.

<!-- chapter: Docs, gaps and commits -->

## Where to read more

- **Running a self-hosted server next to a cloud one, for development.** [whole file](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/server/self-hosted/index.mdx)
- **The licence FAQ.** [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/LICENSE_FAQ.md)
- **What PAM is, in its own README.** [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/bitwarden_license/src/Services/Pam/README.md)
- **The installer's templates.** [whole file](https://github.com/bitwarden/server/tree/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/util/Setup/Templates)

## Where the docs and the code disagree

| The docs say | The code says |
|---|---|
| The licence FAQ names "Commercial.Core and SSO integration" as the Bitwarden-licensed modules | The folder now also holds Scim, the Secrets Manager database code and PAM. PAM is the largest of the five. |
| The licence FAQ: Api includes `Commercial.Core`, and `OSS` turns that off | True, and it also turns off two more projects in Api (`Commercial.Infrastructure.EntityFramework` and `Pam`), and both `Commercial` projects in Admin. Billing has no such switch. |
| The contributing docs say nothing about the `OSS` build | The only instruction is the sentence in the licence FAQ |
| The self-hosted guide describes the Aspire AppHost's self-host mode | Matches the code at this commit: the AppHost sets `developSelfHosted` for each service when its `SelfHost` setting is true. |

## Not checked

- **Nothing was run.** No install, no container, no `OSS` build.
- **Bitwarden's real cloud.** Which Azure services it uses, how many instances, what stands in front. The page reports what the code does when `SelfHosted` is false.
- **Bitwarden lite beyond one read** of `bitwarden/self-host` at `7b1587fa2db6`. That repository was not re-checked for this page and may have changed since.
- **The package `Bitwarden.Server.Sdk`.** Some newer code reads the switch through this package (`IBitwardenEnvironment.SelfHosted`) and the package's source was not available.
- **The form at `bitwarden.com/host`** that creates installations.
- **That self-hosted login grants and events land in database tables.** Inferred from which classes are registered, not traced into them.
- **The web vault's container image,** which is built in the clients repository.
- **GitHub's exact matching rules for `CODEOWNERS`.** The owner table assumes case-sensitive matching.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `bitwarden/self-host` (lite only) | `7b1587fa2db6` | not recorded |
