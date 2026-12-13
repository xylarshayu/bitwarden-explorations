---
title: Config and feature flags
objective: What the server tells every client about itself, how a feature flag travels from the service that holds the rules to an if statement, and how a client knows which server it belongs to.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.8. [Back to the map of the clients](2-0-clients-map.md).

- **"Config" is one JSON document from the server.** Every client fetches `GET /config` from the API server. It holds the server's version, its addresses, a few settings, how to receive push, and the feature flags.
- **A feature flag is a string key with a value.** Example: `"pm-30935-flight-recorder-ts-logging"`. The same string must be written in the client's flag list and in the server's.
- **`ConfigService` owns all of it in a client.** It fetches the document, saves it to disk, and answers "what is this flag?" as a stream or a promise.
- **A flag's value is worked out in three steps.** A local override wins if there is one. Otherwise the server's value. Otherwise the default written in the client, which is `false` for almost every flag.
- **A self-hosted server is cut off from LaunchDarkly in code.** LaunchDarkly is the outside service that holds the flag rules. A self-hosted server clears its own LaunchDarkly key, so on self-hosted every flag falls to its client default (off for almost all) unless the operator sets it. Bitwarden's cloud servers are the ones configured to ask it.
- **There are two unrelated things called flags.** Feature flags come from the server at run time. Build flags are baked into the bundle by webpack.
- **Each account remembers its own server.** Two accounts in one app can belong to two different servers, and each gets its own config while it is unlocked.
- **Platform owns the machinery, not the flags.** The flag list is grouped by team; its comment says the grouping is "to have visibility of ownership and cleanup".

```stepper figure=figures/2-8-flag.svg title="One flag, from the rules to an if statement"
code: enum libs/common/src/enums/feature-flag.enum.ts | every flag and its default
code: cfg libs/common/src/platform/services/config/default-config.service.ts | fetch, save, work out
code: code libs/angular/src/platform/guard/feature-flag.guard.ts | one consumer: a route guard
code: sdk libs/common/src/platform/services/sdk/default-sdk.service.ts | load_flags

# The flag is declared twice
parts: enum api
key: A developer adds the key to the client's `FeatureFlag` list with a default, and to the server's list of known keys. Only the string has to match.

Example: the client calls one flag `PM30935_FlightRecorderTsLogging`; the string is `"pm-30935-flight-recorder-ts-logging"`.

# The rules live in LaunchDarkly
parts: ld e-ld api
key: On Bitwarden's cloud, the API server asks LaunchDarkly, which can answer differently per user, organisation, client type or client version.

A self-hosted server has this link cut in code. It uses only values from its own settings.

# A client asks for config
parts: cfg e-fetch api
key: `ConfigService` sends `GET /config`. An unlocked account sends its access token along. A locked or logged-out client sends none.

So a locked client gets the answer for an anonymous user on this device. The request still carries the device identifier, the client type and the client version, so rules on those still apply. Rules on the user or the user's organisations do not.

# The server answers with the flags it knows
parts: api e-fetch cfg
key: Per the contributing docs, only known flags are returned. A key the server has never heard of is absent from the reply.
changed: The client holds a fresh config.

# ConfigService saves it
parts: cfg e-disk disk
key: The config is written to disk: once per server address for the no-user case, and once per user. The client stamps it with its own clock.
changed: The next start can answer flag questions before any network call.

# The value is worked out
parts: ovr e-ovr enum e-enum cfg
key: Override first, then the server's value, then the default from the flag list.

# Feature code reads it
parts: cfg e-code code
key: Code calls `getFeatureFlag$(flag)` for a stream, or `getFeatureFlag(flag)` for one value. The stream emits again only when the value really changes.

# The SDK gets its copy when a client is built
parts: cfg e-sdk sdk
key: When TypeScript creates an SDK client, it passes the true/false flags from `ConfigService`'s current config (`serverConfig$`, which follows the active account). The Rust `Flags` struct has five fields today.

Overrides are not included. `ConfigService` also calls `setFlags` on the SDK service after each per-user fetch, but in `DefaultSdkService` that method is empty at this commit, so the TypeScript code does not pass a later flag change to an SDK client that already exists.
```

<!-- chapter: What the server sends -->

