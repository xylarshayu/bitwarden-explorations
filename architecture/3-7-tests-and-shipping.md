---
title: 3.7 Tests, and how a new SDK version reaches the apps
objective: How the Rust SDK is tested, what a Rust test looks like to a TypeScript reader, what CI runs, and the path a merged SDK change takes through npm into the clients repository, including the check that warns about breaking changes and the loop for working on both repositories on one machine.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **The SDK and the apps are two repositories joined by an npm package. [FACT]** `clients` depends on `@bitwarden/sdk-internal` at one exact version. Today that version is `0.2.0-main.1332`.
- **Every merge to SDK `main` triggers the publish of a new version. [FACT for the trigger; the publish itself runs in a private repository.]** The version is `0.2.0-main.N`. The README describes no manual release step.
- **A bot then opens one pull request in `clients` that moves the version. A person merges it. [FACT]** The pull request is always on the branch `sdlc/sdk-update` and is updated in place when newer versions appear.
- **The breaking-change check does not stop an SDK change that breaks the apps from merging. [FACT]** The check type-checks `clients` against the SDK pull request and reports the result as a comment and a label. A detected break never fails the check's job. The job can still fail for other reasons, such as a `clients` run that outlasts its 15 minute watch limit or an Azure or token error. The break shows up later, in the bot's pull request.
- **Most SDK tests are Rust unit tests that live in the same file as the code. [FACT]** There are 4,173 test functions in the workspace crates. Most tests that touch the server fake it with a generated mock. No test in CI talks to a real Bitwarden server.
- **A second, smaller set tests the built npm package from TypeScript. [FACT]** 41 test files in `e2e/wasm` (CI runs 40 of them), run with vitest against a hand-written model of the server.
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md). How the Rust code becomes an npm package is on [3.2 WASM and mobile](3-2-wasm-and-mobile.md).

<!-- chapter: 1. The journey of one change -->

## From a Rust pull request to the apps

The figure has three lanes: the SDK repository, the npm registry, and the clients repository. Step through it to follow one change.

