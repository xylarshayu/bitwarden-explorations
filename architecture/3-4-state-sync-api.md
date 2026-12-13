---
title: 3.4 State, sync and the server API
objective: Where the SDK keeps data, who runs sync, how an SDK call reaches the server with a token, and where the Rust code for every server endpoint comes from. One save is followed from the form to the screen.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bd
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **The SDK has no persistent database in any shipping TypeScript app. [FACT]** It reads and writes vault data through a `Repository`, a typed key-value store interface with `get`, `list`, `set` and `remove`. The TypeScript app supplies the implementation, and that implementation is the app's existing `StateProvider` (TypeScript's state store).
- **Anything the app did not supply a repository for goes to a `HashMap` in memory. [FACT]** There is no error. The data is gone when the client is dropped.
- **Creating and editing a vault item already runs in Rust. [FACT]** Rust encrypts, calls the server, and writes the result back into TypeScript state. Sync does not: TypeScript still fetches `/sync` and stores the result.
- **In the shipping apps, Rust does not hold the access token. [FACT]** For each request that needs one, Rust calls a TypeScript function. If the server answers 401, the SDK does not retry.
- **The Rust code for the server API is generated, not written. [FACT]** A workflow turns the server's OpenAPI file (its machine-readable API description) into the crate `bitwarden-api-api`: 745 files, 579 endpoints. A bot opens the pull request.
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md).

<!-- chapter: 1. One save, hop by hop -->

## Saving a new vault item

A user fills the "new item" form and presses Save. TypeScript makes one SDK call. Everything between that call and the TypeScript state update happens in Rust.

```stepper figure=figures/3-4-create-path.svg title="Creating one vault item"
code: svc [Clients] libs/common/src/vault/services/cipher-sdk.service.ts | the TypeScript side of the call
code: create crates/bitwarden-vault/src/cipher/cipher_client/create.rs | CiphersClient.create and create_cipher
code: keystore crates/bitwarden-crypto/src/store/mod.rs | the key store
code: api crates/bitwarden-api-api/src/apis/ciphers_api.rs | the generated binding
code: mw crates/bitwarden-core/src/auth/auth_tokens.rs | the middleware that adds the token
code: token [Clients] libs/common/src/platform/services/sdk/default-sdk.service.ts | JsTokenProvider
code: registry crates/bitwarden-state/src/registry.rs | StateRegistry
code: repo [Clients] libs/common/src/platform/services/sdk/client-managed-state.ts | RepositoryRecord
docs: registry crates/bitwarden-state/README.md

# A save is one SDK call
parts: svc create e-call
key: TypeScript hands over the decrypted item and gets a decrypted item back. It does not encrypt, call the API, or store anything itself.

`CipherService.createWithServer` passes the work to `DefaultCipherSdkService`, which takes the user's client and calls `ref.value.vault().ciphers().create(request)`.

No TypeScript feature flag gates this path (inside Rust, the SDK flag `strict_cipher_decryption` only picks how the result is decrypted). Admin Console saves of an organization item go through `ciphers().admin().create` instead.

# Rust encrypts with the key store
parts: create keystore e-enc
key: The item is encrypted inside WASM memory, with a key TypeScript did not pass in.

`create_cipher` calls `key_store.encrypt(...)`. The key store picks the slot (`User`, or `Organization(id)`) the same way decrypt does on [3.3](3-3-crypto-and-keys.md).

The result is a `Cipher`, the encrypted form, which is then converted to `CipherRequestModel`, the shape the server expects.

# The generated binding builds the request
parts: create api e-api
key: Rust code never writes a URL by hand. It calls a generated method named after the endpoint.

`api_client.ciphers_api().post(Some(cipher_request))` is the call. `ciphers_api()` returns the generated client for the server's `CiphersController`. `post` builds `POST {base}/ciphers` with a JSON body.

The generated method also tags the request with `AuthRequired::Bearer`. The tag is a note for the next hop.

# The middleware asks TypeScript for a token
parts: api mw token e-mw e-token
key: The access token lives in TypeScript. Rust asks for it on every request that carries the tag.

The middleware sees the `AuthRequired` tag and calls `get_access_token()`. That is a call out of WASM into `JsTokenProvider`, which returns `apiService.getActiveBearerToken(userId)`. TypeScript refreshes the token first if it has to.

Rust sets the `Authorization: Bearer` header and sends. It does nothing special on a 401.

# The request leaves the process
parts: mw server e-http
key: The SDK makes its own HTTP request. It does not go through the TypeScript `ApiService`.

The HTTP library is `reqwest`. In a WASM build it sends through the browser's or Node's `fetch`. **[INFERENCE from how reqwest works on WASM; not read in this repo]**

So anything TypeScript attaches to its own requests in `ApiService` is not applied to SDK requests unless the SDK sets it too.

# Rust stores the answer through a repository
parts: create registry repo e-store e-set
key: Rust does not know where vault data is kept. It asks the registry for "the repository for Cipher" and calls `set`.

The server's response is converted into a `Cipher` (`merge_with_cipher(None)`: there is no stored copy to merge with). Then `repository.set(id, cipher)` runs. `repository` came from `StateRegistry.get::<Cipher>()`, and for `Cipher` the TypeScript app registered one, so `set` is a call out of WASM into a TypeScript object.

# TypeScript state updates, and screens follow
parts: repo state e-state
key: The repository is a thin wrapper over the app's own state. The SDK write lands in the same place a TypeScript write would.

`RepositoryRecord.set` converts the SDK `Cipher` to the TypeScript `CipherData` and updates the user state `ENCRYPTED_CIPHERS`. Every observable built on that state, such as `cipherService.cipherViews$`, emits again.

# Rust returns the decrypted item
parts: create keystore svc e-enc e-call
key: The same call that saved the item hands back the decrypted view, so the form does not need a second round trip.

`create_cipher` ends with `key_store.decrypt(...)` (wrapping the cipher in `StrictDecrypt` when `strict_cipher_decryption` is on) and returns a `CipherView`. TypeScript converts it with `CipherView.fromSdkCipherView(result)`.
```