The document is small. These are its main parts, as the client models them in [`server-config.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/abstractions/config/server-config.ts) (`communication` is only in the response model, `server-config.response.ts`):

| Part | Holds | Used for |
|---|---|---|
| `version`, `gitHash` | What the server is running | The version is shown in the extension's about dialog. A helper to require a minimum server version exists and has no callers outside tests. |
| `environment` | The server's own addresses and its cloud region | Knowing which cloud region an account is in |
| `featureStates` | Flag key to value: true/false, number or text | Feature flags |
| `push` | SignalR, or web push with a public key | Choosing how to receive server push |
| `settings` | Four switches, for example "sign-up is disabled" | Hiding screens the server will refuse anyway |
| `communication` | Whether the server is reached directly or behind an SSO cookie gateway (`ssoCookieVendor`) | Not saved with the rest; handed to a separate desktop-only service |
| `server` | Name and address of a third-party server | Bitwarden's own server leaves it empty |

On the server, the whole endpoint is one controller with one method and no login requirement. It is in the server repository, at [`src/Api/Controllers/ConfigController.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Controllers/ConfigController.cs):

```code lang=csharp
    [HttpGet("")]
    public ConfigResponseModel GetConfigs()
    {
        return new ConfigResponseModel(_featureService, _globalSettings, _bitwardenEnvironment);
    }
```

<!-- chapter: When config is fetched -->

`ConfigService` exposes the config as one shared stream, `serverConfig$`. The fetch is a side effect of that stream being evaluated, not a timer.

- **A saved config older than one hour (`3_600_000` ms) is refetched** the next time the stream runs. In builds made with `ENV` set to `development`, each app's `development.json` sets it to five seconds.
- **The stream runs again when its inputs change**: the active account, lock or unlock, the server address, or the saved config itself.
- **A successful sync reads it too, but that does not always fetch.** Web, desktop and the extension background call `ensureConfigFetched()` after each successful sync. That call reads the shared stream once. It causes an age check only if the stream has had no subscriber for at least a second; otherwise it just gets the last value back.
- **A slow server does not hold flags back.** If the reply takes more than 800 ms, the previous config is given out in the meantime. The request is not cancelled.
- **Offline, the last saved config keeps being used.** If there never was one, every flag falls to its default.

```callout tone=warning title="No hourly timer exists"
The contributing docs list "every hour after application startup" among the fetch times. The code only compares the age when the stream is evaluated. INFERENCE: in a context that stays alive with long-lived subscribers and no account, lock or server change, a config can be used for more than an hour, and a sync does not refresh it. It is refreshed when one of the stream's inputs changes or when every subscriber has gone away for a second. This was not tested.
```

**Each JavaScript context has its own `ConfigService`.** In the extension, the background and the popup each have one, over the same saved state. Desktop's main process has none: where main needs a flag at start-up, it reads the saved file directly and treats a flag as on if any saved no-user config (one per server address) has it `true`. The per-user configs are not read. Main does this for two flags: the storage backend and the flight recorder.

<!-- chapter: Declaring and reading a flag -->