```stepper figure=figures/3-7-journey.svg title="How an SDK change reaches the clients repository"
code: ci .github/workflows/rust-test.yml | the Rust tests
code: build .github/workflows/build-wasm-internal.yml | builds both npm packages, triggers the publish
code: e-check .github/workflows/detect-breaking-changes.yml | starts the check in clients and writes the comment
code: check [Clients] .github/workflows/sdk-breaking-change-check.yml | the type check
code: bot [Clients] .github/workflows/sdk-update.yml | opens and updates the bot pull request
code: human [Clients] package.json | where the pin lives
code: pr README.md | the README section on shipping

# A pull request in sdk-internal
parts: pr
key: Work on the SDK starts as an ordinary pull request against main in the sdk-internal repository. The apps are not involved yet.

The change might add a function to a client struct, change a type that crosses into TypeScript, or fix something internal.

`CODEOWNERS` makes `@bitwarden/team-platform-dev` the default owner of every file, so a change outside any other team's folders goes to that team for review.

# CI runs on the pull request
parts: ci e-pr-ci
key: CI runs the Rust tests on three operating systems, the lint jobs, and a full WASM build with the TypeScript end-to-end tests.

- **Rust tests.** `cargo test --workspace --all-features` on Ubuntu, macOS and Windows (on macOS and Windows without the four binding crates). Chapter 3 lists what that covers.
- **Lint.** Formatting, Clippy with warnings treated as errors, unused dependencies, Bitwarden's own lint rules, and Prettier.
- **WASM build.** Both npm packages are built in release mode. The `e2e/wasm` tests run against the commercial package; the open source package is only type-checked against the test code.

# clients is type-checked against the build
parts: check e-check
key: The SDK's CI asks the clients repository to type-check its main branch against this pull request's build. The answer comes back as a comment and a label. A detected break never fails the job.

The SDK workflow starts `sdk-breaking-change-check.yml` in `clients`. That workflow downloads the open source package built in the last step, links it in place of the pinned one, and runs `npm run test:types` with a 10 minute limit. `test:types` runs the TypeScript compiler over each library in `libs/` (except `libs/shared`), plus one `typescript-strict-plugin` pass. The commercial package stays at the pinned version, so a break in a Bitwarden License API is not seen.

If the type check fails, the SDK pull request gets a comment saying so and the label `breaking-change`. The job itself still ends green. It can still fail for other reasons, such as a `clients` run that outlasts the 15 minute watch limit or an Azure or token error. Chapter 5 shows the lines that make it so.

For a pull request from a fork the check does not start on its own. A maintainer starts it by approving the latest commit and adding the label `ci:signed-build`, and has to do that again for each new commit.

# Merge to main
parts: merge e-ci-merge
key: After review the pull request is merged. From here everything is automatic until a person merges in clients.

The history of `main` shows one commit per merged pull request, which is what a squash merge gives.

A pull request labelled `breaking-change` can be merged like any other. The README asks the author to have the matching `clients` change approved first. Chapter 5 has that sequence.

# The build on main publishes to npm
parts: build npm e-merge-build e-build-npm
key: The same build workflow runs again on main and ends by asking an internal deploy repository to publish. The result is a new version of two npm packages.

The two packages are `@bitwarden/sdk-internal` (open source code only) and `@bitwarden/commercial-sdk-internal` (the same plus code under the Bitwarden License).

The version is `0.2.0-main.N`. The README says N is the run number of the publish. The publish step itself is in a repository the public cannot read, `bitwarden/deploy`.

The publish starts as soon as the build job succeeds. It does not wait for the `e2e/wasm` tests on main.

There is no changelog file; the bot pull request lists the SDK commits in its description. The npm version is not bumped by hand for each change: each merge to `main` leads to the next `0.2.0-main.N`. (The repository also has a manual `version-bump.yml` for crate versions that can cut an `rc` branch, and `build-wasm-internal.yml` also runs on pushes to `rc` and `hotfix-rc`. This page does not cover that path.)

# A bot opens a pull request in clients
parts: bot e-npm-bot
key: The clients repository has one rolling pull request, on the branch sdlc/sdk-update, titled "Update sdk-internal to <version>". A bot keeps it pointed at the newest version.

The publish sends an event to `clients`. The workflow `sdk-update.yml` then runs `npm install --save-exact` for both packages and commits the result as `bw-ghapp[bot]`.

If the pull request already exists, the bot rebuilds the branch from `main` with one new commit and force-pushes it; the pull request stays the same. So one bot pull request often carries several SDK merges from several teams.

A second workflow then runs an AI review of the version range and may add commits that fix call sites. Chapter 6 covers it.

# A person merges, and the pin moves
parts: human e-bot-human
key: An SDK change is live in the apps only when someone merges the bot's pull request. Until then clients main keeps building against the old version.

The pin is two lines in the root `package.json` of `clients`. Both packages must be on the same version; a lint script checks it.

Since 1 September 2026 the pin on `main` changed 52 times: 45 times by the bot and 7 times by a person.

# What this means when something breaks
parts: check bot npm
key: The type check on the SDK pull request is the early warning. The bot's pull request is where a break actually stops things, for every team at once.

If a breaking SDK change merges without its `clients` fix, the bot's pull request stops building. Because that pull request is shared, every team's SDK change now waits behind it. The README calls this the breaking-change window.
```

## The pin, as it is today

```code lang=json file=package.json
@note line=1: Both lines must name the same version. `npm run lint:sdk-internal-versions` fails otherwise.
    "@bitwarden/commercial-sdk-internal": "0.2.0-main.1332",
    "@bitwarden/sdk-internal": "0.2.0-main.1332",
```