The Rust half, in full. Only the branch for an item with no collections is shown:

```code lang=rust file=crates/bitwarden-vault/src/cipher/cipher_client/create.rs
@note line=1: `R` is "any type that implements `Repository<Cipher>`". A test passes an in-memory one.
@note line=16: Encrypt. `?` returns early with the error if it fails.
@note line=19: The generated binding. `.await?` waits for the HTTP response and returns early on an error.
@note line=24: Store what the server sent back.
@note line=26: Decrypt and return.
async fn create_cipher<R: Repository<Cipher> + ?Sized>(
    key_store: &KeyStore<KeySlotIds>,
    api_client: &bitwarden_api_api::apis::ApiClient,
    repository: &R,
    encrypted_for: UserId,
    view: CipherView,
    use_strict_decryption: bool,
    use_blob: bool,
) -> Result<CipherView, CreateCipherError> {
    // ...
    let mode = if use_blob {
        EncryptMode::Blob(view)
    } else {
        EncryptMode::Legacy(view)
    };
    let cipher: Cipher = key_store.encrypt(mode)?;
    let mut cipher_request: CipherRequestModel = cipher.try_into()?;
    // ...
    let mut cipher = api_client
        .ciphers_api()
        .post(Some(cipher_request))
        .await?
        .merge_with_cipher(None)?;
    repository.set(require!(cipher.id), cipher.clone()).await?;

    Ok(key_store.decrypt(&cipher)?)
}
```

