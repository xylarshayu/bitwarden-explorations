---
title: "The server: config and feature flags"
objective: What the clients learn from the server before anyone logs in, how a feature flag travels from a list in C# to a line of TypeScript, and how the server itself is configured.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
---

<!-- chapter: Start here -->

Every client asks the server one question before it does anything else: `GET /config`. The answer tells the client which server it is talking to and which unfinished features are switched on.

**The short version:**

- **`GET /config` needs no login (FACT).** It returns the server version, the server's own URLs, a few server settings, how push works, and a map called `featureStates`.
- **`featureStates` is the feature flags (FACT).** A **feature flag** is a named switch that turns unfinished or risky code on for some callers and off for the rest. The map has one entry per flag: its name and its value for this caller.
- **A flag is one string in two lists (FACT).** The server declares 170 flag names in the C# class `FeatureFlagKeys`. The TypeScript clients declare 65 in the enum `FeatureFlag`. The only link between them is that the strings are equal.
- **In Bitwarden's cloud the values come from LaunchDarkly (FACT, docs).** LaunchDarkly is an outside service that stores flag values and the rules for who gets which value.
- **A self-hosted server never contacts LaunchDarkly (FACT).** The code clears the LaunchDarkly key when the server is self-hosted. Every flag is off there unless the operator sets a value by hand, which Bitwarden does not support for customers (the last sentence is from the docs).
- **So a feature reaches self-hosted users only when its flag is deleted from the code (FACT, docs).** This is the rule that shapes how features are released.
- **The clients treat a missing flag as its default, which is off for every boolean flag (FACT).** Removing a flag from the server too early switches the feature off for older clients.
- **The code that evaluates flags is not in the server repo (FACT).** It comes from a package, `Bitwarden.Server.Sdk`. The server repo holds the flag names, the description of the caller, and a small compatibility layer.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts, or behaviour of code that was not available to read. On this page that mostly means the package `Bitwarden.Server.Sdk`, whose source is in a different repo.
```

```callout tone=decision title="If you only work on the clients"
Of the server pages, this one reaches furthest into client code. The client half of this system (`ConfigService` and everything under `libs/common/src/platform`) is owned by the Platform team. Read the stepper, then "Flags on the client" and "Adding and removing a flag".
```

**The other server pages:** [The server map](4-0-server-map.md) · [Life of one request](4-1-request-life.md) · [Data access and migrations](4-2-data-and-migrations.md) · [Push and live notifications](4-3-push-and-notifications.md) · [Mail](4-5-mail.md) · [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md)

<!-- chapter: One flag, end to end -->

Follow one flag from where its value is kept to the line of client code that reads it. The switch is **LaunchDarkly**: on is Bitwarden's cloud, off is a self-hosted server or a developer's machine.

```stepper figure=figures/4-flag-path.svg title="One flag, end to end"
switch: LaunchDarkly
code: keys Server src/Core/Constants.cs | FeatureFlagKeys, lines 131 to 366
code: service Server src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs | the server's wiring around the package
code: servercode Server src/Core/Auth/UserFeatures/Registration/Implementations/RegisterUserCommand.cs | an example check, line 559
code: controller Server src/Api/Controllers/ConfigController.cs | 31 lines
code: e-all Server src/Api/Models/Response/ConfigResponseModel.cs | the whole answer is built here
code: configservice Clients libs/common/src/platform/services/config/default-config.service.ts | the client's ConfigService
code: e-get Clients libs/common/src/platform/services/config/config-api.service.ts | the HTTP call
code: clientcode Clients libs/common/src/enums/feature-flag.enum.ts | the enum and the defaults
code: sdk SDK crates/bitwarden-core/src/client/flags.rs | the flags the SDK knows

# A flag starts as a name in two lists
parts: keys e-known service clientcode
key: The server lists the flag names it knows. Each client lists the ones it reads. The same string in both is the whole contract.
changed: Nothing runs yet. This is the state of the code.

On the server, `FeatureFlagKeys` is a class of string constants, grouped by team with a comment per group. At start-up the server hands that list to its feature service, which is the line drawn between the two. In the clients, `FeatureFlag` is an enum of the strings the clients read.

Example: the server has `AttachmentUploadProgress = "pm-34410-attachment-upload-progress"` in the Platform group.

# In the cloud, the value lives in LaunchDarkly
needs: switch
parts: launchdarkly e-source service
key: The value of a flag is not in the code and not in the database. It is in LaunchDarkly, with rules about who gets what.
changed: The feature service can answer for any known flag.

