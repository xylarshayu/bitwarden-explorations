---
title: How a change ships
objective: Follow one change from a branch to the people who use it, and see the two things that decide when they get it, the release and the feature flag.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
---

<!-- chapter: Start here -->

This is page 1.5 of the set. It covers how work leaves a laptop and reaches users, across all the repos. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **Shipping the code and turning the feature on are two separate events (FACT):** new work merges to `main` hidden behind a feature flag, which is a named switch (nearly always on/off) the server hands to the apps. The code goes out in a release. The feature appears later, when someone turns the flag on.
- **A pull request needs three things to merge (FACT):** the required checks green, one approval, and an approval from a code owner for each owned file it touches. The merge is always a squash, which means the whole pull request becomes one commit.
- **Releases are roughly monthly (FACT):** a branch named `rc` is cut from `main`, tested, tagged and released. Versions look like `2026.11.3`: year, major version, patch, and a major version usually ships once a month.
- **Self-hosted servers do not get flags turned on for them (FACT):** they never ask LaunchDarkly, so a flag is off there unless the person running the server sets it by hand, which Bitwarden does not support. In practice they get a feature when the flag is deleted from the code. So removing the flag is part of shipping, not tidying.
- **The Rust SDK ships to the apps as a version number (FACT):** every merge to the SDK's `main` triggers a new published build, and a bot opens or updates a pull request in `clients` that moves to it.
- **Old and new must work together (FACT):** a server release has to work with apps up to two major versions older or newer than it.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter, or in GitHub's public settings for these repos where the text says so.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

**A step-through: one change, from a branch to users.** The top row is the road the code takes. The lower half is where the code ends up running, and the separate switch that turns the feature on.

