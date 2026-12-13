---
title: The mobile apps
objective: See how the iPhone and Android apps are built, how the same Rust SDK gets inside them, and what they do for themselves that the TypeScript apps do not.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: sdk-internal https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
repo: server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: contributing-docs https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3
repo: ios https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e
repo: android https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284
---

<!-- chapter: Start here -->

This is page 1.6 of the set. It covers the two native mobile apps, at the level of how they fit with everything else. The other pages are listed on the [index](0-start-here.md).

**The short version:**

- **Two native apps, two repos, no shared code with `clients` (FACT):** the iPhone app is Swift in `bitwarden/ios`. The Android app is Kotlin in `bitwarden/android`.
- **The shared part is the Rust SDK (FACT):** both apps load the same `sdk-internal` library the TypeScript apps load, built for phones through a tool called UniFFI.
- **The two apps are built alike (INFERENCE from both architecture docs):** the same folders by team (Auth, Autofill, Platform, Tools, Vault, and a few more such as Billing) and the same layers, under different names.
- **Today the SDK does the encryption and the apps do the rest (FACT):** each app has its own HTTP client, its own database and its own sync.
- **That split is moving (FACT):** behind a feature flag that is off by default, both apps hand whole item operations, HTTP included, to the SDK.
- **Each repo builds two products (FACT):** Password Manager and Authenticator.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means it was read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means it was reasoned from those facts and not read directly. Treat it as a careful guess.
```

**A step-through: saving an edited item on a phone.** Both apps are shown side by side, because at each step they do the same thing with a differently named class.

```stepper figure=figures/1-6-layers.svg title="Saving an edited item, in both mobile apps"
counter: ios | In the iPhone app
counter: android | In the Android app
code: i-screen ios BitwardenShared/UI/Vault/VaultItem/AddEditItem/AddEditItemProcessor.swift | the edit screen's logic
code: a-screen android app/src/main/kotlin/com/x8bit/bitwarden/ui/vault/feature/addedit/VaultAddEditViewModel.kt | the edit screen's logic
code: i-core ios BitwardenShared/Core/Vault/Repositories/VaultRepository.swift | updateCipher
code: a-core android app/src/main/kotlin/com/x8bit/bitwarden/data/vault/manager/CipherManagerImpl.kt | updateCipher
code: i-e-sdk ios BitwardenShared/Core/Platform/Services/ClientService.swift | the wrapper around the SDK client
code: a-e-sdk android app/src/main/kotlin/com/x8bit/bitwarden/data/vault/datasource/sdk/VaultSdkSource.kt | the wrapper around the SDK client
code: sdk sdk-internal crates/bitwarden-uniffi/src/vault/ciphers.rs | the item functions the phone build exposes
code: i-http ios BitwardenShared/Core/Vault/Services/API/Cipher/CipherAPIService.swift | updateCipher (PUT /ciphers/{id})
code: a-http android network/src/main/kotlin/com/bitwarden/network/api/CiphersApi.kt | PUT ciphers/{cipherId}
code: i-store ios BitwardenShared/Core/Vault/Services/Stores/CipherDataStore.swift | items in Core Data
code: a-store android app/src/main/kotlin/com/x8bit/bitwarden/data/vault/datasource/disk/VaultDiskSource.kt | items in Room

# Two apps with the same shape
parts: i-screen a-screen i-core a-core i-store a-store i-http a-http sdk
key: Each app has screens, a middle layer, its own storage and its own HTTP client, and both call one Rust SDK.
set: ios=Swift and SwiftUI, android=Kotlin and Jetpack Compose
The vault is unlocked, so the SDK already holds the account's keys in memory. Storage holds the items in encrypted form.

# You tap Save
parts: i-screen a-screen
key: The screen's logic class receives the tap. It is the only place that screen's state changes.
changed: The edited item exists only in the screen's state, readable.
set: ios=AddEditItemProcessor, android=VaultAddEditViewModel
On iOS that class is called a Processor. On Android it is a ViewModel. Both take actions in and give one state object out.

# The screen asks the middle layer
parts: i-screen i-e-ask i-core a-screen a-e-ask a-core
key: For the save, the screen does not touch storage, HTTP or the SDK. It asks a repository.
set: ios=VaultRepository.updateCipher, android=CipherManagerImpl.updateCipher
A repository is the class a screen talks to. Behind it are classes with one job each, called Services on iOS and Managers on Android. On Android the repository hands this call to a manager, `CipherManagerImpl`.

# The SDK encrypts the item
parts: i-core i-e-sdk a-core a-e-sdk sdk
key: The readable item goes into the SDK and an encrypted item comes back. The app passes no key in: the SDK uses the keys it already holds.
changed: The item now also exists encrypted.
set: ios=ciphers().encrypt(cipherView:), android=VaultSdkSource.encryptCipher
This is the same Rust code that encrypts an item in the browser extension. Page 1.2 explains what it does.