Source: [`package.json in clients`](https://github.com/bitwarden/clients/blob/707d337e0a/package.json#L189-L191). Line 190 between them is another dependency.

- **There is no `^` or `~`. [FACT]** The version is exact. `npm install` never moves it on its own.
- **Renovate does not touch it. [FACT]** The tool that updates other dependencies is told to ignore these two.
- **A local `node_modules` can be behind the pin.** After the pin moves, an install made earlier still holds the older package until `npm ci` runs again.

<!-- chapter: 2. What a Rust test looks like -->

## One real test

This test checks that creating a folder sends the right request, decrypts the reply and stores the result. It is the test promised on [3.4 State, sync and the API](3-4-state-sync-api.md).

It sits at the bottom of the file that defines `create`, inside a block that only exists in test builds.

```code lang=rust file=crates/bitwarden-vault/src/folder/create.rs
@note line=1: Compile this module only when running tests. It is left out of the real build.
@note line=4: Bring everything from the file above into scope, private items included.
@note line=5: A helper that builds the client under test from three fakes.
@note line=7: A real key store holding a freshly made user key.
@note line=10: The API client passed in, which the test makes a mock.
@note line=11: An in-memory repository in place of IndexedDB or SQLite.
@note line=14: Marks an async test. Plain tests use `#[test]`.
@note line=17: Build a mock API client and say what it should do.
@note line=19: Expect one call to POST /folders ...
@note line=20: ... and answer it with this closure.
@note line=27: Checked when the mock is dropped: exactly one call, or the test fails.
@note line=29: The elided call ends in `.unwrap()`. On an error that panics, and a panic fails the test.
@note line=30: Like `expect(result).toEqual(...)`.
#[cfg(test)]
mod tests {
    // ... the other `use` lines
    use super::*;
    fn create_client(api_client: ApiClient) -> FoldersClient {
        FoldersClient {
            key_store: create_test_crypto_with_user_key(SymmetricCryptoKey::make(
                SymmetricKeyAlgorithm::Aes256CbcHmac,
            )),
            api_configurations: Arc::new(ApiConfigurations::from_api_client(api_client)),
            repository: Some(Arc::new(MemoryRepository::<Folder>::default())),
        }
    }
    #[tokio::test]
    async fn test_create_folder() {
        // ... folder_id is set to a fixed FolderId
        let client = create_client(ApiClient::new_mocked(move |mock| {
            mock.folders_api
                .expect_post()
                .returning(move |model| {
                    Ok(FolderResponseModel {
                        id: Some(folder_id.into()),
                        name: Some(model.unwrap().name),
                        // ... revision_date and object
                    })
                })
                .once();
        }));
        // ... let result = client.create(...) with the name "test", then .await and .unwrap()
        assert_eq!(
            result,
            FolderView {
                id: Some(folder_id),
                name: "test".to_string(),
                // ... revision_date
            }
        );
        // ... a second assertion reads the folder back from the repository
    }
    // ... a second test, test_create_folder_http_error
}
```

The excerpt is shortened: each `// ...` line marks removed code, and blank lines are dropped. Full text: [`the tests module in create.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/folder/create.rs#L90-L185).

## Three things to notice

- **The mock echoes the name back, so the test proves encryption happened. [FACT]** The closure returns `model.unwrap().name`, which is the encrypted name the client sent. The test then compares the decrypted result with the plain text `"test"`. That only passes if `create` encrypted before sending and decrypted after.
- **Nothing is patched at module level. [FACT]** Rust has no runtime module patching like `jest.mock`. A test can replace a dependency only if the code takes it as a value. `FoldersClient` holds its API client and repository as fields, so the test passes fakes in. See the table below for where each fake comes from.
- **The test can reach private code. [FACT]** `use super::*` imports the parent file's private items. Tests in a crate's `tests/` folder cannot do that; they see only what is `pub`.

## Reading a Rust test with TypeScript eyes

| Rust | Closest thing in Jest | Note |
|---|---|---|
| `#[test] fn name() { ... }` | `it("name", () => { ... })` | No `describe`. The module path is the grouping. |
| `#[tokio::test] async fn` | `it("...", async () => { ... })` | Tokio is the async runtime. The attribute starts one for this test. |
| `assert_eq!(a, b)` | `expect(a).toEqual(b)` | Compares by value. The type must implement `PartialEq`. |
| `assert!(matches!(x, Pattern))` | `expect(x).toMatchObject(...)` | Checks the shape of an enum value. |
| `.unwrap()` | letting an exception escape | A panic fails the test. Clippy forbids `unwrap` in real code and allows it in tests. |
| `mock.expect_post().returning(...)` | `jest.fn().mockImplementation(...)` | From the `mockall` library. |
| `.once()` | `expect(fn).toHaveBeenCalledTimes(1)` | Checked when the mock goes out of scope, with no line of code for it. |
| `#[cfg(test)] mod tests` | a `.spec.ts` file next to the source | Same file instead of a sibling file. |

## Where the fakes come from

| Fake | What it replaces | Where it is defined |
|---|---|---|
| `ApiClient::new_mocked(...)` | Every HTTP call to the server | Generated with the API bindings. 60 files call it. |
| `MemoryRepository<T>` | The client's storage (IndexedDB, SQLite, or a TypeScript repository) | Crate `bitwarden-test` |
| `create_test_crypto_with_user_key(...)` | Logging in and unlocking | `bitwarden-core`. It is public and in every build, not only test builds; by convention only tests call it. |
| `start_api_mock(...)` | The server, as a local HTTP server from the `wiremock` library | Crate `bitwarden-test`. Six files call it, against 60 for the mock client. |

<!-- chapter: 3. The layers of tests -->

## What exists

Counts are at the commit below, over the workspace crates in `crates/` and `bitwarden_license/` (the six lint tests under `support/lints`, outside the workspace, are not counted). A "test function" is one function with a test attribute.

| Layer | What it tests | Size | Runs in CI |
|---|---|---|---|
| Unit tests in the source file | One function or one client method, with fakes | 2,826 `#[test]` and 1,316 `#[tokio::test]`, in about 480 inline `#[cfg(test)]` modules. Includes the next row. | Yes, on three operating systems |
| Tests in a crate's `tests/` folder | The crate through its public interface only | Part of the count above | Yes |
| WASM tests | Code that only works in a JavaScript engine | 31 `#[wasm_bindgen_test]` | 22 of them, on Ubuntu. The 9 in `bitwarden-random` and `bitwarden-encoding` are not in the CI command. |
| IndexedDB tests | The state crate's real browser database code | One file, run in headless Chrome | Yes |
| Compile-fail tests | That wrong code does not compile, with the expected error | In three crates, using the `trybuild` library | Yes |
| `e2e/wasm` | The built npm package, called from TypeScript | 41 test files (40 in the CI run, plus one live-server suite that CI skips), 203 `it`/`test` calls plus 13 `it.each`/`it.skip`, vitest | Yes |
| `e2e/kotlin`, `e2e/swift` | The mobile bindings, called from Kotlin and Swift | 36 tests (18 Kotlin, 18 Swift) | Yes, in `build-android.yml` (Ubuntu) and `build-swift.yml` (macOS) |
| Test vectors | Fixed, committed cryptographic data for test accounts (users, organizations, account recovery, emergency access) | 15 JSON files in `test-vectors/` | Yes, read by the `e2e/wasm` tests |
| Memory test | That key material does not remain in a memory dump of a process | One crate, `memory-testing` | Yes, own workflow, when `bitwarden-crypto` or `memory-testing` change |
| Play tests | The CLI and the access connector against a real server | 23 uses of `#[play_test]` | **No.** The CLI ones are `#[ignore]`d and the access connector's `e2e` test target has `test = false`. |

## The e2e/wasm layer in one paragraph

These tests import the package that `build.sh` produced, through its Node build (`node/`, the package's `main` entry). `build.sh` generates it and the bundler build from the same compiled `.wasm`; a bundler would pick the package's `module` entry instead. They do not start a Bitwarden server. (The one exception, `rotate-user-keys.live.test.ts`, needs a real server and is left out of the default run.) Instead the folder holds a `server-emulator/`, a hand-written TypeScript model of the server that answers the SDK's HTTP requests, and a `client-emulator/` that plays the part of the app (storage, tokens).

This is the layer that can catch a mistake at the border between Rust and TypeScript: a type that serializes differently than the `.d.ts` says, or a function that panics when called from JavaScript.

## What is not tested

- **No test in CI talks to a real server. [FACT]** The Play tests and the live `e2e/wasm` suite are switched off in CI. The mock, wiremock and the server emulator are all models of the server kept in this repository. If the real server's behaviour differs from the model, these tests do not see it. The generated API bindings (page 3.4) keep the request and response shapes honest; they say nothing about behaviour.
- **There is no fuzzing and no property-based testing. [FACT]**
- **The apps mostly do not run the SDK in their unit tests. [FACT]** In `clients`, 31 spec files mock the package with `jest.mock("@bitwarden/sdk-internal", ...)`; 19 replace it entirely and 12 keep the real module and override parts. So a Jest test passing in `clients` says little about the Rust code behind the call.
- **Benchmarks exist but are not run in CI. [FACT]**
- **The protocol models in `protocols/` are checked by a workflow whose findings do not fail the build. [FACT]** Parse errors do fail it.

<!-- chapter: 4. What CI runs -->

## The workflows on an SDK pull request

| Workflow | What it does | Blocks the merge? |
|---|---|---|
| `rust-test.yml` | `cargo test --workspace --all-features` on `ubuntu-24.04`, `macos-26` and `windows-2022` (on macOS and Windows without the four binding crates). A separate job runs the WASM and IndexedDB tests. Another measures coverage. | Yes |
| `lint.yml` | Formatting, `cargo clippy --all-features --all-targets -- -D warnings`, unused dependencies, Bitwarden's own lints (dylint), docs, Prettier, dependency ownership | Yes. The security advisories job is the exception: the workflow keeps it out of the gate. |
| `build-wasm-internal.yml` | Builds both npm packages in release mode, runs `e2e/wasm`, starts the breaking-change check | Yes, for the build and e2e |
| `detect-breaking-changes.yml` | Type-checks `clients` against this build | **Not on a detected break.** It can fail for other reasons. See chapter 5. |
| `minimum-rust-version.yml` | Checks (`cargo check`) with the oldest Rust the workspace claims to support, `1.94.0` | Yes |
| `direct-minimal-versions.yml`, `direct-maximum-versions.yml` | Checks with the oldest and newest allowed versions of each dependency (maximum: only when a Cargo manifest or the lock file changes) | Yes |
| `memory-testing.yml` | The memory dump test, only when `bitwarden-crypto` or `memory-testing` change | Yes |
| `build-android.yml`, `build-swift.yml` | Build the mobile packages and run their e2e tests | Yes |

"Blocks the merge" is read from whether the job can fail. Which checks the branch protection rule requires is a repository setting and is not visible in the code.

## Lint rules that shape how the code reads

These are the first four Clippy lints set for the whole workspace in the root `Cargo.toml`. Source: [`the lints section`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/Cargo.toml#L184-L187).

| Rule | Level | Effect |
|---|---|---|
| `unwrap_used` | deny | Real code may not call `.unwrap()`. It must handle the error or use `?`. Tests are exempt. |
| `disallowed_macros` | deny | A list of macros nobody may use, set in `clippy.toml`: the `log` crate's macros, because the SDK logs through `tracing`. (The plain `tracing::instrument` is flagged separately, by Bitwarden's own dylint rule; page [3.6](3-6-flight-recorder.md) explains why.) |
| `unused_async` | warn | A function marked `async` that never awaits is flagged. With `-D warnings` in CI, a warning fails the job. |
| `string_slice` | warn | Slicing a string by byte position is flagged, because it panics if the position falls inside a multi-byte character. |

## Which Rust version

- **Developers and the WASM build use Rust `1.99.0`. [FACT]** It is pinned in `rust-toolchain.toml`, which `rustup` reads to pick the toolchain inside the repository.
- **The main test job uses whatever `stable` is that day. [FACT]** `rust-test.yml` asks for `toolchain: stable`, not the pinned version.
- **Formatting uses a pinned nightly, `nightly-2026-11-30`. [FACT]** `rustfmt.toml` sets options such as `group_imports` and `wrap_comments` that need nightly `rustfmt`, so a bare `cargo fmt` on the pinned stable toolchain does not format the same way. The repository's script is `npm run lint:fix`, which runs `cargo +<nightly> fmt`.
- **The oldest supported version is `1.94.0`. [FACT]** `rust-version` in the root `Cargo.toml`.

<!-- chapter: 5. The breaking-change check -->

## What it does

A breaking change here means: a change in the SDK's generated TypeScript types that makes `clients` fail to type-check.

```diagram title="The check, across two repositories"
sequenceDiagram
    participant PR as SDK pull request
    participant B as build-wasm-internal.yml
    participant D as detect-breaking-changes.yml
    participant C as clients: sdk-breaking-change-check.yml
    PR->>B: push
    B->>B: build the npm package
    B->>D: start (same-repository branches; forks go through breaking-change-check-target.yml)
    D->>C: workflow_dispatch on clients main
    C->>C: npm link the built open source package
    C->>C: timeout 10m npm run test:types
    C-->>D: pass or fail (watched for up to 15m)
    D-->>PR: sticky comment, breaking-change label
    Note over D,PR: a detected break does not fail the job
```

## Why a detected break does not fail the job

The step that reads the result turns it into a variable and an output, then moves on.

```code lang=bash file=.github/workflows/detect-breaking-changes.yml
@note line=1: Assume the type check in clients passed.
@note line=3: `gh run watch --exit-status` waits for the clients run and fails if that run failed.
@note line=5: A failure only sets this variable.
@note line=10: Written as a step output. No `exit 1` follows. (The comment step reads `status`.)
          ERROR_CODE=0

          if ! gh run watch $WORKFLOW_RUN_ID --repo $_CLIENT_REPO --compact --exit-status --interval 30; then
            echo "status=breaking-changes-detected" >> $GITHUB_OUTPUT
            ERROR_CODE=1
          else
            echo "status=no-breaking-changes" >> $GITHUB_OUTPUT
          fi

          echo "client_error_code=$ERROR_CODE" >> $GITHUB_OUTPUT
```

Source: [`detect-breaking-changes.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.github/workflows/detect-breaking-changes.yml#L316-L333). The excerpt leaves out the lines that print log messages and measure the wait.

The job can still fail for other reasons: this step has `timeout-minutes: 15`, so a `clients` run that takes longer fails it, and the Azure login, Key Vault and app-token steps have no guard. On a timeout the comment row shows "Workflow execution issues"; if an earlier step fails, no comment ID is recorded and the final step skips the comment update. Whether branch protection requires this job is not visible in the code.

The same comment has a row for an Android check, started by `build-android.yml` through the same workflow. The label is set if either row reports a break.

## Four limits of the check

- **A detected break does not block. [FACT]** The job stays green, and no workflow fails on the `breaking-change` label (`enforce-labels.yml` bans only `hold` and `needs-qa`).
- **It checks `clients` `main`, not a paired branch. [FACT]** No caller sets the `client_branch` input, which defaults to `main`. If the matching `clients` fix sits on a feature branch, the check still reports a break.
- **It only type-checks, and only the open source package. [FACT]** `npm run test:types` runs the TypeScript compiler over the libraries in `libs/` (except `libs/shared`). A change that keeps the types and changes behaviour passes, and so does a break in the commercial package.
- **For forks it waits for a maintainer. [FACT]** The regular job runs only when the pull request's branch is in the same repository. For a fork, `breaking-change-check-target.yml` starts the check once a maintainer approves the latest commit and adds the label `ci:signed-build`, again for each new commit.

## The sequence the README asks for

For a breaking change, the SDK README gives six steps. In short: **[FACT, from the README]**

1. Write the SDK change and the `clients` change together, linked locally (chapter 7).
2. Get the `clients` pull request approved. Do not merge it.
3. Merge the SDK pull request. A new version is published. The bot's pull request now fails to build.
4. Run "SDK Update" by hand with the feature branch as base. It opens a small pull request that moves the pin.
5. Merge that into the feature branch, then get the feature pull request approved again, because the new commit dismissed the approval.
6. Merge it. The bot's pull request builds again.

The time between steps 3 and 6 is what the README calls the breaking-change window: "blocking every other team's SDK-update PR from merging to client `main` until the client-side fix ships".

<!-- chapter: 6. The bot pull request in clients -->

## One pull request, updated in place

| Property | Value |
|---|---|
| Workflow | `sdk-update.yml` in `clients` |
| Started by | An event from the publish (`repository_dispatch`), or a person (`workflow_dispatch`) |
| Branch | `sdlc/sdk-update` |
| Title and commit message | `Update sdk-internal to <version>` |
| Author | `bw-ghapp[bot]` |
| What it changes | `package.json` and `package-lock.json`, through `npm install --save-exact` for both packages |

## Three guards in the workflow

- **It stops if a person has pushed to the branch. [FACT]** If the newest commit on `sdlc/sdk-update` is not the bot's, the run fails with "has a commit not made by the bot". This keeps the bot from overwriting a hand-made fix.
- **It stops if the pull request has the label `stop-updates`. [FACT]** Someone adds the label to freeze the version while they work on a fix.
- **It refuses to go backwards. [FACT]** It compares the source commits the two versions were built from. The error text is "Refusing to move backwards".

## The AI review step

A second workflow, `sdlc-sdk-update-evaluate.yml`, runs on the bot's pull request. **[FACT]**

- **It runs Claude Code with the Opus model and a skill named `evaluating-sdk-internal-updates`.** The skill is a set of instructions checked into `.claude/skills/` in `clients`. The prompt asks for a report on the SDK commits in the version range, with sections for compile-time breaks and runtime considerations.
- **It may commit fixes to call sites.** The prompt tells it to dispatch one sub-agent to fix every finding in one pass. It commits as `claude[bot]`, not as the update bot, so the first guard above stops later SDK versions until a person merges or closes this pull request. A comment in the workflow says this is intended.
- **It may not touch four things.** The workflow refuses to push if the fix changed `.github/`, `.claude/`, the root `package.json` or the root `package-lock.json`.
- **A person still merges.** The workflow comments and commits; it does not approve or merge.

## Release branches

**[FACT for the example. INFERENCE that the bot targets only `main`: `sdk-update.yml` takes the base branch from the dispatch payload, which is set in a private repository.]** The bot moves the pin on `main`. When a release branch needs an SDK fix, a person opens a pull request that moves the pin on that branch by hand. Example: [clients #25424](https://github.com/bitwarden/clients/pull/25424), which moves both packages to `0.2.0-main.1314` on the branch `hotfix-rc-prep`.

<!-- chapter: 7. Working on both repositories locally -->

## The loop

The task: change Rust in `sdk-internal` and see it in an app built from `clients`.

1. **Build the package.** In `sdk-internal`: `cd crates/bitwarden-wasm-internal && ./build.sh`. This writes the package into the `npm/` folder next to the script.
2. **Link it.** In `clients`: `npm link ../sdk-internal/crates/bitwarden-wasm-internal/npm`. The folder in `node_modules` becomes a link to the folder from step 1.
3. **Build or serve the app** as usual.
4. **After each Rust change, run `./build.sh` again.** `build.sh` has no watch mode. The link stays in place, so the rebuilt files are what the app resolves next time it builds.

## The flags of build.sh

| Flag | Effect |
|---|---|
| none | Debug build of the open source package, into `npm/` |
| `-b` | Build the commercial package, into `bitwarden_license/npm/` |
| `-r` | Release build (`cargo build --release`), then `wasm-opt -Os` on the output and the wasm2js fallback for engines without WebAssembly. A debug build writes a stub in place of that fallback. |
| `-d` | Include debug capabilities (`client.debug()`). The script's comment says: "Never enable for production builds." |
| `-p` | Build that fallback in parallel with the main build. Only affects release builds. |
| `-s` | Skip that fallback and write a stub. Used for pull request builds. |

Source: [`the flag parsing in build.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/build.sh#L12-L48). CI builds with `./build.sh -r -p`, plus `-s` on pull requests and `-b` for the commercial package.

## Things that go wrong

- **`npm ci` or `npm install` in clients removes the link. [FACT, from the README]** The pinned version comes back. Link again after installing.
- **Linking the commercial package needs both paths in one command. [FACT]** The README says a second `npm link` replaces the first: "only the paths in the last run" stay linked. Build with `./build.sh && ./build.sh -b`, then pass both `npm/` folders to one `npm link`.
- **A debug build differs from a release build. [FACT]** It is not optimised by `wasm-opt`, and it has no fallback for engines without WebAssembly (a stub that throws is written instead). If something works locally and fails in CI, building with `-r` removes those differences.
- **Use the repository's formatter. [FACT]** `npm run lint:fix` in `sdk-internal`. A bare `cargo fmt` uses the pinned stable toolchain, not the pinned nightly that CI formats with.

## Commands worth knowing

| Goal | Command, run in `sdk-internal` |
|---|---|
| Run one crate's tests | `cargo test -p bitwarden-vault --all-features` |
| Run tests whose name contains a word | `cargo test -p bitwarden-vault --all-features create_folder` |
| Run the TypeScript end-to-end tests | `npm run e2e:wasm` (builds first) |
| Same, commercial package | `npm run e2e:wasm:commercial` |
| Lint and fix | `npm run lint:fix` |

## Trying an SDK branch in CI without publishing

**[FACT]** The `clients` build workflows take an input named `sdk_branch`. Running one by hand with an SDK branch name builds the apps against that branch's package. It uses the package from the last successful SDK build of that branch, so the branch needs a green `build-wasm-internal.yml` run.

<!-- chapter: 8. Mobile, and a proposal to change all this -->

## Mobile, briefly

The same merge to `main` also feeds the mobile apps. **[FACT, from the README and the sdk-internal workflows at this commit; the mobile repositories were not read.]**

| Platform | Package | Then |
|---|---|---|
| Android | A Maven package, `com.bitwarden:sdk-android` | `build-android.yml` starts `sdlc-sdk-update.yml` in `bitwarden/android` |
| iOS | A Swift package in the repository `bitwarden/sdk-swift` | `build-swift.yml` starts `release-swift.yml`, which starts `sdlc-sdk-update.yml` in `bitwarden/ios` |

## An open proposal: move the SDK into the clients repository

**[FACT, read from GitHub on 13 Dec 2026. The record is in an open pull request, so it is not in `contributing-docs` at the pinned commit.]**

- **What it is.** Architecture decision record 0047, "Move the SDK into the clients monorepo", pull request #861 in `contributing-docs`. Status on 13 Dec 2026: open, not merged, with a review requesting changes; the record's front matter says `status: Proposed`.
- **What it argues.** That the two-repository flow on this page forces breaking events downstream. Its own numbers: 68 forced downstream breaks in 12 months across clients (18), Android (28) and iOS (22), and about one SDK merge in five being breaking (149 of 754). It says of the current flow: "Nothing gates the publish".
- **What it proposes.** One repository for the SDK and the TypeScript apps, so that an SDK change and its call-site fix land in one commit. Mobile would stay separate.
- **What exists in code.** At the pinned commits, the code implements the two-repository flow on this page.

If the proposal is accepted, chapters 1, 5 and 6 are the parts that change.

<!-- chapter: 9. Where is what -->

## In sdk-internal

```filetree
. Cargo.toml -- workspace lints (unwrap_used and the others) and the oldest supported Rust version
. rust-toolchain.toml -- the pinned Rust version and the pinned nightly
. .cargo/config.toml -- names the runner used for WASM tests
. crates/
  . bitwarden-test/ -- test helpers: MemoryRepository, start_api_mock, the play framework
  . bitwarden-vault/src/folder/create.rs -- the example test in chapter 2
  . bitwarden-state/tests/indexed_db.rs -- the IndexedDB tests that run in headless Chrome
  . bitwarden-wasm-internal/build.sh -- builds the npm package
  . bitwarden-wasm-internal/npm/ -- where the open source package is written
  . bitwarden-wasm-internal/bitwarden_license/npm/ -- where the commercial package is written
  . memory-testing/ -- the memory dump test
. e2e/
  . wasm/ -- vitest tests against the built package
    . tests/ -- the test files
    . server-emulator/ -- the hand-written model of the server
    . client-emulator/ -- plays the app
  . kotlin/ -- JUnit tests against the Android bindings
  . swift/ -- XCTest tests against the iOS bindings
. test-vectors/ -- fixed cryptographic test data, read by the e2e/wasm tests
. .github/workflows/
  . rust-test.yml -- Rust tests on three operating systems, WASM tests, coverage
  . lint.yml -- formatting, Clippy, unused dependencies, dylint, Prettier
  . build-wasm-internal.yml -- builds both packages, e2e tests, triggers the publish and the check
  . detect-breaking-changes.yml -- starts the type check in clients and writes the comment
  . build-android.yml -- the Android package
  . build-swift.yml -- the iOS package
. README.md -- the shipping flow, the six-step sequence, local linking
```

## In clients

```filetree
. package.json -- the two pinned SDK versions, and the lint:sdk-internal-versions script
. .github/workflows/
  . sdk-breaking-change-check.yml -- type-checks main against an SDK pull request's build
  . sdk-update.yml -- opens and updates the bot pull request
  . sdlc-sdk-update-evaluate.yml -- the AI review of the bot pull request
. .claude/skills/evaluating-sdk-internal-updates/ -- the instructions that review follows
```

```callout tone=decision title="The parts that matter most"
- **P0: the journey in chapter 1.** A merge to SDK `main` triggers a publish at once; `clients` picks it up only when a person merges the bot's pull request.
- **P0: the breaking-change check warns and does not block.** A detected break never fails the job; a timeout or an Azure or token error can. The label on an SDK pull request is a request to coordinate, with the README's six steps.
- **P0: the local loop.** `./build.sh`, `npm link`, and the fact that `npm ci` undoes the link.
- **P1: reading a Rust unit test.** The pattern in chapter 2 (mock API client, memory repository, test key store) repeats across the repository.
- **P1: what the tests do not cover.** No real server, and `clients` Jest tests mostly mock the SDK away.
- **P2: the monorepo proposal.** Worth knowing it exists; nothing to do about it in code.
- **P2: mobile publishing.**
```

<!-- chapter: 10. Docs versus code, and what was not checked -->

## Where the docs and the code disagree

| The docs say | The code says |
|---|---|
| The README gives the version format as `{SemanticVersion}-main.{actionRunNumber}` with the example `0.1.0-main.470`. | The pin today is `0.2.0-main.1332`. The example is old; the format holds. |
| The README lists as a requirement "Rust latest stable version". | `rust-toolchain.toml` pins `1.99.0`, and `rustup` uses that version inside the repository. CI's main test job does use `stable`. |
| The README says the breaking-change check works "by running client builds against the SDK branch". | The `clients` workflow runs a type check (`npm run test:types`), not a build. |
| The README says of test tools "`nexttest`". | The tool is named `nextest`, as the README's own install command (`cargo install cargo-nextest`) shows. |
| The README says that once a breaking change lands, the bot pull request "fails to build". | True as far as it goes. The README does not say that a detected break on the SDK pull request does not fail the check; that is read from the workflow. |
| The pull request template says the TypeScript compatibility check "will run when you open/update this PR". | For a fork it does not run until a maintainer approves the commit and adds `ci:signed-build`. |
| `CODEOWNERS` names `.github/workflows/release-rust-crates.yml`. | That file does not exist. |
| The contributing-docs page on pull requests says reviews are required to merge "to `master`". | The repositories use `main`. |

## Not checked

- **Nothing was run.** No test, no build, no `npm link`. Every command on this page is read from scripts, workflows and the README.
- **The publish step.** It lives in `bitwarden/deploy`, which is not public. That a merge leads to a publish is read from the trigger in `build-wasm-internal.yml` and from the README. How N in `0.2.0-main.N` is chosen is read from the README only.
- **Which checks branch protection requires.** A repository setting, not in the code. This includes whether the breaking-change job is required.
- **The mobile repositories** `bitwarden/android`, `bitwarden/ios` and `bitwarden/sdk-swift` were not read.
- **That a debug and a release build produce the same TypeScript types.** Not checked; nothing was built.
- **That the bot targets only `main`.** The dispatch payload's base branch is set in the private deploy repository, so this stays an inference.
- **The monorepo proposal** was read from GitHub on 13 Dec 2026 and may move.
- **How long the bot pull request usually stays open.** Not measured.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