```stepper figure=figures/1-5-ship.svg title="One flagged change, from a branch to the people who use it"
counter: code | Where the code is
counter: flag | The feature, for users
docs: branch contributing-docs docs/contributing/pull-requests/branching.md | Branch naming, and merging small pull requests
code: pr clients .github/workflows/test.yml | the "Run tests" check
code: main clients .github/CODEOWNERS | who must review which file
docs: rc contributing-docs docs/contributing/pull-requests/branching.md | Release candidate and hotfix branches
docs: release contributing-docs docs/contributing/version-compatibility.md | Version numbers and tag formats
code: ld server src/Core/Constants.cs | FeatureFlagKeys, the server's list of flag names
code: cloud server src/Api/Controllers/ConfigController.cs | GET /config
code: selfhost server src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs | clears the LaunchDarkly key when self-hosted
code: apps clients libs/common/src/platform/services/config/default-config.service.ts | fetches and caches the flag values

# Two tracks: the code, and the switch
parts: branch pr main rc release ld cloud selfhost apps
key: The code travels along the top row. The feature is switched on separately, later, in LaunchDarkly.
set: code=not written yet, flag=does not exist
LaunchDarkly is the outside service Bitwarden uses to hold the on or off value of each flag. Only Bitwarden's own cloud servers ask it. Keep the two tracks apart in your head and the rest of this page is simple.

# A branch and a small pull request
parts: branch e-branch-pr pr
key: Work starts on a short branch cut from main and comes back as a small pull request. Unfinished work is hidden behind a new flag.
changed: The code declares a new flag name. Its default is off.
set: code=on your branch, flag=declared in code and off
The branch is named `team/jira-key/short-description`, for example `vault/pm-1234/update-csp-hashes`. The docs prefer many small pull requests straight to `main` over one long-lived feature branch.

# Checks and reviews
parts: pr
key: The pull request merges only when the required checks are green, one person has approved, and a code owner has approved each owned file.
set: code=in review, flag=declared in code and off
The owning teams come from the `CODEOWNERS` file, explained on [page 1.4](1-4-teams-and-ownership.md). Pushing a new commit dismisses approvals already given.

# Merged to main
parts: pr e-pr-main main
key: The merge is one squashed commit. The code is in main and nobody outside can see the feature.
changed: The change is now part of every build made from main.
set: code=in main, flag=off
The docs say this plainly: incomplete code is expected in `main`, behind a flag. For the server, a merge to `main` also triggers a deploy to a development environment.

# The rc branch
parts: main e-main-rc rc
key: About once a month a branch named rc is cut from main. It is used for regression testing, and further changes to it go through pull requests.
set: code=in the release candidate, flag=off
"rc" stands for release candidate. The docs describe fixes for hotfix branches as merging to `main` first and then being copied across, which is called a cherry-pick. The `clients` cherry-pick workflow offers `rc` as a destination too.

# The release
parts: rc e-rc-release release e-rel-cloud cloud e-rel-apps apps e-rel-self selfhost
key: The release is tagged with a version and goes out three ways: to Bitwarden's servers, to the app stores, and to people who run their own server.
changed: Users now run the new code. The feature is still off.
set: code=released, flag=off
The steps that publish a release live in a private repo, so this page can describe where a release goes and not exactly how. See "Releases" below.

# Someone turns the flag on
parts: ld e-ld-cloud cloud e-cloud-apps apps
key: The feature appears when the flag is turned on in LaunchDarkly. No new release is needed.
changed: Bitwarden's cloud servers answer GET /config with the flag on. An app picks that up the next time it refetches.
set: code=released, flag=on for Bitwarden cloud
An app refetches when it next reads the config and its stored copy is more than an hour old, so the change can take an hour or more to show (INFERENCE from the code). The flag can be turned on for a few accounts first, then more. It can be turned off again just as quickly, which is the reason flags are used.

# A self-hosted server stays off
parts: selfhost e-self-apps apps
key: A self-hosted server never contacts LaunchDarkly, so a flag stays off there unless its operator sets it by hand.
set: code=released, flag=on for cloud and off for self-hosted
Apps connected to a self-hosted server ask that server for `/config`, find no value for the flag, and use their own default, which is off. The same app build behaves differently depending on which server it is signed in to. The server's settings can hold flag values, but the docs say that is for Bitwarden's own testing and is not supported for customers.

# The flag is removed
parts: branch e-branch-pr pr e-pr-main main e-main-rc rc e-rc-release release e-rel-self selfhost
key: A second, smaller change deletes the flag checks. When that release goes out, the feature is on for everyone, self-hosted included.
changed: The apps no longer ask about the flag. The new behaviour is the only behaviour.
set: code=flag checks deleted and released, flag=gone and the feature is on everywhere
The server keeps the flag's name for a while longer, because older apps still ask for it. See "Parts that ship at different times" below.
```

<!-- chapter: The pull request -->

**The answer first:** a pull request is small, comes from a branch named after its Jira ticket, is checked by machines, and reviewed by the teams that own the files. GitHub enforces the last two.

**What you do, in order** (FACT, from [`branching.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/branching.md) and [`index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/index.md), except step 3, which comes from the `Enforce Label` check described below):

```steps
1. Cut a branch from main
Name it `team/jira-key/short-description`, all lower case. Example: `platform/pm-1234/fix-storage-race`.

2. Open a pull request against main
The template in `clients` asks for three things: Tracking (the ticket link), Objective, and Screenshots for any change to what a user sees.

3. Add one change-type label
The label starts with `t:`, for example `t:deps` on dependency updates. A check fails if there is not exactly one.

4. Wait for the checks and the reviews
The docs say to expect a review, or at least first contact, from each assigned team within two business days of marking the pull request ready for review.

5. Squash and merge
Squash is the only merge method the `main` branch allows.
```