**Declaring.** All flags are in [`feature-flag.enum.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/feature-flag.enum.ts): 65 at this commit, grouped by team. Platform's five:

```code lang=ts file=libs/common/src/enums/feature-flag.enum.ts
  /* Platform */
  FedRampGovRegion = "fedramp-gov-region",
  ContentScriptIpcChannelFramework = "content-script-ipc-channel-framework",
  ManagedDeviceFramework = "pm-27719-managed-device-framework",
  PM30935_FlightRecorderTsLogging = "pm-30935-flight-recorder-ts-logging",
  PM47525_DesktopJsonFileStorage = "pm-47525-desktop-json-file-storage",
```

Each flag must also have a default in the same file. All are `false` except two numbers. The type system refuses a flag without a default.

**Working out the value** is two short functions:

```code lang=ts file=libs/common/src/platform/services/config/default-config.service.ts hl=6,7,9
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

```code lang=ts file=libs/common/src/enums/feature-flag.enum.ts hl=5,6,9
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

- **The server's value is trusted as sent.** The last line is a cast, not a check.

**Reading.** The same call is used everywhere; what differs is the wrapper.

| Where | How | Example |
|---|---|---|
| Any service, as a stream | `configService.getFeatureFlag$(flag)` | The extension's account switcher reading `SafariAccountSwitching` |
| Any service, once | `await configService.getFeatureFlag(flag)` | The CLI's export command |
| An Angular route, allow or block | `canActivate: [canAccessFeature(flag)]` | The web vault's privileged access routes |
| An Angular route, pick one of two components | `featureFlaggedRoute({...})` | The organisation members page in the web vault |
| A CLI command | `exitIfFeatureFlagDisabled(flag)` | The Secrets Manager commands |
| Desktop's main process | Reads the saved no-user configs from the file | Choosing the storage backend at start-up |

- **A template directive `appIfFeature` also exists.** No template uses it (text search).

**Local overrides.** A global saved value, `featureFlagOverrides`, beats the server. It is written by the automation driver, an object attached as `window.bitwardenAutomationDriver` in the web vault, the desktop renderer and the extension popup. Its comment says it is for end-to-end tests and manual automation, but the source registers it in every build, with no development-only check. Overrides do not reach the SDK or desktop's main process, because both take the server's config without them.

<!-- chapter: The server side -->

Read at server commit `98d3ed2bdc`.

- **The flag service is a package, not code in the server repository.** The server uses `Bitwarden.Server.Sdk.Features`, which wraps LaunchDarkly's server library. Its inner workings were not read for this page.
- **The server registers its list of known keys at start-up.** The contributing docs state the rule that follows: "Only known flags are returned from the `/config` endpoint".
- **Self-hosted servers are cut off in code.** The start-up code clears the LaunchDarkly key when the server is self-hosted, with the comment "Self-hosted instances must never contact LaunchDarkly".
- **What LaunchDarkly is told about the caller.** The server builds a description of each request: the device, the user id and the user's organisations if logged in, and the client's type and version. So a rule can turn a flag on for one organisation or one client version. Without a user it sends a fixed anonymous identity.
- **Operators and developers set values in server settings.** The docs name the setting `globalSettings:launchDarkly:flagValues`. The server code also merges these into the newer flag values that its comments place under `Features:FlagValues`; the newer values win when both set the same key. Reading flag values from a file (the `FlagDataFilePath` setting, `flags.json` by default) is no longer supported; the server logs a warning if that file exists.

**Do the two lists agree?** 64 of the 65 client keys appear somewhere in the server's source at this commit (text search). The one that does not is `pm-24032-new-navigation-premium-upgrade-button`. A client flag the server does not send resolves to its client default, unless a local override sets it.

<!-- chapter: Build flags are a different thing -->

Each app has a `config/` folder of JSON files. Webpack merges them and bakes two objects into the bundle.

| | Feature flags | Build flags |
|---|---|---|
| Set by | The server, at run time | JSON files, at build time |
| Read with | `configService.getFeatureFlag$()` | `flagEnabled()`, `devFlagEnabled()` |
| Can change without a release | Yes | No |
| Example | `fedramp-gov-region` | `sdk`, which every app sets to `true` |

- **`flags` apply to every build.** There are two shared ones: `sdk` (use the real SDK or an empty stand-in) and `prereleaseBuild`.
- **`devFlags` apply only in development builds.** `devFlagEnabled()` returns `false` unless `process.env.ENV` is `"development"`. Example: `configRetrievalIntervalMs: 5000`, which is the five-second config refresh mentioned above.
- **A git-ignored `local.json` overrides the rest**, for one developer's machine.

<!-- chapter: Which server: environments -->

The "environment" is the set of server addresses a client talks to.

| Region | Web vault address | Notes |
|---|---|---|
| US | `vault.bitwarden.com` | The default on first start |
| EU | `vault.bitwarden.eu` | |
| Gov | `vault.bitwarden-gov.com` | Offered only when the `fedramp-gov-region` flag is on |
| Self-hosted | Whatever the user types | Other addresses are derived: base plus `/api`, `/identity`, `/events`, `/icons`, `/notifications` |

- **The choice is saved twice.** Once globally (what the login screen shows) and once per user, copied at login. After that, an account keeps its own server.
- **Config follows the account's server while that account is unlocked.** While the active account is locked, or no one is logged in, the flags come from the no-user config of the server chosen on the login screen, which may not be that account's server. The no-user config is saved per server address, so two servers' flags are never mixed in one saved entry.
- **Web is the exception.** The web vault takes its server from the page's own address and ignores the saved choice ([page 2.4](2-4-web-and-cli.md)).
- **The extension can be told its server by an administrator.** It reads a managed setting (`chrome.storage.managed`, key `environment`) that company device management can set.
- **The CLI sets it with `bw config server <url>`.**

<!-- chapter: The life of a flag -->

From the [contributing docs](https://contributing.bitwarden.com/contributing/feature-flags/) and comments in the code:

1. **Add** the key to the server's known flags and to the client list, default off.
2. **Ship** code that reads it. Old behaviour stays the default.
3. **Turn it on** in LaunchDarkly, for some users or for everyone.
4. **Remove it** once it is on for everyone: delete the flag and the old code path from the clients. The comments in the flag file say so directly. On the list: "Flags MUST be short lived and SHALL be removed once enabled". On the defaults: "DO NOT enable previously disabled flags, REMOVE them instead."
5. **Remove the server key last**, after old clients that still ask for it have aged out.

- **Self-hosted users get a feature only at step 4.** Until the flag is removed, their server reports nothing for it (unless the operator sets a value) and the client default (off) applies.

<!-- chapter: Where is what -->

On GitHub: [`config/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/).