# The app sends it to the server itself
parts: i-core i-e-send i-http a-core a-e-send a-http
key: The app, not the SDK, makes the HTTP call: PUT /ciphers/{id}.
changed: The server has the new encrypted item.
set: ios=CipherService.updateCipherWithServer, android=CiphersService.updateCipher
Each app has its own HTTP client and its own request and response models, written by hand in Swift and in Kotlin. For an item you can see but not edit, the iPhone app sends `PUT /ciphers/{id}/partial` instead, which changes only your folder and favourite mark.

# The app stores the server's reply
parts: i-core i-e-save i-store a-core a-e-save a-store
key: The encrypted item the server returned is written to the phone's database.
changed: Storage has the new encrypted item.
set: ios=CipherDataStore (Core Data), android=VaultDiskSource (Room)
Storage only ever holds encrypted items. That is the same rule as in the TypeScript apps.

# The list redraws from storage
parts: i-store i-core i-e-sdk a-store a-core a-e-sdk sdk i-screen a-screen
key: The database change is the signal. The middle layer decrypts the list again through the SDK and the screen redraws.
changed: The screen shows the edited item.
set: ios=ciphersPublisher, android=getCiphersFlow
Neither app updates the list by hand after a save. Both observe the database and react. On iOS the chain is: `CipherService` writes the item into Core Data, `CipherDataStore.cipherPublisher` emits, `VaultRepository.vaultListPublisher` rebuilds the list, and `VaultListProcessor` sets the new state.
```

<!-- chapter: What is in each repo -->

**The answer first:** each repo holds the Password Manager app, the Authenticator app, and the system extensions a phone needs for autofill and sharing. Almost all Password Manager code is in one shared module.

<!-- tabs:start -->
<!-- tab: ios -->

```filetree
ios/ -- Swift. About 2,800 Swift files.
  Bitwarden/ -- the Password Manager app itself: a thin shell
  BitwardenShared/ -- nearly all Password Manager code
    Core/ -- repositories, services, storage. Folders by team: Auth, Autofill, Billing, Platform, Tools, Vault.
    UI/ -- screens. The same team folders.
  BitwardenAutoFillExtension/ -- fills passwords and passkeys in other apps
  BitwardenActionExtension/ -- autofill from the share sheet
  BitwardenShareExtension/ -- makes a Send from the share sheet
  BitwardenNotificationExtension/ -- rewrites a push message before it is shown
  BitwardenWatchApp/ -- the Apple Watch app
  Authenticator/ AuthenticatorShared/ -- the Authenticator app
  AuthenticatorBridgeKit/ -- how the two apps share one-time-code data
  BitwardenKit/ -- code both apps share, with some small SDK wrappers. The main one, ClientService, is in BitwardenShared
  Networking/ -- the HTTP client, a small local package
  project-pm.yml -- the Xcode project is generated from these files
  Docs/Architecture.md -- the repo's own architecture guide
```

<!-- tab: android -->

```filetree
android/ -- Kotlin. About 2,700 Kotlin files.
  app/ -- the Password Manager app
    src/main/ -- data/ and ui/, each with folders by team: auth, autofill, credentials, platform, tools, vault (data/ also has billing and tiles)
    src/standard/ -- only in the Play Store build: Google push, billing
    src/fdroid/ -- only in the F-Droid build: the same things without Google services
  authenticator/ -- the Authenticator app
  authenticatorbridge/ -- how the two apps talk to each other
  network/ -- the HTTP client and its request and response models
  data/ -- shared data code, such as reading the server's config
  core/ -- shared models, including the feature flag list
  ui/ -- shared Compose components and the base ViewModel
  gradle/libs.versions.toml -- every dependency version, including the SDK
  docs/ARCHITECTURE.md -- the repo's own architecture guide