Source: [`cipher_client/create.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher_client/create.rs#L114-L164). The excerpt is shortened: `// ...` marks removed lines, the final `if use_strict_decryption` is reduced to its non-strict branch, and the declaration of `cipher` is merged with its assignment.

<!-- chapter: 2. Repositories: who stores what -->

## One interface

A **repository** is a typed key-value store. In Rust it is a trait, which you can read as a TypeScript interface with async methods:

```code lang=rust file=crates/bitwarden-state/src/repository.rs
@note line=2: `V` is the item type, for example `Cipher`. `V::Key` is its id type.
@note line=3: `Result<Option<V>, ...>`: it can fail, and if it does not fail the item may be absent.
@note line=11: A default method. Remove everything, then write everything. Two steps, not one.
#[async_trait::async_trait]
pub trait Repository<V: RepositoryItem>: Send + Sync {
    async fn get(&self, key: V::Key) -> Result<Option<V>, RepositoryError>;
    async fn list(&self) -> Result<Vec<V>, RepositoryError>;
    async fn set(&self, key: V::Key, value: V) -> Result<(), RepositoryError>;
    async fn set_bulk(&self, values: Vec<(V::Key, V)>) -> Result<(), RepositoryError>;
    async fn remove(&self, key: V::Key) -> Result<(), RepositoryError>;
    async fn remove_bulk(&self, keys: Vec<V::Key>) -> Result<(), RepositoryError>;
    async fn remove_all(&self) -> Result<(), RepositoryError>;

    async fn replace_all(&self, values: Vec<(V::Key, V)>) -> Result<(), RepositoryError> {
        self.remove_all().await?;
        self.set_bulk(values).await
    }
}
```

Source: [`src/repository.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-state/src/repository.rs#L42-L67). Doc comments are removed.

## Two kinds, and a silent fallback

The `bitwarden-state` README names two kinds of repository.

| | Client-managed | SDK-managed |
|---|---|---|
| Who stores the data | the app (TypeScript, Swift, Kotlin) | the SDK |
| How | the app passes in an object with `get`, `list`, `set`, `setBulk`, `remove`, `removeBulk`, `removeAll`. Rust calls it. | one of three backends: SQLite, IndexedDB, or a `HashMap` in memory |
| Used by shipping TypeScript apps | yes, for five item types | only the in-memory backend |

`StateRegistry.get` picks between them:

```code lang=rust file=crates/bitwarden-state/src/registry.rs
@note line=5: If the app registered a repository for this type, use it.
@note line=9: Otherwise use the SDK's own. There is no error path for "nothing registered".
    pub fn get<T>(&self) -> Result<Arc<dyn Repository<T>>, StateRegistryError>
    where
        T: RepositoryItem,
    {
        if let Some(repo) = self.get_client_managed::<T>() {
            return Ok(repo);
        }

        self.get_sdk_managed::<T>()
    }
```

Source: [`src/registry.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-state/src/registry.rs#L102-L111).

And the SDK's own storage defaults to memory. The client builder uses the app's registry if it was given one, and otherwise:

```code lang=rust file=crates/bitwarden-core/src/client/builder.rs
        let state_registry = self
            .state_registry
            .unwrap_or_else(StateRegistry::new_with_memory_db);
```

Source: [`client/builder.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/client/builder.rs#L144-L146). The only non-test callers of `with_state` are in the Rust command-line tool `crates/bw`, which opens a SQLite file, and in the rehydration code that `bw` uses. The WASM and UniFFI constructors do not call it.

## What the TypeScript apps register

Seven item types can be client-managed. The TypeScript apps register five:

| Item type | Registered by TypeScript | Where the data lands |
|---|---|---|
| `Cipher` | yes | user state `ENCRYPTED_CIPHERS` |
| `Send` | yes | the TypeScript Send state |
| `Policy` | yes | the TypeScript policy state |
| `ProfileOrganization` | yes | the TypeScript organization state |
| `LocalUserDataKeyState` | yes | a TypeScript user state |
| `Folder` | no, passes `null` | SDK memory |
| `OrganizationSharedKey` | no, passes `null` | SDK memory |

```code lang=ts file=libs/common/src/platform/services/sdk/client-managed-state.ts
@note line=2: The last argument, `true`, means "do not wait for the state to echo the write back". Only cipher and send set it.
@note line=3: Not registered. An SDK folder write would go to memory inside the WASM client.
  stateClient.register_client_managed_repositories({
    cipher: new RepositoryRecord(userId, stateProvider, new CipherRecordMapper(), true),
    folder: null,
    local_user_data_key_state: new RepositoryRecord(
      userId,
      stateProvider,
      new LocalUserDataKeyRecordMapper(),
    ),
    organization: new RepositoryRecord(userId, stateProvider, new OrganizationRecordMapper()),
    organization_shared_key: null,
    policy: new RepositoryRecord(userId, stateProvider, new PolicyRecordMapper()),
    send: new RepositoryRecord(userId, stateProvider, new SendRecordMapper(), true),
  });
```

Source: [`sdk/client-managed-state.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/client-managed-state.ts#L18-L30). The Rust list of the seven types is in [`bitwarden-pm/src/migrations.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-pm/src/migrations.rs#L33-L48).

Things that follow, and that are easy to trip on:

- **A missing registration is silent.** `get::<T>()` always returns something. If the app forgot to register a type, writes go to memory and nothing complains.
- **The SDK's small persisted values are in memory too.** Feature flags and similar single values are stored as `PersistedValue`s in the SDK-managed store. In the TypeScript apps that is the in-memory one, so `DefaultSdkService` loads the flags again into every new client.
- **`replace_all` is two writes.** With TypeScript state behind it, that is two state updates: empty, then full. **[FACT]** The WASM wrapper implements only the seven required methods, so the default above runs ([`platform/repository.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/platform/repository.rs#L69-L114)), and `removeAll` and `setBulk` each call `update` once ([`sdk/client-managed-state.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/services/sdk/client-managed-state.ts#L84-L122)).
- **A TypeScript error inside a repository loses its type.** It reaches Rust as a `RepositoryError::Internal` holding a string. **[FACT]** [`platform/repository.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/platform/repository.rs#L287-L296)
- **Do not confuse this with the "state bridge".** The crate `bitwarden-state-bridge-macro` builds a different thing: the Key Management bridge that carries the user key and other key-management values ([3.3](3-3-crypto-and-keys.md)). It belongs to Key Management.

<!-- chapter: 3. Sync is still TypeScript's job -->

## What exists in Rust, and what the apps use

The SDK has a crate named `bitwarden-sync`. It has a `SyncClient` that fetches `/sync` and passes the response to a list of handlers. It is not exported to TypeScript or to mobile: there is no `wasm_export` or UniFFI attribute anywhere in the crate.

| Step of a sync | Who does it in a TypeScript app |
|---|---|
| Decide whether a sync is needed | TypeScript `DefaultSyncService` |
| `GET /sync` | TypeScript, through `ApiService` |
| Check and update the account's keys | **Rust**: `sdk.crypto_sync_handler().on_sync(...)`, called first |
| Store ciphers, folders, sends, policies, collections | TypeScript: `cipherService.replace(...)` and its siblings |
| Retry Send deletes that failed earlier | **Rust**: `sdk.sends().retry_pending_deletions()`, best effort, errors logged |

Sources: [`default-sync.service.ts`](https://github.com/bitwarden/clients/blob/707d337e0a/libs/common/src/platform/sync/default-sync.service.ts#L471-L497) for the two SDK calls, and [`sync_client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-sync/src/sync_client.rs).

- **The SDK still sees fresh data after a sync.** TypeScript writes the same state keys that back the client-managed repositories. So `repository.list()` for `Cipher` returns what the TypeScript sync just stored, with no SDK sync involved.
- **The Rust sync handlers that exist are for folders, sends, policies and crypto.** There is none for ciphers.
- **The Rust `bw` tool calls `client.sync()` with no handlers registered.** Each call to `sync()` builds a new `SyncClient` with an empty handler list, so handlers registered earlier on another instance are not used. Even `PasswordManagerClient::new_with_sync`, which registers four handlers (three in a WASM build), loses them, because it registers them on a `SyncClient` it then drops. Nothing calls it today. **[FACT from reading the code; not run]** [`src/sync_client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-sync/src/sync_client.rs#L62-L69), [`src/lib.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-pm/src/lib.rs#L149-L166)

<!-- chapter: 4. HTTP, tokens and flags -->

## Two HTTP clients for Bitwarden

Each SDK `Client` builds three HTTP clients: one for the Identity service, one for the API service, and a plain one for external requests. The two that talk to Bitwarden are:

| | Identity client | API client |
|---|---|---|
| Talks to | the Identity service (login, tokens) | the API service (everything else) |
| Base URL from | `ClientSettings.identity_url` | `ClientSettings.api_url` |
| Auth middleware | none | yes |

TypeScript fills both URLs from the user's `Environment` when it builds the client. Building happens in [`builder.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/client/builder.rs#L108-L205).

## Three ways to supply a token

A **token handler** decides how the `Authorization` header gets filled.

| Handler | Who holds the token | On a 401 | Used by |
|---|---|---|---|
| `ClientManagedTokenHandler` | the app. Rust calls `get_access_token()` per request. | nothing. The error goes back to the caller. | every shipping app |
| `PasswordManagerTokenHandler` | the SDK, in a persisted value. Renews 5 minutes before expiry. | renews and retries once | the Rust `bw` tool (it is the default of `PasswordManagerClient::new`) **[FACT]** |
| `NoopTokenHandler` | nobody | nothing | the default when none is set |

A fourth, `SecretsManagerTokenHandler`, serves Secrets Manager and is out of scope here.

This is the whole middleware of the first one:

```code lang=rust file=crates/bitwarden-core/src/auth/auth_tokens.rs
@note line=7: Only requests the generated code tagged get a token.
@note line=8: The call into TypeScript (or Swift, or Kotlin).
@note line=20: Send. Whatever status comes back is returned as it is.
    async fn handle(
        &self,
        mut req: reqwest::Request,
        ext: &mut http::Extensions,
        next: reqwest_middleware::Next<'_>,
    ) -> Result<reqwest::Response, reqwest_middleware::Error> {
        if ext.get::<bitwarden_api_base::AuthRequired>().is_some()
            && let Some(token) = self.tokens.get_access_token().await
        {
            match format!("Bearer {}", token).parse() {
                Ok(header_value) => {
                    req.headers_mut()
                        .insert(http::header::AUTHORIZATION, header_value);
                }
                Err(e) => {
                    tracing::warn!("Failed to parse auth token for header: {e}");
                }
            }
        }

        let resp = next.run(req, ext).await?;

        Ok(resp)
    }
```

Source: [`auth/auth_tokens.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/auth/auth_tokens.rs#L84-L107).

## Feature flags

- **The SDK has five flags of its own.** They are fields of a `Flags` struct: `strict_cipher_decryption`, `fedramp_gov_region`, `invite_link_auto_confirm`, `force_upgrade_v2_encryption`, `p384_passkeys`. [`client/flags.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/client/flags.rs)
- **TypeScript passes in every boolean the server sent.** `DefaultSdkService.loadFeatureFlags` calls `client.platform().load_flags(...)` with the server config's feature states. The SDK keeps the ones it knows and ignores the rest.
- **It happens on every new client.** The flags live in the client's in-memory store (chapter 2).

<!-- chapter: 5. The generated API bindings -->

## What "generated" means here

The server describes its HTTP API in an OpenAPI file (a machine-readable list of every endpoint and every request and response shape). A tool, `openapi-generator`, reads that file and writes Rust. The output is the crate `bitwarden-api-api`. A smaller crate, `bitwarden-api-identity`, is made the same way from the Identity service's file.

| | `bitwarden-api-api` |
|---|---|
| `.rs` files | 745 |
| Lines | 64,793 |
| API groups (one per server controller) | 82 |
| Endpoint methods | 579 |
| Model types | 660 |
| Share of all Rust lines in the repository | about one fifth |
| Owner in CODEOWNERS | none for the generated `src/`, README and `.openapi-generator/`, on purpose (Platform owns the rest) |

Counted at `3bc96009`. About 90 to 110 of the 579 endpoints are called from SDK code, tests included. **[FACT at `3bc96009`, by regular expression; an estimate]** The low number counts direct `xxx_api().method(` calls, the high one adds calls through a variable that holds an API group. The rest are generated because the tool takes the whole file.

## What the code looks like

Each API group is a trait, with one method per endpoint and the HTTP verb and path as its doc comment:

```code lang=rust file=crates/bitwarden-api-api/src/apis/ciphers_api.rs
    /// POST /ciphers
    async fn post<'a>(
        &self,
        cipher_request_model: Option<models::CipherRequestModel>,
    ) -> Result<models::CipherResponseModel, Error>;
```

Source: [`apis/ciphers_api.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-api-api/src/apis/ciphers_api.rs#L124-L128).

And one struct implements it against a real HTTP client:

```code lang=rust file=crates/bitwarden-api-api/src/apis/ciphers_api.rs
@note line=9: The URL is built from the base path. This is the only code that writes the path.
@note line=13: The tag the auth middleware looks for.
@note line=16: Shared code sends the request and parses the JSON response.
    async fn post<'a>(
        &self,
        cipher_request_model: Option<models::CipherRequestModel>,
    ) -> Result<models::CipherResponseModel, Error> {
        let local_var_configuration = &self.configuration;

        let local_var_client = &local_var_configuration.client;

        let local_var_uri_str = format!("{}/ciphers", local_var_configuration.base_path);
        let mut local_var_req_builder =
            local_var_client.request(reqwest::Method::POST, local_var_uri_str.as_str());

        local_var_req_builder = local_var_req_builder.with_extension(AuthRequired::Bearer);
        local_var_req_builder = local_var_req_builder.json(&cipher_request_model);

        bitwarden_api_base::process_with_json_response(local_var_req_builder).await
    }
```

Source: [`apis/ciphers_api.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-api-api/src/apis/ciphers_api.rs#L693-L708).

Three properties of the generated code shape the code around it:

- **The trait is there for tests.** `ApiClient` is an enum with two variants, `Real` and `Mock`. A unit test builds the `Mock` one and says what each endpoint should return. No HTTP server is started. Page [3.7](3-7-tests-and-shipping.md) shows a test.
- **Almost every response field is optional.** The generator makes a field `Option<T>` unless the OpenAPI file marks it required. Feature code is full of `require!(cipher.id)`, a macro that turns "the server did not send it" into an error.
- **Every generated enum has an `__Unknown` variant.** A newer server can send a value this build does not know, and parsing still succeeds.

<!-- chapter: 6. How the bindings get updated -->

## From a C# controller to a Rust method

```diagram title="The path of one endpoint from server to SDK"
flowchart LR
  C["C# controller<br/>in bitwarden/server"] --> S["Swashbuckle<br/>writes api.json"]
  S --> A["build artifact<br/>stamped with the<br/>server commit"]
  A --> W["update-api-bindings.yml<br/>in sdk-internal"]
  W --> G["openapi-generator 7.15.0<br/>with Bitwarden's templates"]
  G --> P["bot pull request<br/>Update API bindings to sha"]
  P --> H["people fix what<br/>no longer compiles,<br/>then merge"]
```

- **The server's CI makes the OpenAPI files on every build. The SDK takes them from a run of the server's `build.yml` on `main`.** A library named Swashbuckle reads the controllers and writes `api.json` and `identity.json`. A filter stamps the server's git commit into each file as `x-git-commit`. **[FACT at `98d3ed2bd`]** [`Swagger/GitCommitDocumentFilter.cs`](https://github.com/bitwarden/server/blob/98d3ed2bd/src/SharedWeb/Swagger/GitCommitDocumentFilter.cs), [`workflows/build.yml`](https://github.com/bitwarden/server/blob/98d3ed2bd/.github/workflows/build.yml#L535-L558)
- **A workflow in `sdk-internal` downloads them and runs the generator.** The script deletes `crates/bitwarden-api-api/src` first, so any hand edit is lost on the next run. [`support/generate-api-bindings-ci.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/support/generate-api-bindings-ci.sh)
- **Bitwarden's own templates replace the generator's built-in ones.** They are in `support/openapi-template/` and are passed with `-t`. The script also sets generator options: `library=reqwest-trait`, `mockall`, `topLevelApiClient` and `supportMiddleware=true`. The templates contain the `ApiClient` enum with its `Real` and `Mock` variants, the `AuthRequired` tag and the `__Unknown` variants.
- **A bot opens the pull request.** The branch is always `api-bindings-update`, and the title is "Update API bindings to" followed by the server commit. The author is `bw-ghapp[bot]`.
- **It is scheduled, and it can also be run by hand at any time (`workflow_dispatch`).** The schedule is `cron: "0 4 * * 1"` (every Monday). A first step named "Early exit for uneven weeks" runs `exit 0` in odd ISO weeks. In GitHub Actions each `run` step is its own shell, so that `exit 0` ends only the step and the later steps still run. **[INFERENCE from GitHub Actions semantics; run history not checked]** The README's "every 2 weeks" matches the step's name. Anyone who needs a new endpoint can start the workflow. [`workflows/update-api-bindings.yml`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/.github/workflows/update-api-bindings.yml)
- **Scheduled runs ask Platform to review new API pull requests.** On scheduled runs that open a new API bindings pull request, the workflow requests `bitwarden/team-platform-dev` as reviewer. The Identity pull request gets no reviewer. The generated files themselves have no owner.

## Which server the bindings match right now

| Bindings | Generated from server commit | Server commit date |
|---|---|---|
| `bitwarden-api-api` | `dd86554ea` | 9 Dec 2026 |
| `bitwarden-api-identity` | `174814f09` | 28 Nov 2026 |

Each generated crate's README records its commit ([`bitwarden-api-api/README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-api-api/README.md)). Within one run the workflow checks that `api.json` and `identity.json` carry the same server commit. The two crates still differ because each is updated by its own pull request.

## What a server change does to the SDK

| The server | What happens in the bindings pull request |
|---|---|
| removes or renames an endpoint the SDK calls | a trait method disappears. The SDK does not compile until the caller is fixed. |
| adds a field to a request model, even an optional one | every place that builds that struct with a struct literal stops compiling, because Rust requires every field to be named. The fix is to add `new_field: None`. |
| stops sending a response field | if the field is `Option<T>` (not marked required): nothing at compile time, and it becomes `None` at run time. |
| changes behaviour and keeps the shape | nothing. No test runs against a real server in CI. The WASM end-to-end suite has `*.live.test.ts` tests for a real server, but its README says they are skipped unless configured and never run in CI. |

```callout tone=decision title="How much of the server is involved in a bindings update?"
- **An OpenAPI change.** A bindings pull request is a large diff of generated Rust. The useful part is which endpoints and models changed and which SDK callers they touch.
- **No C#.** The generator and the templates are in `sdk-internal`. The server side of the pipeline is a build step that already exists. **[INFERENCE]**
- **One fact to keep in mind:** the bindings follow the server's `main`, so they can be ahead of the server a self-hosted customer runs. The contributing docs' version compatibility page covers what that requires.
```

<!-- chapter: 7. Where is what -->

```filetree
. crates/
  . bitwarden-state/ -- Platform. Repositories and the registry.
    . src/repository.rs -- the Repository trait, register_repository_item!
    . src/registry.rs -- StateRegistry: get, the fallback, new_with_memory_db
    . src/sdk_managed/ -- the SQLite, IndexedDB and in-memory backends
    . src/persisted_value/ -- single stored values, such as flags
    . README.md -- the docs for both kinds of repository
  . bitwarden-pm/src/migrations.rs -- Platform. The lists of SDK-managed and client-managed item types.
  . bitwarden-wasm-internal/src/platform/repository.rs -- Platform. Turns a JS object into a Rust Repository.
  . bitwarden-sync/ -- Platform. SyncClient and the SyncHandler trait. Not exported to apps.
  . bitwarden-crypto-sync-handler/ -- Key Management. The crypto step the apps call at the start of every sync.
  . bitwarden-core/src/
    . client/builder.rs -- builds the HTTP clients and the state registry
    . client/flags.rs -- the five SDK flags
    . auth/auth_tokens.rs -- the TokenHandler trait and the client-managed handler
  . bitwarden-auth/src/token_management/ -- Auth. The SDK-managed token handler with renew and retry.
  . bitwarden-api-base/ -- Platform. Hand-written code shared by the generated crates.
  . bitwarden-api-api/ -- no owner for the generated src/, README and .openapi-generator/ (Platform owns the rest). Generated from the server's api.json.
  . bitwarden-api-identity/ -- Generated from identity.json. Auth owns its src/, README and .openapi-generator/.
  . bitwarden-api-key-connector/ -- Key Management owns its src/. Same style, but not produced by the bindings workflow.
  . bitwarden-vault/src/cipher/cipher_client/create.rs -- Vault. The save traced in chapter 1.
. support/
  . openapi-template/ -- Bitwarden's templates for the generator
  . generate-api-bindings-ci.sh -- the generator command
. .github/workflows/update-api-bindings.yml -- Platform. Download, generate, open the bot pull request.
```

In clients:

```filetree
. libs/common/src/
  . platform/services/sdk/client-managed-state.ts -- which repositories are registered; RepositoryRecord
  . platform/services/sdk/default-sdk.service.ts -- JsTokenProvider, loadFeatureFlags
  . platform/sync/default-sync.service.ts -- the TypeScript sync, and its two SDK calls
  . vault/services/cipher-sdk.service.ts -- create and edit through the SDK
  . vault/models/domain/cipher-sdk-mapper.ts -- converts between the SDK Cipher and CipherData
```

<!-- chapter: 8. Docs versus code, and gaps -->

## Where the docs and the code disagree

| The docs say | The code does |
|---|---|
| The SDK owns "State Management" and "API Communication" (SDK architecture index) | The docs say where code belongs. At this commit TypeScript stores every registered type and runs sync. |
| SDK-managed state is "not supported for WASM or UniFFI clients" (`bitwarden-state` README) | Those clients always have an SDK-managed store: the in-memory one. Anything not registered goes there. |
| Add new SDK-managed repositories to a `bitwarden-state-migrations` crate (`bitwarden-state` README) | No such crate. The list is in `bitwarden-pm/src/migrations.rs`, which the same README names four lines later. |
| The README's TypeScript example calls `initializeState` and registers only `cipher` | The function is `initializeClientManagedState` and fills seven slots, two of them with `null`. |
| "List any SDK-managed repositories here" (comment in `migrations.rs`) | The comment sits above the client-managed list. |
| Automatic binding updates are "scheduled every 2 weeks" (generated crate README) | The cron is every Monday. Its odd-week `exit 0` is inside one step, which by GitHub Actions rules ends only that step. **[INFERENCE]** |
| "Manually run the `Update API Bindings` workflow" (same README) | The workflow's name is `Update Bindings`. |

Docs read: [`sdk/index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/index.md), [`sdk/client-patterns.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/client-patterns.md), [`bitwarden-state/README.md`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-state/README.md).

## Not checked

- **No save was run.** Chapter 1 is read from the code on both sides.
- **That `reqwest` uses `fetch` in a WASM build** is general knowledge about the library. It was not read in this repository.
- **Mobile.** Which repositories the iOS and Android apps register, and how they sync, was not checked. Their repositories were not read.
- **The endpoint-use count** (about 90 to 110) is a regular-expression estimate.
- **Whether scheduled runs really fire weekly** rests on how GitHub Actions treats `exit 0` in a step. The workflow's run history was not checked.
- **The bot pull requests were not opened on GitHub.** Who reviewed them is not known here.
- **`bitwarden-server-communication-config`** (cookies for self-hosted servers behind a load balancer that requires single sign-on) is left out of this page.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
| `server` | `98d3ed2bd` | 11 Dec 2026 |