**The rules GitHub enforces on `main`** (FACT, read from GitHub's public branch rules for each repo on 13 Dec 2026):

| Rule | `clients` | `server` | `sdk-internal` |
|---|---|---|---|
| Merge method | squash only | squash only | not visible |
| Approvals | 1, plus code owners | 1, plus code owners | not visible |
| A new push dismisses approvals | yes | yes | not visible |
| Required checks | `Lint`, `Run tests`, `UI Tests: clients`, `UI Review: clients`, `Enforce Label` | `Lint`, `Run tests`, `Enforce Label` | `Check Style`, `Check if tests passed` |

"Not visible" means GitHub's public answer for `sdk-internal` lists its required checks but not its merge method or approval count.

**What each required check does:**

| Check | What it does | Where |
|---|---|---|
| `Lint` (clients) | Runs ESLint and Prettier, checks that every dependency has an owning team, and lints the Rust code under `apps/desktop/desktop_native` when a pull request touches it | [`lint.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/lint.yml) |
| `Run tests` (clients) | Type-checks, runs the Jest unit tests in groups, and, when a pull request touches the desktop app's Rust code, runs its Rust tests on Linux, macOS and Windows | [`test.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/test.yml) |
| `UI Tests` and `UI Review` (clients) | Builds Storybook, which is the gallery of UI components, and compares screenshots against the last approved ones. The service that does this is called Chromatic. A pull request with no UI changes tells Chromatic to skip, which marks both checks as passing | [`chromatic.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/chromatic.yml) |
| `Lint` (server) | Checks C# formatting | [`build.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/build.yml) |
| `Run tests` (server) | Runs every .NET test project | [`test.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/test.yml) |
| `Enforce Label` (both) | Fails if the pull request has the `hold` or `needs-qa` label, or does not have exactly one `t:` label. The `t:` rule is skipped for a pull request labelled `ignore-for-release` | [`enforce-pr-labels-sdlc.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/enforce-pr-labels-sdlc.yml), which calls a shared workflow in `bitwarden/gh-actions` |
| `Check Style` (SDK) | Passes when a set of style checks passed, among them Rust formatting and the Rust linter, clippy, with warnings as errors | [`lint.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/lint.yml) |
| `Check if tests passed` (SDK) | Passes when the Rust tests passed on Linux, macOS and Windows | [`rust-test.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/rust-test.yml) |

**Checks that run but are not required by the rules:**

- **App builds:** `clients` builds each app (web, browser, desktop, CLI) when a pull request touches its files.
- **Database checks:** `server` runs its migrations against SQL Server, PostgreSQL, MySQL, MariaDB and SQLite when a pull request touches the database ([`test-database.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/test-database.yml)).
- **An AI review:** each of the three repos runs a Claude code review when a pull request opens ([`review-code.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/review-code.yml)). The contributing docs describe it in [`ai-code-review.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/ai-code-review.md).
- **The SDK's tests compiled to WebAssembly:** `sdk-internal` runs its Rust tests on Linux, macOS and Windows, and that run is required through the check `Check if tests passed`. It runs them again compiled to WebAssembly, and that second run is not in the required list ([`rust-test.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/rust-test.yml)).