```

<!-- tabs:end -->

- **Each repo has its own architecture guide (FACT):** [`Architecture.md`](https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e/Docs/Architecture.md "ios/Docs/Architecture.md") and [`ARCHITECTURE.md`](https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284/docs/ARCHITECTURE.md "android/docs/ARCHITECTURE.md"). They list more of the current targets and modules than the mobile pages in the contributing docs (see the last chapter).
- **Size, for scale (FACT, counted over the tracked files at the commits read):** about 358,000 lines of Swift and 478,000 lines of Kotlin, tests included. The `clients` repo has about 1.1 million lines of TypeScript.
- **Android has two builds of the same app (FACT):** `standard` for the Play Store, and `fdroid` with no Google services, which means no push.

<!-- chapter: The same layers, two sets of names -->

**The answer first:** read one app and you can find your way in the other. The table gives the names side by side, with the nearest thing in the TypeScript apps.

| Layer | iPhone app | Android app | Nearest thing in `clients` (INFERENCE) |
|---|---|---|---|
| **What you see** | A SwiftUI `View` | A Compose `Screen` | An Angular component's template |
| **Screen logic** | `Processor`, with a `State` and a `Store` | `ViewModel`, with one state object | The component class |
| **Moving between screens** | `Coordinator` | A `Navigation` file per screen | The Angular router |
| **What screens ask** | `Repository` | `Repository` | A domain service such as `CipherService` |
| **One job each** | `Service` | `Manager` | Smaller services |
| **Storage** | `DataStore` (Core Data), Keychain | `DiskSource` (Room), encrypted preferences | The state framework in `libs/state` |
| **HTTP** | `APIService`, on the local `Networking` package | A Retrofit `Api` and `Service` | `ApiService` |
| **The SDK** | `ClientService` | `SdkClientManager` and `SdkSource` classes | `SdkService` |
| **Wiring it together** | One `ServiceContainer`, by hand | Hilt, a dependency injection library | Angular's injector |

**Rules both apps state in their guides (FACT):**

- **One state per screen.** The screen draws from one state object and never changes it directly.
- **Actions in, one state out.** A tap becomes an action. On iOS, work that has to wait (a network call, for example) goes in as a separate kind of message called an effect, so it is kept apart from plain state changes.

**One rule differs between the two apps (FACT):**

- **Android's lower layers do not throw.** Data sources return a result value, and repositories return their own result types.
- **iOS's lower layers do throw.** Services and repositories are `throws` functions, and the Processor catches the error and shows it.

<!-- chapter: How the SDK gets into each app -->

**The answer first:** every merge to the SDK's main branch builds a package for each phone platform. A workflow then opens a pull request in each mobile repo that moves its pinned version forward.

| | iPhone app | Android app |
|---|---|---|
| **Package** | A Swift package, `BitwardenSdk` | A Maven package, `com.bitwarden:sdk-android` |
| **Where it is published** | The public repo `bitwarden/sdk-swift` | GitHub Packages. Downloading needs a GitHub token. |
| **Where the version is pinned** | [`project-common.yml`](https://github.com/bitwarden/ios/blob/85c534c658480d38b7456c2347da69a248b4ef6e/project-common.yml "ios/project-common.yml") | [`libs.versions.toml`](https://github.com/bitwarden/android/blob/de421f91faa241fb729447485f7612a4a7366284/gradle/libs.versions.toml "android/gradle/libs.versions.toml") |
| **Pinned at the commits read** | A `sdk-swift` revision whose comment names SDK commit `569e775` | SDK commit `569e7756` |
| **Built by, in `sdk-internal`** | [`build-swift.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/build-swift.yml) | [`build-android.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/.github/workflows/build-android.yml) |
| **Working against a local SDK** | A config file points at your `sdk-internal` checkout | A `localSdk` setting uses your local Maven folder |

- **Both apps were on the same SDK commit (FACT):** it was dated 9 Dec 2026, 21 commits behind the SDK's main branch at the commit read.
- **The version string names the SDK commit (FACT):** `4.0.0-10849-569e7756` is the SDK's Cargo version, the build workflow's run number, and the short commit hash.
- **The bindings are generated (FACT):** one crate, [`bitwarden-uniffi/`](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-uniffi), describes what phones can call. UniFFI generates the Swift and Kotlin from it. Page [3.2](3-2-wasm-and-mobile.md) explains how.
- **One SDK client per account (FACT):** both apps keep a map from user ID to an SDK client, so each account's keys stay in its own client.

<!-- chapter: What the app does and what the SDK does -->

**The answer first:** today the SDK is the mobile apps' encryption library and little more. The apps are moving towards the same split the TypeScript apps are moving towards, where the SDK also talks to the server.

| Job | Who does it today | Notes |
|---|---|---|
| **Unlock and hold keys** | SDK | The app passes in the password or a stored key |
| **Encrypt and decrypt items, folders, Sends** | SDK | |
| **Passkey signing, one-time codes, generators** | SDK | |
| **HTTP to the server** | App | Hand-written request and response models in each app |
| **Sync** | App | Each app fetches `/sync` and replaces its database |
| **Storage** | App | Core Data or Room |
| **Push, autofill, biometrics** | App | These need the phone's own APIs |

**The move, behind a flag (FACT):**

- **The flag is `pm-44389-mobile-sdk-cipher-operations`,** declared in both apps with a default of off.
- **With it on, saving an item is one SDK call.** The SDK encrypts, sends the request, and writes the result into the app's database.
- **The app lends the SDK its database.** Each app implements a small repository interface, `SdkCipherRepository`, over its own Core Data or Room store, and registers it with the SDK.
- **The step-through at the top shows the flag off.** With it on, steps 4 to 6 collapse into one call into the SDK.

```callout tone=tip title="Why this matters on the TypeScript side"
The same SDK functions serve the browser extension, the desktop app and both phones. A change to how the SDK creates or edits an item is a change to all of them, and the mobile apps pick it up on their next SDK bump.
```

<!-- chapter: Things only a phone has -->

**The answer first:** the parts with no equal in `clients` are the ones that plug into the phone's operating system.

| Feature | iPhone app | Android app |
|---|---|---|
| **Filling logins in other apps** | An AutoFill extension, a separate small program the system starts | Three system services: Autofill, Accessibility, and Credential Manager for passkeys and passwords |
| **Push** | Apple's push service | Google's Firebase messaging, in the Play Store build only |
| **Biometric unlock** | A Keychain item the system releases after Face ID or Touch ID | A Keystore key that needs a fingerprint or face to use |
| **Sharing codes with Authenticator** | A shared database and keychain between the two apps | A bound service between the two apps |
| **Other** | Apple Watch app, share sheet extensions | Quick Settings tiles, an F-Droid build |

- **Push carries the same message types as on the other apps (FACT):** the mobile enums use the same numbers as the server's `PushType`, for the subset they handle. Page [4.3](4-3-push-and-notifications.md) covers the server side.
- **An extension is a separate process with its own memory limit (INFERENCE from the platform, not from the repo):** this is why the iOS code is split into a shared framework that both the app and its extensions load.
- **Android keeps class names from the app it replaced (FACT):** comments in the manifest say the autofill, accessibility, credential provider and Quick Settings tile service names refer to the legacy Xamarin app's names and must always match, so that the app can properly query whether it is providing those services. INFERENCE: this matters most for people who chose Bitwarden as their provider before the native app replaced the old one.

<!-- chapter: Flags, tests and releases -->

**The answer first:** the mobile apps follow the same habits as the other repos with their own tools.

- **Feature flags (FACT):** both apps read the same `GET /config` response as the other apps. Each declares its flags in one file: 23 in the iPhone app, 25 in the Android app (24 for Password Manager and 1 for Authenticator, not counting three keys that exist only for tests).
- **Tests (FACT):** iOS has about 870 test files and uses snapshot images of screens (834 reference images). Android has about 670 Kotlin files in unit test folders and a small set of on-device tests (24 files), on a weekday schedule that runs only when a repository setting turns it on.
- **Ownership (FACT):** in each repo's `CODEOWNERS`, the default rule names one mobile team (`@bitwarden/team-ios` or `@bitwarden/team-android`). `.github/`, AI tooling files and Docker files have other owners. Page [1.4](1-4-teams-and-ownership.md) has the detail.
- **Releases (FACT for the tools, not traced):** both repos have `fastlane` scripts. On iOS, fastlane submits to the App Store, and a build workflow uploads to TestFlight with `xcrun altool`. On Android, fastlane uploads to the Play Store and builds the F-Droid APK. Versions use the year and month (`2026.4.0` in the iOS project, `2026.11.0` in the Android version catalog).
- **History (FACT):** the native apps replaced a single cross-platform app written in C# (Xamarin, later MAUI). Its repo, `bitwarden/mobile`, is archived.

<!-- chapter: Sources and limits -->

**Where the contributing docs and the code differ (FACT, both read):**

- **The iOS architecture page** in the contributing docs lists the app's targets without the notification extension, the Authenticator app or the shared kits. The repo's own `Docs/Architecture.md` lists all three.
- **The Android architecture page** describes the app as two top-level packages, `data` and `ui`, with five team sub-packages. The repo has several modules (`core`, `data`, `network`, `ui` and others), which its own `docs/ARCHITECTURE.md` describes.
- **The push deep dive** still links to the archived Xamarin repo for its Android half.

**Not checked:**

- **Nothing was built or run.** Every claim comes from reading source.
- **Whether the SDK item-operations flag is on for any users.** Only its default in the apps was read.
- **Release scripts** were only searched for their upload steps, not traced. **The Apple Watch app, the notification extension and the Android `cxf` module** were not read.
- **The Android package address:** the SDK publishes to a GitHub Packages address under `sdk-internal` and the app reads from one under `sdk`. It was not confirmed by building why both work.

**Commits read:**

| Repo | Commit | Date |
|---|---|---|
| `ios` | `85c534c658` | 11 Dec 2026 |
| `android` | `de421f91fa` | 11 Dec 2026 |
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e` | 11 Dec 2026 |
| `server` | `98d3ed2b` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |

Links on this page go to GitHub at the commits above.

**Next:** [1.7 Glossary](1-7-glossary.md).