The server holds a LaunchDarkly key. Someone with access changes a value in LaunchDarkly's web app and the server sees it without a deploy (INFERENCE, from the docs and from how LaunchDarkly's library is known to work: it keeps a live connection. That code is not in the server repo).

# Self-hosted, the value lives in the server's settings
off: In the cloud, the value lives in LaunchDarkly
parts: flagvalues e-source service
key: With no LaunchDarkly key, the only values are the ones written under `Features:FlagValues` in the server's configuration.
changed: The feature service can answer for the flags listed there. Every other flag is off.

This is also how a developer's machine works. The docs say to put `Features:FlagValues:<flag-key>` in `dev/secrets.json`. The same value goes to every caller (INFERENCE: a fixed value has no rules attached).

# Server code asks about one flag, per request
parts: service e-check servercode
key: The question is always asked for the current caller. The same flag can be on for one user and off for the next.
changed: One branch of server code runs or does not.

Server code calls `IsEnabled(FeatureFlagKeys.Something)` on the feature service. The service describes the caller (user id, organization ids, device, client version) and asks for the value that fits.

# A client asks for the config
parts: configservice e-get controller
key: `GET /config` works without a token. When the active account is unlocked the client sends its token, and the flags are then evaluated for that user. Otherwise it asks without one.
changed: The request is at `ConfigController`.

The client's `ConfigService` makes this call when the config is read and there is no stored copy, or the stored copy is more than an hour old.

# The answer carries every known flag
parts: service e-all controller e-config configservice
key: The server asks its feature service for all flag values for this caller and puts the results in `featureStates`.
changed: The client has the server's version, URLs, settings and flag values.

The client does not ask for flags one by one. It gets the whole map and looks flags up locally. That the map holds every flag in the server's list is INFERENCE from the docs: the call is `GetAll()`, and its code is in an outside package.

# The client stores the answer
parts: configservice e-store state
key: The config is saved on disk, once per server URL and once per logged-in user. The client can start with the last known flags while offline.
changed: The stored config is replaced.

The client asks for a fresh one when the stored copy is more than an hour old, and it makes that same check again after each successful sync. If the fetch fails, it keeps using the stored copy. The stored config has a one-day validity check in its class, but nothing calls it.

# Client code reads one flag
parts: configservice e-read clientcode
key: Lookup order: a local override, then the server's value, then the default written in the enum file.
changed: A component, a route guard or a service has its answer.

`getFeatureFlag$(FeatureFlag.X)` returns an observable that emits again only when the value changes. Every default in the enum file is `false`, except two that are numbers.

# The SDK gets its flags when it is created
parts: configservice e-sdk sdk
key: The Rust SDK inside the client has its own short list of flags. The client loads them into each SDK client as it creates it.
changed: The SDK client knows five boolean flags.

The SDK does not read LaunchDarkly either. In the web, browser and desktop apps it takes what the TypeScript side hands over at creation, and nothing else.
```

**What the figure leaves out (FACT):**

- **Other server applications check flags too.** Identity, Admin, Billing, Scim and Sso inject the same feature service, and Events registers it. Only the Api serves `/config`.
- **The mobile apps are separate code.** They also read `featureStates` from `/config`. Their repos were not read for this page.

<!-- chapter: What GET /config returns -->

The whole response is built in one constructor. Read it top to bottom and you know everything a client learns from this endpoint.

```code lang=csharp file="src/Api/Models/Response/ConfigResponseModel.cs, lines 33 to 56" hl=13
@note line=1: `bitwardenEnvironment` comes from the `Bitwarden.Server.Sdk` package. It knows the version and the git commit the server was built from.
@note line=3: `new X { A = ..., B = ... }` creates an object and sets its properties in one go, like an object literal.
@note line=13: The feature flags. `GetAll()` returns a dictionary of flag name to JSON value.
@note line=14: `TryGetValue(key, out var v)` returns true and fills `v` if the key exists. Unlike `GetValueOrDefault(key, fallback)`, it also tells you whether the key was there.
        Version = bitwardenEnvironment.Version;
        GitHash = bitwardenEnvironment.GitHash;
        Environment = new EnvironmentConfigResponseModel
        {
            CloudRegion = globalSettings.BaseServiceUri.CloudRegion,
            Vault = globalSettings.BaseServiceUri.Vault,
            Api = globalSettings.BaseServiceUri.Api,
            Identity = globalSettings.BaseServiceUri.Identity,
            Notifications = globalSettings.BaseServiceUri.Notifications,
            Sso = globalSettings.BaseServiceUri.Sso,
            FillAssistRules = globalSettings.BaseServiceUri.FillAssistRules
        };
        FeatureStates = featureService.GetAll();
        var webPushEnabled = FeatureStates.TryGetValue(FeatureFlagKeys.WebPush, out var webPushEnabledValue)
            && webPushEnabledValue?.GetValueKind() == JsonValueKind.True;
        Push = PushSettings.Build(webPushEnabled, globalSettings);
        Communication = CommunicationSettings.Build(globalSettings);
        Settings = new ServerSettingsResponseModel
        {
            DisableUserRegistration = globalSettings.DisableUserRegistration,
            SuppressOnboardingInterstitials = globalSettings.SuppressOnboardingInterstitials,
            EnableEmailVerification = globalSettings.EnableEmailVerification,
            EnableOpenInviteLinkEmailVerification = globalSettings.EnableOpenInviteLinkEmailVerification
        };
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Models/Response/ConfigResponseModel.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Models/Response/ConfigResponseModel.cs#L33-L56)