```filetree
. clients/
.   libs/common/src/enums/feature-flag.enum.ts -- every flag, its default, and the fallback rule
.   libs/common/src/platform/
.     abstractions/config/config.service.ts -- the public API with its comments
.     abstractions/config/server-config.ts -- the saved config object
.     services/config/default-config.service.ts -- fetch, save, work out; open this first
.     services/config/config-api.service.ts -- the GET /config call, with or without a token
.     services/default-environment.service.ts -- regions, saved choice, deriving addresses
.     misc/flags.ts -- build flags: flagEnabled, devFlagEnabled
.   libs/angular/src/platform/
.     guard/feature-flag.guard.ts -- canAccessFeature
.     utils/feature-flagged-route.ts -- pick a component by flag
.   libs/automation-driver/src/capabilities/feature-flags.ts -- writes local overrides
.   apps/web/config/ -- build-time settings for the web vault (each app has one)
.   apps/web/src/app/platform/web-environment.service.ts -- web takes its server from the page address
.   apps/browser/src/platform/services/browser-environment.service.ts -- the administrator-set server
.   apps/desktop/src/main.ts -- cachedFlagEnabled: flags in main, from the file
. server/
.   src/Api/Controllers/ConfigController.cs -- the endpoint
.   src/Api/Models/Response/ConfigResponseModel.cs -- what it returns
.   src/Core/Constants.cs -- FeatureFlagKeys: the server's list
.   src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs -- LaunchDarkly wiring, self-hosted cut-off
.   src/Core/Services/Implementations/ServerContextBuilder.cs -- what LaunchDarkly is told about the caller
. contributing-docs/docs/contributing/feature-flags.md -- the official process
```

`libs/common/src/platform` and `libs/angular/src/platform` belong to Platform in `CODEOWNERS`. The flag list file itself has no owner line (text search).

<!-- chapter: Docs versus code -->

- **"Every hour after application startup."** The docs list this as a fetch time. The code has no timer; see the warning above.
- **The docs name methods the client code does not have at this commit.** The Web part of the clients section refers to `fetchServerConfig()` and `getFeatureFlagBool()` (and `getFeatureFlagString()`, `getFeatureFlagNumber()`). The API is `getFeatureFlag$()` and `getFeatureFlag()`, typed by each flag's default.
- **The docs do not mention local overrides, `canAccessFeature` or `featureFlaggedRoute`.**
- **The docs' self-hosted statement matches the code.** Flags are off on self-hosted unless set in local settings.
- **The feature-flags page names only the older settings location.** The server also uses `Features:FlagValues`, and prefers it. The server getting-started guide in the same docs does name `Features:FlagValues`.
- **The flag list is still a TypeScript `enum`**, with a FIXME to change it and a comment that disables the repository's `@bitwarden/platform/no-enums` lint rule for that line.

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was run.** In particular, the "config can be older than an hour" inference was not tested.
- **The server's flag package.** How `Bitwarden.Server.Sdk.Features` picks values and filters to known flags was taken from the docs and from how the server calls it, not from the package's source.
- **Whether the server sees the user on `/config`.** The endpoint needs no login; that a token sent anyway gives LaunchDarkly the user id was assumed from the client's comment ("Authentication adds extra context to config responses").
- **Whether production bundles remove the automation driver by some means outside the source.** The source has no such check.
- **Whether only cloud servers reach LaunchDarkly in every configuration.** The code shows self-hosted is cut off; what a server that is not self-hosted does without a LaunchDarkly key depends on the package.
- **What LaunchDarkly rules exist.** No flag's real-world state is known from the code.
- **The mobile apps.**