```callout tone=warning title="One server rule that surprises people"
A pull request in `server` that edits an **existing** database script under `util/Migrator/DbScripts` gets the label `DB-migrations-changed`, and a check fails for as long as the label is on, with the message that such pull requests cannot be merged. That check is not in the required list shown in GitHub's branch rules. INFERENCE: the intent is that a script that has already run is not edited, and a new script is added instead. (FACT: [`protect-files.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/protect-files.yml), [`enforce-labels.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/enforce-labels.yml))
```

<!-- chapter: Feature flags across the repos -->

**The answer first:** a flag is one string, such as `pm-34429-invite-link-auto-confirm`. The server holds its value. Each codebase that cares declares the same string in its own language. The value reaches the apps in the answer to `GET /config`.

The client side of flags, with the code for declaring and reading one, has its own page: [2.8 Config and feature flags](2-8-config-and-feature-flags.md). This chapter is the cross-repo view.

**One flag, three declarations (example).** The flag below is real and exists in all three repos today.

<!-- tabs:start -->
<!-- tab: server (C#) -->
```code lang=csharp title="server/src/Core/Constants.cs"
[FlagKeyCollection]
public static partial class FeatureFlagKeys
{
    /* Admin Console Team */
    // ...
    public const string InviteLinkAutoConfirm = "pm-34429-invite-link-auto-confirm";
```
The server's list of flag names. A server endpoint can be switched off as a whole with one line above it, `[RequireFeature(FeatureFlagKeys.InviteLinkAutoConfirm)]`. While the flag is off, that endpoint answers 404.

<!-- tab: clients (TypeScript) -->
```code lang=ts title="clients/libs/common/src/enums/feature-flag.enum.ts"
export enum FeatureFlag {
  /* Admin Console Team */
  InviteLinkAutoConfirm = "pm-34429-invite-link-auto-confirm",
  // ...

export const DefaultFeatureFlagValue = {
  /* Admin Console Team */
  [FeatureFlag.InviteLinkAutoConfirm]: FALSE,
```
The name, and the value to use when the server did not send one. Code reads it with `configService.getFeatureFlag$(FeatureFlag.InviteLinkAutoConfirm)`.

<!-- tab: sdk-internal (Rust) -->
```code lang=rust title="sdk-internal/crates/bitwarden-core/src/client/flags.rs"
pub struct Flags {
    // ...
    #[serde(alias = "pm-34429-invite-link-auto-confirm")]
    pub invite_link_auto_confirm: bool,
```
One field per flag the SDK cares about. The `alias` line says which server name fills the field. A missing flag is `false`.
<!-- tabs:end -->

**How the value travels** (FACT):

1. **The server works out the value.** Bitwarden's cloud servers ask LaunchDarkly, passing only ids and non-identifying attributes such as the app's version and device type.
2. **The apps ask the server.** `GET /config` returns, in a field called `featureStates`, every flag the server knows that has a value ([`ConfigController.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Controllers/ConfigController.cs), [`ConfigResponseModel.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Models/Response/ConfigResponseModel.cs)). A flag with no value is left out, and the app uses its own default for it.
3. **The apps cache the answer.** The TypeScript apps keep it per account, used while that account is unlocked, and otherwise per server address. There is no refresh timer. An app refetches when it reads the config, or (web, browser and desktop) finishes a sync, and its stored copy is more than an hour old ([`default-config.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/config/default-config.service.ts)).
4. **The TypeScript apps pass the flags to the SDK.** They call `load_flags` on the SDK client with the true/false flags only ([`default-sdk.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/services/sdk/default-sdk.service.ts)).

**How many flags there are today** (FACT, counted at the commits below):

| Where | Flags | Platform's share |
|---|---|---|
| `server`, `FeatureFlagKeys` | 170 | 8 |
| `clients`, `FeatureFlag` enum | 65 | 5 |
| `sdk-internal`, `Flags` struct | 5 | not grouped by team |

Part of the difference is the 19 flags under "Mobile Team" in the server's list. INFERENCE: the rest is mostly flags only the server reads, and flags kept for older apps.

**Platform's five flags in `clients`** are `FedRampGovRegion`, `ContentScriptIpcChannelFramework`, `ManagedDeviceFramework`, `PM30935_FlightRecorderTsLogging` and `PM47525_DesktopJsonFileStorage`. The Flight Recorder is the new in-app log recorder, covered on [page 3.6](3-6-flight-recorder.md).

**Rules that are easy to get wrong:**

- **A flag is meant to turn something on (FACT):** the comment above the defaults says "DO NOT enable previously disabled flags, REMOVE them instead." A flag that is finished is deleted, not flipped to true.
- **A self-hosted server does not reach LaunchDarkly (FACT):** the server clears its LaunchDarkly key when it is self-hosted, with the comment "Self-hosted instances must never contact LaunchDarkly" ([`ServerSdkCompatibilityExtensions.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServerSdkCompatibilityExtensions.cs)). Flag values can still be written into the server's own settings. The docs call that unsupported outside Bitwarden's internal testing.
- **Tests can force a flag on (FACT):** the apps hold a local table of overrides that wins over the server's answer. The end-to-end tests use it ([`feature-flags.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/e2e/src/feature-flags.ts)).
- **A "feature" in the SDK's `Cargo.toml` is a different thing (FACT):** that is a build-time option that decides what gets compiled in. It cannot be changed after the build. Page 2.8 has a chapter on this.

<!-- chapter: Releases -->

**The answer first:** about once a month, `main` is frozen into a branch named `rc`, tested, tagged and released. Each app and the server get their own tag. The workflows that do the publishing are in a private repo.

**The version number** (FACT, [`version-compatibility.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/version-compatibility.md)): versions are written `YYYY.M.patch`, the docs call the second number the "major version", and a major version usually ships once a month. So `2026.11.3` is patch 3 of major version `2026.11`.

| What | Newest tag | Version on `main` today |
|---|---|---|
| Server | `v2026.11.3` | 2026.11.3 |
| Web vault | `web-v2026.11.3` | 2026.11.3 |
| Browser extension | `browser-v2026.11.1` | 2026.11.1 |
| Desktop app | `desktop-v2026.11.1` | 2026.12.0 |
| CLI | `cli-v2026.11.2` | 2026.11.2 |
| iPhone and Android apps | `v2026.12.0-bwpm` | not read |

The apps release on their own schedules, which is why the numbers differ. The desktop version on `main` is ahead of its newest tag because a workflow raises it on `main` whenever a non-beta `desktop-v*` tag is pushed ([`version-auto-bump-desktop.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/version-auto-bump-desktop.yml)).

**The branches** (FACT, [`branching.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/branching.md)):

- **`main`:** where all work merges.
- **`rc`:** cut from `main` on the first business day after a date called Development Complete. Used for regression testing, which means re-testing that old features still work. It is the source of the release, and it is deleted afterwards.
- **`hotfix-rc`:** cut from the release tag of the release that needs the fix. In `clients` there is one per app: `hotfix-rc-web`, `hotfix-rc-desktop`, `hotfix-rc-browser`, `hotfix-rc-cli`.
- **Fixes:** the docs say a hotfix merges to `main` first and is then cherry-picked onto the hotfix branch. `clients` has a workflow for cherry-picks, with `rc` and each hotfix branch as destinations ([`cherry-pick.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/cherry-pick.yml)).

**Where each thing goes when released:**

| What | Where it goes | How sure |
|---|---|---|
| Server | Container images, deployed to Bitwarden's cloud and published for self-hosting | FACT that [`build.yml`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/.github/workflows/build.yml) builds and signs the images. The production deploy is not in the public repos |
| Web vault | A container image, deployed next to the server | FACT that it is built as an image. The docs say the web client is left out of the server's compatibility count because "it's deployed alongside the server" |
| Browser extension | The Chrome, Edge, Firefox and Opera stores. The Safari extension ships inside the Mac desktop app | FACT that [`build-browser.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/build-browser.yml) makes a package for each. Submission is not in the public repos |
| Desktop app | Installers plus an auto-update feed. The update is offered to a percentage of users first | FACT: [`retrieve-current-desktop-rollout.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/retrieve-current-desktop-rollout.yml) reads that percentage from the public update file |
| CLI | npm and downloadable binaries | FACT that [`publish-cli.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/publish-cli.yml) publishes to npm and [`build-cli.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/build-cli.yml) builds the binaries. Where the binaries are published is not in the public repos |

```callout tone=warning title="The release workflows are not in these repos"
The workflows that release, publish and deploy were removed from the public repos in May and June 2026 and moved to a private repo, `bitwarden/deploy`. What is left in public are the builds and a few triggers that point at it. So this page can tell you **what** a release is made of and not the exact steps. (FACT: the removal commits are `acc9811324` in `clients`, `93465a88e` in `server` and `95729444` in `sdk-internal`, and the `sdk-internal` README calls the `deploy` repo's publish workflow "internal access only".)
```

<!-- chapter: Parts that ship at different times -->

**The answer first:** the server, each app and each self-hosted install update on their own clocks. So every change has to work with neighbours that are older or newer. The rule is two monthly versions in each direction.

**The rule** (FACT, quoted from [`version-compatibility.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/version-compatibility.md)): "Every server release has to work with clients that are up to two major versions older or newer than it." The same holds for apps against servers.

**Example:** server `2026.11` has to work with apps from `2026.9` through `2027.1`.

**What that means when you change something:**

| You want to | Do this |
|---|---|
| Add a field to a request or response | Add it as optional. Old apps ignore it, old servers do not send it |
| Rename or remove a field | Wait three major versions after the last app release that used it |
| Change behaviour | Put it behind a flag |
| Remove a flag | Delete the checks from the apps and the server, but keep the flag's name on the server until three major versions after the last app release that asked for it |
| Change a database table | Make the change in steps, so the previous server release still runs against the new tables |

The last row has a name, Evolutionary Database Design, and a doc ([`edd.mdx`](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/database-migrations/edd.mdx)). The docs say there is no automated test for it, and that it is up to the developer making the change to check it against the released server.

**Does the server ever refuse an old app?** In one case (FACT). The sign-in validator refuses a request that has no `Bitwarden-Client-Version` header. Apart from that, it refuses by version only when the account uses the newer account encryption format (called V2 in the code) and the app is older than a fixed minimum: `2026.10.1`, or `2026.10.2` for the desktop app. The check is in [`ClientVersionValidator.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/RequestValidators/ClientVersionValidator.cs) and the minimums are in [`Constants.cs`](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/KeyManagement/Constants.cs).

<!-- chapter: How an SDK change reaches the apps -->

**The answer first:** the apps do not build the Rust SDK. They install a published build of it by version. Each merge to the SDK's `main` triggers a new published build, and a bot opens or updates a pull request in each app repo to move to it.

```figure src=figures/1-5-sdk-bump.svg title="What one merge to sdk-internal sets off"
One merge produces three published builds, one per kind of app, and each has its own update pull request.
The npm row is the one the TypeScript apps use.
```

**In `clients`, step by step** (FACT, from the `sdk-internal` README and [`sdk-update.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/sdk-update.yml)):

```steps
1. An SDK pull request merges
The SDK's build workflow compiles the Rust to WebAssembly twice, once per licence, and asks the private deploy repo to publish.

2. Two npm packages are published
`@bitwarden/sdk-internal` and `@bitwarden/commercial-sdk-internal`, with a version such as `0.2.0-main.1332`. The SDK README says the last number is the run number of the publish workflow.

3. A bot updates one pull request in clients
The pull request is titled "Update sdk-internal to 0.2.0-main.1332" and lives on the fixed branch `sdlc/sdk-update`. If it is still open when the next SDK build arrives, the bot moves it forward. So one pull request can carry several teams' SDK changes. The bot stops moving it once a person or the Claude check in the next step has pushed a fix to it, or when it has the label `stop-updates`.

4. Claude reads the SDK changes
A workflow compares the two SDK versions, comments on anything that would break the TypeScript, and can push a fix ([`sdlc-sdk-update-evaluate.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/sdlc-sdk-update-evaluate.yml)).

5. A person reviews and merges it
From then on, every build of clients uses the new SDK.
```

**How often** (FACT, from `git log` in `clients`): the version in `package.json` went from `0.2.0-main.1116` on 13 Oct 2026 to `0.2.0-main.1332` on 11 Dec 2026. The run number rose by 216 in 59 days (INFERENCE: about that many publish runs). The bot's commits titled "Update sdk-internal to", from the one that moved to `1116` through the one that moved to `1332`, number 26, all authored by the bot.

**Which SDK build an app uses** is one line (two packages) in [`package.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/package.json). The automated dependency updater, Renovate, is told to leave those two packages alone.

```callout tone=risk title="A breaking SDK change blocks everyone until its clients change merges"
If an SDK change breaks the TypeScript that calls it, the bot's pull request stops building the moment the SDK change merges. Nobody else's SDK change can reach `clients` until that is fixed. The SDK README gives the order to follow: get the `clients` pull request approved first, merge the SDK change, move the `clients` branch to the new SDK version, get it approved again, merge. A check on every SDK pull request opened from a branch in the repo builds `clients` against it and comments with the result ([`detect-breaking-changes.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/detect-breaking-changes.yml)).
```

**Working on both at once.** To try an unmerged SDK change inside an app on your machine, you build the SDK locally and point `clients` at it with `npm link`. The steps are in the `sdk-internal` README and on [page 2.9](2-9-sdk-from-typescript.md).

**The other direction: the server's API into the SDK** (FACT, [`update-api-bindings.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/update-api-bindings.yml)). The SDK holds generated Rust code for every server endpoint. A scheduled workflow regenerates it from the server's API description and opens two pull requests, titled "Update API bindings to" and "Update Identity bindings to", each followed by the server commit. The README says this runs every two weeks. The schedule in the workflow is every Monday, and the step meant to skip odd weeks ends only itself, so the later steps still run. GitHub's public run history shows scheduled runs on consecutive Mondays. INFERENCE: so a new server endpoint usually gets a bindings pull request within a week, or sooner if someone runs the workflow by hand.

The mobile rows of the figure are covered on [page 1.6](1-6-mobile-apps.md).

<!-- chapter: The tests -->

**The answer first:** most tests are unit tests that run on every pull request. Tests that drive a real app against a real server are new in `clients`, live in the `e2e/` folder, and do not block a merge yet.

| Layer | What it tests | Size today | Runs |
|---|---|---|---|
| Jest unit tests, `clients` | One class or component, everything else faked | 1,887 `*.spec.ts` files | Every pull request, required |
| Storybook stories, `clients` | How each UI component looks, by screenshot | 263 story files | Pull requests that change UI files, required |
| Rust tests, `sdk-internal` | One function or module. Also run compiled to WebAssembly | about 4,100 test functions | Every pull request. The native run is required |
| SDK end-to-end tests, `sdk-internal/e2e` | The built WebAssembly, Swift and Kotlin packages, called the way an app calls them | 41 test files for WebAssembly, 4 Swift, 4 Kotlin | Every pull request |
| .NET tests, `server` | Unit tests, plus integration tests, most of which start a whole service in memory | 40 test projects, 10 of them integration | Every pull request, required |
| Database tests, `server` | The same data-access tests against each supported database | not counted | Pull requests that touch the database |
| Playwright end-to-end tests, `clients/e2e` | A real browser, extension or desktop app, signed in to a real server | 23 test files | Nightly, on request, and on pull requests that change `e2e/` |

"About 4,100" is a count of test markers in the Rust source, so it is approximate.

**The new `e2e/` folder in `clients`** (FACT, from [`README.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/e2e/README.md) and the two decision records about it):

- **It is about two months old.** The first commit is from mid-October 2026 (author date 15 Oct). Its 23 test files cover signing in, PIN unlock, passkeys, biometric unlock, the SSH agent, unlocking one app from another, and seven web vault tests for PAM (privileged access management).
- **It uses Playwright,** a tool that drives a real browser from a TypeScript test. It can also drive the extension and the Electron desktop app.
- **The older end-to-end tests are somewhere else.** They are Selenium tests written in C#, in a separate repo. ADR 0043 counts over 1,400 test methods for the web vault, extension and desktop. The decision to write new ones next to the code, in Playwright, is recorded in ADR 0042 (status Accepted, dated 8 Dec 2026) and ADR 0043 (status Proposed).
- **A test can make its own data.** A test that needs its own users, organizations or items asks a small server-side tool called the Seeder API to create them, and deletes them at the end. The other tests sign in to a shared test account. In CI no Seeder account is configured yet, so the tests that need one are skipped there.
- **It runs nightly, and on a pull request when asked.** Adding the label `ci:km-e2e-tests` to a pull request runs it. It also runs when a pull request changes `e2e/` itself ([`test-e2e-usdev.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/test-e2e-usdev.yml), [`test-e2e-usdev-changes.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/test-e2e-usdev-changes.yml)).
- **In CI the web tests do not test your pull request.** They drive the web vault already deployed to a test environment named usdev. The browser and desktop tests do build from the pull request.

```filetree
clients/e2e/
  playwright.web.config.ts -- one config per kind of app
  playwright.browser.config.ts
  playwright.desktop.config.ts
  playwright.shared.config.ts -- tests that need two apps at once
  src/ -- helpers the tests share
    seeder/ -- creates and removes test accounts through the Seeder API
    feature-flags.ts -- turns flags on for a test
    login.ts
  tests/
    web/
    browser/
    desktop/
    shared/
```

**Where people test by hand** (FACT, from the docs): QA tests a change before it merges, on the pull request's branch, or in `main` for work behind a flag. Regression testing happens on `rc`. The label `needs-qa` blocks a merge, through the `Enforce Label` check.

<!-- chapter: A real flag, followed through three repos -->

**The answer first:** this is one example, read from `git log`. One flag reached the server in July 2026, the web app in September and the SDK in November. It is still in all three, so by the docs' rule the feature is still off on self-hosted servers.

| When | Repo | What changed |
|---|---|---|
| 9 Jul 2026 | `server` | A new endpoint is added, switched off by `[RequireFeature(FeatureFlagKeys.InviteLinkAutoConfirm)]`. It answers 404 until the flag is on. Commit `1d4a4d418` |
| 15 Sep 2026 | `clients` | The web app adds the flag to its enum, default off, and reads it in the invite dialog. Commit `98d1d7a5cc` |
| 11 Nov 2026 | `sdk-internal` | The SDK adds `invite_link_auto_confirm` to its `Flags` struct, because the same flag now also decides something the SDK does. Commit `187a3470` |
| after 11 Nov | `clients` | The SDK change arrives through one of the bot's "Update sdk-internal to" pull requests. Which one was not traced |

**What the example shows:**

- **The server goes first.** A server endpoint can sit unused for months. An app that calls an endpoint the server does not have yet would break.
- **One flag name, three typed declarations.** A C# constant, a TypeScript enum member, a Rust struct field. No check that the three strings match was found in the three repos. INFERENCE: a typo in one of them would show up as a flag that never turns on.
- **Removal has not started.** The flag is present in all three repos at the commits read.

**A faster example:** the flag `p384-passkeys` was added to the server and to `clients` on 7 Dec 2026, and to `sdk-internal` on 8 Dec 2026. Small changes can cross all three repos in a day or two.

<!-- chapter: Sources and limits -->

**Where the docs and the code differ** (the right column is what the code does at the commits read):

| The docs say | The code says |
|---|---|
| Reviews are required to merge to `master` | The branch is `main` |
| The web hotfix branch is `hofix-rc-web` | `hotfix-rc-web`, in [`cherry-pick.yml`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/workflows/cherry-pick.yml) |
| Read a flag with `getFeatureFlagBool()`, `getFeatureFlagString()` or `getFeatureFlagNumber()` | Those do not exist. The methods are `getFeatureFlag$()`, `getFeatureFlag()` and `userCachedFeatureFlag$()` |
| The SDK README's example version is `0.1.0-main.470` | Published versions today are `0.2.0-main.N` |
| New flags should preferably go in a smaller collection owned by a team or feature | All 170 flags are in the shared `FeatureFlagKeys` class. The one other collection, `InvoicingFeatureFlags`, is empty so far |
| The SDK README says the API bindings update is scheduled every two weeks | The workflow runs every Monday. Its odd-week check does not stop the job |
| Apps refetch flags at startup, hourly, on sync and when the server address changes | Partly. There is no hourly timer. An app refetches when it reads the config, or finishes a sync, and its stored copy is more than an hour old (`RETRIEVAL_INTERVAL` in the config service) |

**Not checked:**

- **The private `bitwarden/deploy` repo.** The real release, store submission and production deploy steps are there. Nothing on this page about those steps was read in code.
- **The merge method and approval count of `sdk-internal`.** Only its required checks were publicly readable.
- **The shared `Enforce Label` workflow** is not in these four repos. Its rules were read in `bitwarden/gh-actions` on GitHub, on its `main` branch, not at a pinned commit. The same goes for how the server's flag library fills `featureStates`, read in `bitwarden/dotnet-extensions`.
- **How flags are targeted inside LaunchDarkly,** and who is allowed to turn one on. The docs say a new flag is requested through an engineering manager.
- **Test counts are counts of test files,** not of individual tests, except the Rust figure, which is a count of test markers, and the server figure, which is a count of test projects.
- **Which SDK build first carried the example flag into `clients`.**

**Commits read:**

| Repo | Commit | Dated |
|---|---|---|
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

GitHub's branch rules, the mobile repos' tags and the bindings workflow's run history were read on GitHub on 13 Dec 2026.

**Next:** [1.6 The mobile apps](1-6-mobile-apps.md).