| Field in the JSON | What it is | Where the server gets it |
|---|---|---|
| `version`, `gitHash` | Which server build answered | The `Bitwarden.Server.Sdk` package (FACT for the call; the source of the values is INFERENCE) |
| `object` | Always the text `"config"` | The base class `ResponseModel` in `Bit.Core.Models.Api` (FACT) |
| `server` | Not set by this code, so always `null` | Nothing fills it (FACT) |
| `environment` | The server's own URLs: vault, api, identity, notifications, sso, and `fillAssistRules`, which is left out of the JSON when it is null | The server setting `globalSettings:baseServiceUri` (FACT) |
| `environment.cloudRegion` | Which Bitwarden cloud this is, if any | The same setting. No settings file in the repo sets it. (FACT) |
| `featureStates` | Flag name to value, for this caller | The feature service (FACT for the call) |
| `push` | Whether this client should use web push or the live connection | The flag `web-push` plus a server key. See [Push and live notifications](4-3-push-and-notifications.md). (FACT) |
| `communication` | How the client should first reach the server. Filled only when the server setting `communication:bootstrap` is `ssoCookieVendor`, with an IdP login URL and a cookie name and domain | A server setting. `null` otherwise. (FACT) |
| `settings` | Four server-wide switches, for example `disableUserRegistration` | Server settings (FACT) |

**An illustration, not real output.** This response was written for this page from the model above and the Api's `appsettings.Development.json`, with one flag set. It was not captured from a running server, so the order of fields and the exact spelling are INFERENCE. `featureStates` is cut to one entry here; a real response may list every known flag.

```code lang=json file="ILLUSTRATION (written for this page, not captured): GET /config on a local server"
{
  "object": "config",
  "version": "2026.11.3",
  "gitHash": "<the commit>",
  "server": null,
  "environment": {
    "cloudRegion": null,
    "vault": "https://localhost:8080",
    "api": "http://localhost:4000",
    "identity": "http://localhost:33656",
    "notifications": "http://localhost:61840",
    "sso": "http://localhost:51822",
    "fillAssistRules": "http://localhost:1495"
  },
  "featureStates": {
    "pm-34410-attachment-upload-progress": true
  },
  "push": { "pushTechnology": 0, "vapidPublicKey": null },
  "communication": null,
  "settings": {
    "disableUserRegistration": false,
    "suppressOnboardingInterstitials": false,
    "enableEmailVerification": false,
    "enableOpenInviteLinkEmailVerification": true
  }
}
```

**Three facts about the endpoint itself (FACT):**

- **No login is required.** The controller has no `[Authorize]` attribute, and the server has no rule that requires a token by default. An integration test, `GetConfigs_Unauthenticated`, calls it with no token and expects success.
- **A token changes only the flag values, and `push`, which is worked out from the `web-push` flag.** With a token, the server knows the user and their organizations and can apply rules that target them.
- **The controller is 31 lines and has one action.** It passes three services to the constructor above. [ConfigController.cs](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Controllers/ConfigController.cs)

<!-- chapter: Flags on the server -->

## Where a flag is declared

```code lang=csharp file="src/Core/Constants.cs, lines 266 to 274"
@note line=1: Each team has a comment like this. The file has no `CODEOWNERS` rule, so this comment is the only place in it that names a team.
@note line=2: `public const string` is a compile-time string constant. Code refers to `FeatureFlagKeys.WebPush`, never to the raw string.
    /* Platform Team */
    public const string WebPush = "web-push";
    public const string ContentScriptIpcFramework = "content-script-ipc-channel-framework";
    public const string AttachmentUploadProgress = "pm-34410-attachment-upload-progress";
    public const string OrgCipherPushFanout = "pm-35168-org-cipher-push-fanout";
    public const string FedRampGovRegion = "fedramp-gov-region";
    public const string ManagedDeviceFramework = "pm-27719-managed-device-framework";
    public const string FlightRecorderTsLogging = "pm-30935-flight-recorder-ts-logging";
    public const string DesktopJsonFileStorage = "pm-47525-desktop-json-file-storage";
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Constants.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Constants.cs#L266-L274)

- **170 flags today (FACT, counted).** The largest groups are Vault and Key Management with 22 each, then Mobile with 19. Platform has the 8 shown above.
- **The class is marked `[FlagKeyCollection]` (FACT).** Per the docs, that attribute makes the package generate a `GetKeys()` method that returns every constant. The server passes that list to the package as the "known flags".
- **Only known flags are sent to clients (FACT, docs).** "Only known flags are returned from the `/config` endpoint." A flag that exists in LaunchDarkly but not in a key collection never reaches a client.
- **Names are mixed (FACT).** Newer flags start with a ticket number, such as `pm-34410-...`. Older ones are plain words, such as `web-push`.

## Two ways server code checks a flag

**Inside a method**, with an `if`:

```code lang=csharp file="src/Core/Auth/UserFeatures/Registration/Implementations/RegisterUserCommand.cs, lines 557 to 563" hl=3
@note line=3: `_featureService` was handed to this class by the framework. The check uses the current request's caller.
        // Check if feature is enabled
        // TODO: Remove Feature flag: PM-28221
        if (!_featureService.IsEnabled(FeatureFlagKeys.MjmlWelcomeEmailTemplates))
        {
            await _mailService.SendWelcomeEmailAsync(user);
            return;
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/Registration/Implementations/RegisterUserCommand.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Auth/UserFeatures/Registration/Implementations/RegisterUserCommand.cs#L557-L563)

**On a whole endpoint or controller**, with an attribute:

```code lang=csharp file="src/Api/SecretsManager/Controllers/SecretVersionsController.cs, lines 19 to 21" hl=2
@note line=2: Every action in this controller exists only while the flag is on.
[Authorize("secrets")]
[RequireFeature(FeatureFlagKeys.SecretsVersioning)]
public class SecretVersionsController : Controller
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/SecretsManager/Controllers/SecretVersionsController.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/SecretsManager/Controllers/SecretVersionsController.cs#L19-L21)

- **The `if` form is far more common (FACT, counted with `grep`).** `IsEnabled(FeatureFlagKeys.` appears 85 times outside test code, and 442 times with tests included. `RequireFeature` is used 18 times outside tests: 15 as an attribute and 3 on minimal-API endpoint groups.
- **An endpoint behind a flag that is off answers 404 (FACT for the server's handler; INFERENCE that the package calls it).** The body is the usual error shape with the message "Resource not found." From the outside, the endpoint looks as if it does not exist.

```code lang=csharp file="src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs, lines 31 to 40" hl=7-9
@note line=7: `options.OnFeatureCheckFailed = (context) => ...` assigns a lambda. The package calls it when a `[RequireFeature]` check fails.
        services.Configure<FeatureCheckOptions>(options =>
        {
            // OnFeatureCheckFailed fires from middleware before MVC routing, so the standard
            // ExceptionHandlerFilterAttribute cannot shape the response. Until server adopts
            // ProblemDetails (which the SDK default relies on), emit the same NotFound envelope
            // through Results so serialization follows the configured Http JsonOptions.
            options.OnFeatureCheckFailed = (context) =>
                Results.NotFound(new ErrorResponseModel("Resource not found."))
                    .ExecuteAsync(context.HttpContext);
        });
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs#L31-L40)

## Who the caller is, for a flag

The feature service evaluates a flag **for a context**: a description of who is asking. The server builds it in `ServerContextBuilder`.

- **No token: one shared anonymous user (FACT).** Every caller without a token is the same fixed user id. The client version and device type are still attached, taken from request headers. If the client sends a `Device-Identifier` header, a device is attached as well, so two such callers can still be told apart by device.
- **A user token: the user id, the ids of their organizations, and the device (FACT).**
- **Other token kinds have their own shape (FACT).** An organization API key, a Secrets Manager machine account and a PAM access connector each get their own kind of context. PAM is Bitwarden's privileged access management product. A Send access token gets no kind of its own: its caller is treated like one with no token.
- **Nothing personal is sent (FACT, docs).** "Only IDs and non-identifying client attributes are sent to LaunchDarkly to avoid PII sharing."
- **Which flags actually differ per user is not visible (INFERENCE).** The targeting rules live in LaunchDarkly, not in any repo.

Open the file: [ServerContextBuilder.cs](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Services/Implementations/ServerContextBuilder.cs)

## Self-hosted servers never call LaunchDarkly

```code lang=csharp file="src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs, lines 53 to 59" hl=4-7
                // Self-hosted instances must never contact LaunchDarkly, even if an SdkKey was
                // carried over from a sample config or prior install. Clearing the key here forces
                // the SDK's LaunchDarklyClientProvider into offline mode.
                if (globalSettings.SelfHosted)
                {
                    options.LaunchDarkly.SdkKey = null;
                }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs#L53-L59)

```callout tone=warning title="The part of this system you cannot read in the server repo"
**FACT:** the interface `IFeatureService`, the LaunchDarkly client, the `[RequireFeature]` attribute and the middleware `UseFeatureFlagChecks` are not in the server repo. They come from the package `Bitwarden.Server.Sdk.Features`, at version 1.5.0 in the lock files. That package is brought in by `Bitwarden.Server.Sdk`, a build-time package pinned at version 1.8.0 in `global.json`. One file in the server repo, `ServerContextBuilder`, does use LaunchDarkly's types directly, to describe the caller. Its source is in the repo `bitwarden/dotnet-extensions`, which was not read for this page.

**What that means here:** statements on this page about what happens *inside* the feature service (how values are looked up, what happens to a flag LaunchDarkly does not have) are INFERENCE from the docs and from how the server calls the package.

**History (FACT, git log):** the move happened between July and October 2026. If you find older material that describes a `LaunchDarklyFeatureService` class in `src/Core`, it is out of date.
```

<!-- chapter: Flags on the client -->

This half is in the `clients` repo, under `libs/common/src/platform`, which the Platform team owns.

## Fetching

```code lang=typescript file="libs/common/src/platform/services/config/config-api.service.ts, lines 9 to 20" hl=5-9
@note line=6: The fourth argument is the user to authenticate as. `false` means send no token.
  async get(userId: UserId | null): Promise<ServerConfigResponse> {
    // Authentication adds extra context to config responses, if the user has an access token, we want to use it
    // We don't particularly care about ensuring the token is valid and not expired, just that it exists
    let r: any;
    if (userId == null) {
      r = await this.apiService.send("GET", "/config", null, false, true);
    } else {
      r = await this.apiService.send("GET", "/config", null, userId, true);
    }

    return new ServerConfigResponse(r);
  }
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/config-api.service.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/config-api.service.ts#L9-L20)

**When the client fetches (FACT):**

- **When the stored copy is more than one hour old.** The constant is `RETRIEVAL_INTERVAL`, 3,600,000 milliseconds. Reading the config triggers the refresh.
- **After a sync.** The web, desktop and browser apps each call `ensureConfigFetched()` when a sync completes. It refetches only if the copy is older than the hour.
- **Where it is stored.** On disk, in three places: per server URL (`byServer`), per user (`serverConfig`, cleared on logout), and a separate map of local overrides (`featureFlagOverrides`).

So a flag flipped in LaunchDarkly reaches a running client within about an hour (INFERENCE from the interval; nothing pushes flag changes to clients).

## Reading one flag

```code lang=typescript file="libs/common/src/platform/services/config/default-config.service.ts, lines 209 to 218" hl=6-9
@note line=6: A local override wins over everything.
@note line=9: Otherwise the server's value, or the default. That function is the next excerpt.
  private resolveFlag<Flag extends FeatureFlag>(
    serverConfig: ServerConfig | null,
    overrides: Partial<Record<FeatureFlag, AllowedFeatureFlagTypes>> | null,
    key: Flag,
  ): FeatureFlagValueType<Flag> {
    if (overrides != null && overrides[key] != null) {
      return overrides[key] as FeatureFlagValueType<Flag>;
    }
    return getFeatureFlagValue(serverConfig, key);
  }
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/default-config.service.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/default-config.service.ts#L209-L218)

```code lang=typescript file="libs/common/src/enums/feature-flag.enum.ts, lines 218 to 227" hl=5-7
@note line=5: No config yet, or the server did not send this flag: use the default from this file.
export function getFeatureFlagValue<Flag extends FeatureFlag>(
  serverConfig: ServerConfig | null,
  flag: Flag,
) {
  if (serverConfig?.featureStates == null || serverConfig.featureStates[flag] == null) {
    return DefaultFeatureFlagValue[flag];
  }

  return serverConfig.featureStates[flag] as FeatureFlagValueType<Flag>;
}
```

Open the file: [whole file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/feature-flag.enum.ts) · [these lines](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/feature-flag.enum.ts#L218-L227)

**The order, in one line:** local override, then the server's value, then the default in the enum file.

**How client code asks (FACT):**

- **`configService.getFeatureFlag$(flag)`** returns an observable. It is the common form: about 128 call sites outside tests and Storybook files.
- **`configService.getFeatureFlag(flag)`** returns a promise of the current value. 68 uses.
- **`canAccessFeature(flag)`** is a route guard. Example: the web app guards a route with `canActivate: [canAccessFeature(FeatureFlag.Pam)]`.
- **`*appIfFeature`** is a template directive that shows an element only if a flag has a given value. It reads the value once, when the element is created.

**The enum file itself (FACT):**

- **65 flags, grouped by team with comments,** the same way as the server. Each holds one of the server's strings, except the one noted below.
- **Every flag must have a default.** The defaults object ends with `satisfies Record<FeatureFlag, AllowedFeatureFlagTypes>`, so adding an enum member without a default is a compile error.
- **63 defaults are `false`.** Two are numbers. The file's own comment says: "DO NOT enable previously disabled flags, REMOVE them instead."
- **One client flag is not on the server's list** (`pm-24032-new-navigation-premium-upgrade-button`). The server can never send it, so the clients always use its default. (FACT for the mismatch, INFERENCE for the consequence.)

## Flags inside the SDK

- **The SDK has its own list (FACT).** Five boolean fields in the Rust struct `Flags`, for example `strict_cipher_decryption` and `p384_passkeys`. They are matched to flag names by string.
- **The client loads them at creation (FACT).** `DefaultSdkService.loadFeatureFlags` reads the current config and calls `load_flags` on each new SDK client.
- **A later change does not reach a live SDK client through TypeScript (FACT).** `ConfigService` calls `sdkService.setFlags(...)` after each refresh of a user's config, but that method has an empty body in `DefaultSdkService`, and the desktop main-process version throws "unsupported".
- **The SDK can fetch `/config` itself, but these clients never make it do so (FACT).** Its `FlagsClient` can call `/config` and keep boolean values for one hour. That runs only when a client is rebuilt from saved state, and the only caller of that path at this commit is the Rust `bw` command-line program inside the sdk-internal repo. Nothing in the web, browser or desktop code calls it.

The page [The SDK map](3-0-sdk-map.md) covers the SDK.

<!-- chapter: Adding and removing a flag -->

This is the life of a flag as the docs describe it, checked against the code.

## Adding one

1. **Pick a name.** Kebab case. The docs advise against the word "enable" in it. (docs)
2. **Server: add a constant** to a flag key collection. `FeatureFlagKeys` works and is registered for you. The docs now prefer a small collection owned by the team, registered with `services.AddKnownFeatureFlags(...)` in the Api. (docs; in the code today, 170 flags are in the shared class and the one other collection is empty.)
3. **Clients: add an enum member and its default** in `feature-flag.enum.ts`, under the owning team's comment. (FACT, enforced by the compiler)
4. **Develop with a local value.** Set `Features:FlagValues:<flag-key>` in the server's `dev/secrets.json`. (docs) The clients also have a local override, which wins over the server's value. The only code that sets it is the test automation driver, so it is a tool for automated tests and not a switch in the app. (FACT, from the clients' code. The docs do not mention it.)
5. **The flag itself is created in LaunchDarkly when the code merges.** The docs say it is requested through an engineering manager, who has access. It is not needed before the code reaches a cloud environment. (docs)

```callout tone=warning title="Which server is your client talking to?"
The flag value comes from the **server** the client points at. If you run a local client against Bitwarden's QA cloud, a value in your local `secrets.json` does nothing. The docs call this out for the same reason. (FACT, docs)
```

## Releasing behind one

Because self-hosted servers have no LaunchDarkly, the docs describe a three-step release:

1. **Release cloud and self-hosted with the flag off.**
2. **Turn the flag on in LaunchDarkly.** The feature is live for cloud users only.
3. **Release again with the flag removed from the code.** Now the feature is on everywhere, self-hosted included.

## Removing one

The order matters, because **a missing flag means "off" to a client**.

1. **Remove the checks** from every client and from the server. **Leave the constant on the server**, so older clients that still check the flag keep getting a value.
2. **Find the last release of each client that still checked it.**
3. **Remove the server constant three major versions after the latest of those releases.** The docs' example: the browser extension stopped checking in `2025.7.0`, so its last checking release was `2025.6.1`. If every other client stopped earlier, the server can remove the flag in `2025.9.0`.

On the server, every flag constant carries a compiler diagnostic, `BW0001`, with an automatic fix that tries to strip the flag from the codebase. (docs; the analyzer is in the package and was not read.)

## What a flag can and cannot do

The docs draw one line that is worth knowing before you design a change:

> "behavior that only affects the requesting client can be gated by client version. The shape of a request or response can't."

- **A flag can change behaviour per request (docs):** which values are sent, which validation runs, which status code comes back.
- **A flag cannot change the shape of a request or response (docs).** There is one schema, published once, and the SDK's bindings are generated from it.
- **Do not branch on the client version in code (docs).** The docs say to gate by client version inside LaunchDarkly instead, and never for security rules, because the version header comes from the client.

<!-- chapter: How the server is configured -->

Flags are for behaviour that changes while the server runs. Everything else the server needs to know (database, URLs, keys, mail) is **settings**, read once at startup.

- **One big class holds almost all of it (FACT).** `GlobalSettings` in `src/Core/Settings/GlobalSettings.cs`. It has 76 top-level properties (counted), many of them nested groups such as `SqlServer`, `Mail` and `BaseServiceUri`.
- **It is filled from configuration at startup (FACT).** The framework reads the section named `GlobalSettings` and copies each value onto the property with the same name. The object is then shared by the whole process. (INFERENCE: it is not re-read while the server runs.)
- **Setting names are paths (FACT).** `globalSettings:baseServiceUri:vault` in a JSON file is the same setting as the environment variable `globalSettings__baseServiceUri__vault`. The double underscore stands for the colon.

**Where the values come from, later sources winning (INFERENCE: this is the .NET default order; the package may adjust it):**

| Order | Source | Used for |
|---|---|---|
| 1 | `appsettings.json` in each project | Defaults that are safe to commit |
| 2 | `appsettings.<Environment>.json` | Per-environment defaults, for example `Development`. Seven projects also carry an `appsettings.SelfHosted.json` for self-hosted installs (FACT) |
| 3 | User secrets | A developer's machine. `dev/setup_secrets.ps1` copies `dev/secrets.json` into 13 projects (FACT) |
| 4 | Environment variables | Containers. A self-hosted install gets a `global.env` file written by the installer (FACT) |
| 5 | Command line | Rare |

**Three settings that show what a setting can do (FACT):**

- **`selfHosted`.** The single most important one. It is read on about 140 lines across the server and switches whole subsystems. See [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md).
- **`databaseProvider`.** Picks one of two complete data access layers. See [Data access and migrations](4-2-data-and-migrations.md).
- **`disableUserRegistration`.** A self-hosted operator can set it to stop strangers creating accounts. The server refuses open registration with "Open registration has been disabled by the system administrator.", and `/config` reports the setting, and the clients' login page hides its sign-up link when it is set.

```callout tone=info title="Settings or flag?"
A **setting** is chosen by whoever runs the server and stays fixed until restart. A **flag** is chosen by Bitwarden, per caller, and can change at any minute. `/config` carries a little of both: `settings` and `environment` are settings, `featureStates` is flags.
```

**A newer pattern exists beside `GlobalSettings` (FACT).** A small library, `GlobalSettingsBridge`, lets a service read three small groups of settings through .NET's options pattern, without taking the whole class: the allowed web origins, the forwarded-header settings and the self-hosted details. Its own comment says it is for services that are moving off `GlobalSettings`, and that new services should configure their options directly. Api, Icons, Notifications, Scim and Sso call it.

<!-- chapter: Versions, both directions -->

Clients and servers are released separately, and a self-hosted server can be months old. Each side tells the other its version.

**Client to server (FACT):**

- **Requests from the clients carry headers** such as `Bitwarden-Client-Version` and `Device-Type`, and `Is-Prerelease` from pre-release builds.
- **The server reads them into `CurrentContext`** and attaches them to the flag context, so a flag can be targeted by client version in LaunchDarkly.
- **A hard minimum exists.** Identity refuses a login from a client older than `2026.10.1` (desktop `2026.10.2`) for an account that uses the newer encryption format. The constants are in `src/Core/KeyManagement/Constants.cs`.

**Server to client (FACT):**

- **`/config` carries `version`.**
- **The clients have a helper to compare it,** `checkServerMeetsVersionRequirement$`, and at this commit nothing outside tests calls it. One visible use of the version: the browser extension's About dialog shows it as "Server version".

**The policy behind it (FACT, docs):**

- **Every server release must work with clients up to two major versions older or newer.** The same holds the other way round for every client release. A major version is usually one month.
- **Old behaviour can be removed three major versions after the last release that depends on it.** Three is the two-version window plus one.
- **The web vault is the exception.** It is deployed together with the server, so it is not on the list of clients to wait for.

That is why a flag constant stays on the server long after the code that checked it is gone.

<!-- chapter: Who owns what -->

Read from the `CODEOWNERS` file of each repo (FACT unless marked).

| What | Repo | Owner |
|---|---|---|
| `ConfigService`, its API call, the config models | clients, `libs/common/src/platform` | Platform |
| The route guard `canAccessFeature` | clients, `libs/angular/src/platform` | Platform |
| The enum file `feature-flag.enum.ts` | clients | No rule. The file groups flags under one comment per team. |
| The directive `*appIfFeature` | clients | No rule |
| The SDK's `Flags` and `FlagsClient` | sdk-internal | Platform (the repo's default owner) |
| `ConfigController`, `ConfigResponseModel` | server | No rule |
| `FeatureFlagKeys` in `Constants.cs` | server | No rule. The class groups flags under one comment per team. |
| `ServerContextBuilder`, the compatibility layer | server | No rule |
| `GlobalSettings` | server | No rule |
| The feature service itself | `bitwarden/dotnet-extensions` | Not checked |

**In one sentence:** on the client side `CODEOWNERS` names Platform for this system. On the server side no `CODEOWNERS` rule covers the `/config` endpoint or the flag list, and the engine is in another repo.

<!-- chapter: Docs, gaps and commits -->

## Where to read more

- **Feature flags, the contributing doc.** [On GitHub](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/feature-flags.md)
- **Version compatibility.** [On GitHub](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/version-compatibility.md)
- **The package that evaluates flags.** [bitwarden/dotnet-extensions on GitHub](https://github.com/bitwarden/dotnet-extensions/tree/4ce9ea42b88af3bded6243d889ea59020af6a107/extensions/Bitwarden.Server.Sdk.Features) (the default branch's commit on 11 Dec 2026). Not read for this page.

## Where the docs and the code disagree

| The docs say | The code says |
|---|---|
| Put local flag values under `globalSettings.launchDarkly.flagValues` (`feature-flags.md`) | The preferred place is `Features:FlagValues`. The old place still works: the server copies it over, and the new place wins when both are set. A second doc, the server setup guide, already names the new place. |
| Web clients use `fetchServerConfig()` and `getFeatureFlagBool` | Those names do not exist in the clients repo. The methods are `getFeatureFlag$` and `getFeatureFlag`. |
| Avoid "enable" in a flag name | Six server flag keys contain it. Example: `enable-autofill-triage`. |
| Prefer a small flag key collection per team | All 170 flags are in the one shared class. The only other collection, for invoicing, is empty. |
| "All available feature flag states are provided to clients" (the summary at the top of the doc) | Only known flags are sent. The same doc says so further down. |

## Not checked

- **The inside of `Bitwarden.Server.Sdk`.** How a flag is looked up, what happens when LaunchDarkly lacks a flag, the middleware behind `[RequireFeature]`, and where `version` and `gitHash` come from.
- **A real `/config` response.** No server was run. The example JSON is an illustration written from the model.
- **LaunchDarkly itself.** Which flags are targeted at whom is not in any repo.
- **The cloud's settings.** Where the cloud gets `cloudRegion`, its secrets and its LaunchDarkly key.
- **The mobile apps.** Their repos were not read.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
