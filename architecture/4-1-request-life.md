---
title: "The server: the life of one request"
objective: One edit to one vault item, followed from the login token to the database row and back. Along the way, just enough C# to read the code that handles it.
status: read from code, not run
repo: Server https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481
---

<!-- chapter: Start here -->

A client saves an edit to a vault item with `PUT /ciphers/{id}`. ("Cipher" is Bitwarden's name for a vault item.) This page follows that one request through the server.

**The short version:**

- **Login is a different service from the Api (FACT).** A service called **Identity** checks the login and signs an access token. The **Api** service does not check logins. For each request it only checks the signature on that token. (A few Api endpoints, such as changing the password, ask for the master password hash again to confirm it is you.)
- **Inside the Api, a request drops through four layers (FACT).** A fixed list of middleware, then a **controller** action, then a **service**, then a **repository**. Roughly, each has one job: the pipeline decides who is calling, the controller speaks HTTP, the service holds the rules, the repository talks to the database. (The split is not strict. The cipher controller also reads data and checks some rules itself.)
- **On SQL Server the write is a stored procedure (FACT).** The repository method is a few lines that call `CipherDetails_Update`. The SQL is where the write is defined.
- **The server never decrypts (FACT).** It checks that the encrypted fields have the right shape and stores them as they came.
- **Errors are thrown, not returned (FACT).** Code throws `NotFoundException` or `BadRequestException`. One filter turns every exception thrown from a controller action into a JSON error with the right status code.
- **Side effects come last (FACT).** The event log and the push to other devices run after the row is written.
- **Newer code looks different (FACT).** Cipher editing uses one large service class. Newer features use small single-purpose **commands** and **queries** instead. Both styles are covered here.

```callout tone=info title="How to read FACT and INFERENCE"
**FACT** means read in the code or in Bitwarden's contributing docs, at the commits listed in the last chapter.
**INFERENCE** means my reading of those facts, or the documented behaviour of a framework whose code was not read. Treat it as a reasoned guess.
```

```callout tone=decision title="If you only work on the clients"
Read the stepper in the next chapter and the chapter "Errors and response shapes". Those two tell you how to find any endpoint's contract: the route, what it accepts, what it returns and how it fails. The rest is there for the day you need to read further.
```

**The other server pages:** [The server map](4-0-server-map.md) · [Data access and migrations](4-2-data-and-migrations.md) · [Push and live notifications](4-3-push-and-notifications.md) · [Config and feature flags](4-4-config-and-flags.md) · [Mail](4-5-mail.md) · [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md)

<!-- chapter: One edit, step by step -->

The figure is the Api cut into its layers, with the client and Identity beside it. The top layer draws each middleware step as a gate on a lane. Step through one edit. The switch at the top takes the valid token away, so you can see where a bad request stops.

```stepper figure=figures/4-request-stack.svg title="One edit, from token to table"
switch: Valid token
code: identity Server src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs | the login checks, in order
code: e-put SDK crates/bitwarden-vault/src/cipher/cipher_client/edit.rs | the client's PUT
code: pipeline Server src/Api/Startup.cs | Configure, from line 275
code: auth-gates Server src/SharedWeb/Utilities/ServiceCollectionExtensions.cs | AddIdentityAuthenticationServices, line 468
code: context-gates Server src/Core/Context/CurrentContext.cs | who is calling
code: controller Server src/Api/Vault/Controllers/CiphersController.cs | Put, line 412
code: service Server src/Core/Vault/Services/Implementations/CipherService.cs | SaveDetailsAsync, line 148
code: repository Server src/Infrastructure.Dapper/Vault/Repositories/CipherRepository.cs | ReplaceAsync, line 183
code: database Server src/Sql/dbo/Vault/Tables/Cipher.sql | the table; the procedure is in the folder beside it
code: e-push Server src/Core/Vault/Services/Implementations/CipherSyncPushService.cs | builds the push

# A client signs in once and gets a token
parts: client e-login identity e-token
key: Identity is the only service that checks a login. Its answer is a signed access token that is good for one hour.
changed: The client holds an access token and a refresh token.

This happened earlier, at login. The client posted to `/connect/token` on Identity. Identity checked the login and answered with a **JWT**: a small signed JSON document that says who the user is. The chapter "The token" has the details.

# The edit arrives at the Api
parts: client e-put pipeline
key: Every request walks the same eleven middleware steps, in the order one method lists them.
changed: Nothing is known about the caller yet.

The client sends `PUT /ciphers/{id}` with the header `Authorization: Bearer <token>`. The body is JSON, and the sensitive fields in it are already encrypted.

The first seven gates do housekeeping: security headers, log context, rate limiting (cloud) or forwarded headers (self-hosted), localization, static files, routing, and CORS.

# Two gates check the token
needs: switch
parts: auth-gates context-gates
key: The Api checks the token's signature by itself. It does not call Identity and it does not look up a session.
changed: The request has a user id, a device id and a client version attached.

The two tall gates are **authentication** (is the token genuine and unexpired?) and **authorization** (does it carry the claims this endpoint demands?). `CiphersController` demands the policy named `Application`.

The last two gates build `CurrentContext`, an object that holds "who is calling" for the rest of the request, and run the feature-flag checks.

# The controller action loads the item
needs: switch
parts: e-route controller
key: A controller action is the HTTP edge. It turns the request into objects, loads what it needs, and refuses early.
changed: The stored item and the user row have been read from the database.

Routing picked the method `CiphersController.Put`. The framework has already turned the JSON body into a `CipherRequestModel` and checked its validation rules.

The action loads the item **as this user sees it**. If the user cannot see it, the answer is 404, the same as if it did not exist.

# The service applies the rules
needs: switch
parts: e-save service
key: The rules live in the service: may this user edit, and is the client's copy still current?
changed: The item has a new revision date, in memory only.

`CipherService.SaveDetailsAsync` checks edit permission. Then it compares the revision date the client sent with the one in the database. More than one second apart means the client edited an out-of-date copy, and the save is refused.

# The repository runs one stored procedure
needs: switch
parts: e-replace repository e-sql database
key: On SQL Server a repository method is a thin call to one stored procedure. The write itself is written in SQL.
changed: The row in the `Cipher` table is updated.
changed: The user's account revision date is bumped.

`CipherRepository.ReplaceAsync` passes the object to the procedure `CipherDetails_Update`. The faint block on this layer is the second implementation, used on PostgreSQL, MySQL and SQLite, where the same logic is written in C#.

# After the write: event and push
needs: switch
parts: service e-push
key: Side effects come after the database write. By the time another device hears about the edit, it is already saved.
changed: A push is on its way to the other devices that can see the item.

Back in the service, two more calls run: the event log (for organization items only) and the push. A personal item is pushed to the user's own other devices. For an organization item, what happens depends on the feature flag `OrgCipherPushFanout`: with it on, each member who can see the item through a collection gets a push; with it off, one push goes to the whole organization, for non-mobile devices only. [Push and live notifications](4-3-push-and-notifications.md) picks up the story from here.

# The response goes back out
needs: switch
parts: controller pipeline e-resp client
key: The action returns a plain object. The framework writes it as JSON, and any exception on the way would have become a JSON error instead.
changed: The client has the saved item, with its new revision date.

The action returns a `CipherResponseModel`. The client normally gets status 200 and a JSON object with the field `"object": "cipher"`.

One exception (FACT): for an item behind the newer leasing feature, the response can come back in a reduced "partial" shape, or as 404 for a client that cannot show partial items. That happens after the save.

# The gate answers 401
held
parts: auth-gates e-resp client
key: Without a valid token the request is refused inside the pipeline. No controller, service or database code runs for it.
changed: Nothing was read and nothing was written.

A missing, expired or badly signed token gets **401**. A genuine token that lacks a required claim gets **403**. (INFERENCE: this is the standard behaviour of the ASP.NET Core framework. No Bitwarden code for these two answers was found.)
```

**What the figure leaves out:** the controller also reads through the repository in step 4 (the figure draws only the write). The push arrow is drawn once, though an organization item can be pushed to several members. And the Api does need Identity's public signing keys to check signatures. It fetches and caches them, which is framework behaviour that was not read (INFERENCE).

<!-- chapter: The token -->

**The answer first:** Identity is a separate web service built on a library called Duende IdentityServer, which implements OAuth 2. A client logs in by posting to `/connect/token`. The answer is a signed access token (a JWT) that the Api will accept for one hour, plus a refresh token to get the next one.

## What a login checks, in order

Identity runs a list of checks, and stops at the first that fails (FACT):

1. **The login itself.** For a password login, the master password hash the client sent. A failure waits two seconds, then answers "Username or password is incorrect. Try again."
2. **The client version.** A request without the `Bitwarden-Client-Version` header is refused here, and so is a client older than the minimum version for an account that uses the newer (v2) encryption format. This check runs after the password check on purpose, so that it cannot be used to find out whether an account exists.
3. **Single sign-on.** Does an organization require this user to log in through SSO?
4. **Two-factor.** If the user has two-step login, is the second factor present and correct?
5. **New device.** Is this a device the account has not used before, and has it been verified?
6. **Two more checks** for an old account format and for "log in with device" requests.

```code lang=csharp file="src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs  lines 168 to 182 (comment removed)" hl=3,4,5,6
@note line=2: `[ ... ]` is an array literal, as in TypeScript.
@note line=3: `() => ...` is an arrow function. This is an array of functions that each return `Task<bool>`. `Task` is C#'s `Promise`.
            return
            [
                () => ValidateGrantSpecificContext(context, validatorContext),
                () => ValidateClientVersionAsync(context, validatorContext),
                () => ValidateSsoAsync(context, request, validatorContext),
                () => ValidateTwoFactorAsync(context, request, validatorContext),
                () => ValidateNewDeviceAsync(context, request, validatorContext),
                () => ValidateLegacyMigrationAsync(context, request, validatorContext),
                () => ValidateAuthRequestAsync(validatorContext)
            ];
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/RequestValidators/BaseRequestValidator.cs#L168-L182)

There is one other order (FACT, same method): when the login carries a two-factor recovery code, two-factor runs before SSO. The comment in the code says this is so that users who must use SSO can still recover.

## What comes back

Two kinds of thing come back in the same JSON answer.

**The OAuth part** is the access token, the refresh token and the expiry. (INFERENCE: these standard fields are written by the Duende library, whose code was not read.)

**The Bitwarden part** is extra fields that Identity adds, so that the client can unlock the vault without a second request (FACT):

| Field | What it is for |
|---|---|
| `Key`, `PrivateKey`, `AccountKeys` | The user's keys, still encrypted. `Key` is the user key, and it is unlocked with a key derived from the master password. The other keys are unlocked with that user key. The code marks `Key` and `PrivateKey` as deprecated in favour of newer fields. |
| `Kdf`, `KdfIterations`, `KdfMemory`, `KdfParallelism` | The settings of the key derivation function, which turns the master password into a key. |
| `UserDecryptionOptions` | Which ways this user can unlock: master password, trusted device, and so on. |
| `MasterPasswordPolicy`, `ForcePasswordReset` | Organization rules the client must apply right after login. |
| `TwoFactorToken` | Only when the user ticked "remember this device" for two-step login, or when an old-format remember token is being replaced. |

What the client does with these keys is the SDK's business. See [The SDK map](3-0-sdk-map.md).

## What is inside the access token

A JWT carries **claims**: name and value pairs that the signature protects. These are the ones Bitwarden's code relies on (FACT):

| Claim | Meaning |
|---|---|
| `sub` | The user id. |
| `email`, `email_verified`, `name`, `premium` | Facts about the account. |
| `sstamp` | The **security stamp**: a value that changes whenever the user does something that should end other sessions, such as changing the master password. |
| `device`, `devicetype` | Which device logged in. |
| `orgowner`, `orgadmin`, `orguser`, `orgcustom` | One claim per organization the user belongs to, named after the user's role there. |
| `scope` | What the token may be used for. A normal client gets `api`. |
| `amr` | How the user logged in. A normal login sets `Application`. |
| `client_id` | Which kind of client: `web`, `browser`, `desktop`, `mobile`, `cli`. |

**Two things that follow from this (FACT):**

- **Organization roles are copied into the token.** They are rebuilt from the database each time a token is issued, including at refresh (a comment in `Claims.cs` says so). Checks that read the roles from `CurrentContext` see a role change only after the next refresh.
- **Item permissions do not wait for a refresh.** The cipher code asks the database on every request whether this user can see and edit this item. So for the edit on this page, a change in collection access takes effect at once.

## How long tokens last

| Client | Access token | Refresh token (sliding) |
|---|---|---|
| `web` | 1 hour | 7 days |
| `browser`, `desktop`, `cli` | 1 hour | 30 days |
| `mobile` | 1 hour | 60 days |
| `connector` (Directory Connector) | 24 hours | 30 days |

- **Sliding** means each refresh extends the refresh token's life. (INFERENCE: that is Duende's documented behaviour. The code only chooses the mode.) One server setting can change the number of days and another can switch to a fixed end date (FACT).
- **The hour can be overridden by a server setting (FACT).** The code logs a warning if it is set under 600 seconds, and the warning text names a client default refresh threshold of 300 seconds.
- **A changed security stamp kills the refresh token (FACT).** On refresh, Identity compares the `sstamp` stored with the refresh token to the user's current one. If they differ, the refresh is refused and the user must log in again.
- **The Api does not check the stamp (FACT).** Nothing in the Api's token setup compares `sstamp` per request. So an access token issued before a password change would keep working at the Api until it expires, up to an hour (INFERENCE: read from the setup, not tested). This follows from the Api not looking anything up.
- **There is no client secret (FACT).** These are public clients. When they use the redirect login (SSO), they must use PKCE, a standard protection for clients that cannot keep a secret.

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/StaticClientStore.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Identity/IdentityServer/StaticClientStore.cs#L27-L36)

## Other ways to get a token

The password login is one **grant type**. The others (FACT), in one line each:

- **`authorization_code`** is the redirect-based login used for SSO.
- **`webauthn`** is login with a passkey.
- **`client_credentials`** is for machines and API keys: a user's personal API key (`user.{id}`), an organization's (`organization.{id}`), a self-hosted server talking to the cloud (`installation.{id}`), Secrets Manager access tokens, and a few others.
- **`refresh_token`** trades a refresh token for a new access token.
- **A Send access grant** gives a short-lived token for opening a Send. (A Send is a shared, expiring secret.)

<!-- chapter: Through the pipeline -->

**The answer first:** the Api's middleware is one flat list in one method. Order matters: each line wraps everything after it. If you know Express or Koa, it is the same idea as `app.use(...)`.

```code lang=csharp file="src/Api/Startup.cs  lines 282 to 319 (comments and blank lines removed)" hl=16,17,18
@note line=1: `app.UseMiddleware<T>()` adds one step. `<T>` is a generic type argument, as in TypeScript.
@note line=3: `globalSettings.SelfHosted` is the one boolean that separates a self-hosted server from Bitwarden's cloud.
@note line=13: Routing runs early. It only picks the endpoint, so that the steps after it can read what that endpoint demands.
@note line=14: `o => ...` is an arrow function. The method chain after it is ordinary fluent style.
        app.UseMiddleware<SecurityHeadersMiddleware>();
        app.UseDefaultMiddleware(env, globalSettings);
        if (!globalSettings.SelfHosted)
        {
            app.UseMiddleware<CustomIpRateLimitMiddleware>();
        }
        else
        {
            app.UseForwardedHeaders(globalSettings);
        }
        app.UseCoreLocalization();
        app.UseStaticFiles();
        app.UseRouting();
        app.UseCors(policy => policy.SetIsOriginAllowed(o => CoreHelpers.IsCorsOriginAllowed(o, globalSettings))
            .AllowAnyMethod().AllowAnyHeader().AllowCredentials());
        app.UseAuthentication();
        app.UseAuthorization();
        app.UseMiddleware<CurrentContextMiddleware>();
        app.UseFeatureFlagChecks();
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Startup.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Startup.cs#L282-L319)

What each step does (FACT unless marked):

| Step | What it does |
|---|---|
| `SecurityHeadersMiddleware` | Adds three response headers: `x-frame-options`, `x-xss-protection` and `x-content-type-options`. |
| `UseDefaultMiddleware` | Attaches the caller's IP address, user agent, device type and client version to every log line written during the request. |
| `CustomIpRateLimitMiddleware` | Rate limiting per IP address. Cloud only. |
| `UseForwardedHeaders` | Self-hosted only: trust the proxy in front for the caller's real address. |
| `UseCoreLocalization`, `UseStaticFiles` | Sets the request's language (only English is configured), and serves static files. |
| `UseRouting` | Picks the endpoint from the URL. |
| `UseCors` | Allows browser calls from four origins: the web vault's address, `file://` (the Safari extension), `bw-desktop-file://bundle` (the desktop app) and, in the cloud, `https://bitwarden.com`. |
| `UseAuthentication` | Reads and checks the token. |
| `UseAuthorization` | Checks the endpoint's policy against the token's claims. |
| `CurrentContextMiddleware` | Builds `CurrentContext`. |
| `UseFeatureFlagChecks` | Turns away requests to endpoints behind a feature flag that is off. This step comes from the `Bitwarden.Server.Sdk` package, whose code was not read. See [Config and feature flags](4-4-config-and-flags.md). |

After these, `UseEndpoints` runs the chosen controller action.

## How the token is checked

This is all of Bitwarden's configuration for it (FACT):

```code lang=csharp file="src/SharedWeb/Utilities/ServiceCollectionExtensions.cs  lines 472 to 490" hl=5,8,9,15
@note line=2: `options => { ... }` is a callback that fills in a settings object.
@note line=5: The Authority is the address of Identity. The framework fetches Identity's public signing keys from it (INFERENCE: JwtBearer's documented behaviour).
@note line=8: The audience claim is not checked.
@note line=9: `new[] { "at+jwt" }` is an array literal. Only tokens of the type "access token" are accepted.
@note line=15: The token may come from the Authorization header or from the query string.
        services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
            .AddJwtBearer(options =>
            {
                options.MapInboundClaims = false;
                options.Authority = globalSettings.BaseServiceUri.InternalIdentity;
                options.RequireHttpsMetadata = !environment.IsDevelopment() &&
                    globalSettings.BaseServiceUri.InternalIdentity.StartsWith("https");
                options.TokenValidationParameters.ValidateAudience = false;
                options.TokenValidationParameters.ValidTypes = new[] { "at+jwt" };
                options.TokenValidationParameters.NameClaimType = ClaimTypes.Email;
                options.Events = new JwtBearerEvents
                {
                    OnMessageReceived = (context) =>
                    {
                        context.Token = TokenRetrieval.FromAuthorizationHeaderOrQueryString()(context.Request);
                        return Task.CompletedTask;
                    }
                };
            });
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/SharedWeb/Utilities/ServiceCollectionExtensions.cs#L472-L490)

- **Signature, issuer and expiry are checked by the framework's defaults (INFERENCE).** That code is Microsoft's `JwtBearer` package and was not read.
- **`SharedWeb` (FACT)** is a project of startup code that several services share. The Events service calls this same method. The Notifications service has its own, similar setup.

## The policy named Application

`CiphersController` has `[Authorize("Application")]` on the class, so every action in it demands this policy (FACT):

```code lang=csharp file="src/Api/Startup.cs  lines 120 to 125"
@note line=1: `Policies.Application` is a constant holding the string "Application".
@note line=4: "Application" is the claim value for a normal login. "external" is the other accepted value. Which login sets it was not traced.
            config.AddPolicy(Policies.Application, policy =>
            {
                policy.RequireAuthenticatedUser();
                policy.RequireClaim(JwtClaimTypes.AuthenticationMethod, "Application", "external");
                policy.RequireClaim(JwtClaimTypes.Scope, ApiScopes.Api);
            });
```

In words: a logged-in user, whose token says how they logged in (`amr`), with the scope `api`. Other policies exist for other callers, for example `Web` (the same, plus the client must be the web vault), `Push`, `Installation` and `Secrets`.

```callout tone=info title="Reading the C#: attributes"
`[Authorize("Application")]`, `[HttpPut("{id}")]` and `[FromBody]` are **attributes**. They look like TypeScript decorators and do a similar job, with one difference: an attribute runs no code by itself. It is a label, and the framework reads the labels when it sets up routing and validation.
```

## CurrentContext: who is calling

`CurrentContext` is one object per request (FACT). The middleware fills it from the token's claims and from a few request headers:

- **From the token:** the user id, the device id and type, the client id, and one entry per organization with the user's role in it.
- **From headers:** `Device-Type`, `Bitwarden-Client-Version`, `Is-Prerelease`, `country-name`, and `Device-Identifier` when the token has no device claim.

It also has dozens of permission helpers, such as `OrganizationOwner(orgId)`. Most answer from the token's claims. One exception: for a user who belongs to a provider (a company that manages organizations for others), `OrganizationOwner` and the helpers built on it also read the provider's organizations from the database, once per request.

```callout tone=warning title="Two things with close names"
`ICurrentContext` is the large older object described above. Its class, `CurrentContext`, is 551 lines, and 134 `.cs` files in `src` refer to the interface.
`ICurrentUserContext` is a small newer one that exposes only the user id. Four files outside its own library use it so far. (FACT, counted with grep.)
```

<!-- chapter: Controller, service, repository -->

**The answer first:** three classes in three projects handle the edit. `CiphersController` is in the `Api` project. `CipherService` is in `Core`. `CipherRepository` is in `Infrastructure.Dapper`, named after Dapper, the small database library it uses. Each one hands a plain object to the next.

## The controller action

This is the whole method (FACT):

```code lang=csharp file="src/Api/Vault/Controllers/CiphersController.cs  lines 412 to 440" hl=4,5,8,22,26,28
@note line=1: With `[Route("ciphers")]` on the class, this makes the route `PUT ciphers/{id}`.
@note line=2: `async Task<CipherResponseModel>` is `Promise<CipherResponseModel>`. `Guid id` comes from the URL. `[FromBody]` means "parse the JSON body into this class".
@note line=4: `var` is like `let` with an inferred type. `User` (capital U) is the logged-in caller as the framework sees it: the token's claims.
@note line=8: Throwing is how an action fails. A filter turns this into a 404.
@note line=17: `.Select(c => c.CollectionId).ToList()` is `.map(c => c.collectionId)`.
@note line=19: `(Guid?)null` is a cast. `Guid?` means "a Guid or null".
    [HttpPut("{id}")]
    public async Task<CipherResponseModel> Put(Guid id, [FromBody] CipherRequestModel model)
    {
        var user = await _userService.GetUserByPrincipalAsync(User);
        var cipher = await GetByIdAsync(id, user.Id);
        if (cipher == null)
        {
            throw new NotFoundException();
        }

        // Validate the model was encrypted by the posting user, against the cipher we hold rather than
        // the organization the client claims.
        ValidateCipherEncryptedByUser(model, user, cipher.OrganizationId.HasValue, id);

        ValidateClientVersionForFido2CredentialSupport(cipher);

        var collectionIds = (await _collectionCipherRepository.GetManyByUserIdCipherIdAsync(user.Id, id)).Select(c => c.CollectionId).ToList();
        var modelOrgId = string.IsNullOrWhiteSpace(model.OrganizationId) ?
            (Guid?)null : new Guid(model.OrganizationId);
        if (cipher.OrganizationId != modelOrgId)
        {
            throw new BadRequestException("Organization mismatch. Re-sync if you recently moved this item, " +
                "then try again.");
        }

        await _cipherService.SaveDetailsAsync(model.ToCipherDetails(cipher), user.Id, model.LastKnownRevisionDate, collectionIds);

        return await BuildWriteReturnResponseAsync(cipher, user);
    }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Vault/Controllers/CiphersController.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Vault/Controllers/CiphersController.cs#L412-L440)

Line by line (FACT):

1. **Load the user and the item.** `GetByIdAsync(id, user.Id)` reads the item as this user sees it, through a stored procedure named `CipherDetails_ReadByIdUserId`. An item the user cannot see comes back as `null`, and the answer is 404.
2. **Check who encrypted it.** If the client sends the older `EncryptedFor` field, it must name this user. For a personal item, the key id the client sent must also match the user's current key, when both are known.
3. **Check the client is new enough.** If the stored item holds passkeys and the client is too old to handle them, the edit is refused.
4. **Refuse a change of owner.** This endpoint cannot move an item into or out of an organization.
5. **Hand over to the service**, with the request model copied onto the loaded item (`model.ToCipherDetails(cipher)`).
6. **Build the response** from the same object.

```callout tone=info title="Reading the C#: where do _userService and friends come from?"
Names starting with `_` are private fields. The class has a constructor with one parameter per dependency (this one has well over a dozen), and it stores each in a field. Nobody calls that constructor by hand. The framework's **dependency injection** container builds the controller for each request and supplies every argument, matching on the interface type. If you know NestJS or Angular, it is the same idea.
```

## The request model, and what the server can see of it

`CipherRequestModel` is the class the JSON body is parsed into. Its properties carry validation attributes (FACT):

```code lang=csharp file="src/Api/Vault/Models/Request/CipherRequestModel.cs  lines 39 to 44, 76 to 78" hl=1,2
@note line=1: Checks the shape of a Bitwarden encrypted string. It cannot check the content.
@note line=3: `{ get; set; }` makes this a property: a field with a built-in getter and setter.
@note line=9: `DateTime?` is a date or null. `= null` is the default value.
    [EncryptedString]
    [EncryptedStringLength(1000)]
    public string Name { get; set; }
    [EncryptedString]
    [EncryptedStringLength(10000)]
    public string Notes { get; set; }
    [StringLength(500000)]
    public string Data { get; set; }
    public DateTime? LastKnownRevisionDate { get; set; } = null;
```

- **`[EncryptedString]` (FACT)** checks that the value looks like a Bitwarden encrypted string: a type number, a dot, then base64 pieces separated by `|`. A value that fails gets the error "Name is not a valid encrypted string."
- **`Data` (FACT)** is one JSON string of up to 500,000 characters. It holds the item's name, notes, custom fields, password history and the type-specific fields (the login, the card and so on). The JSON keys are plain. The values are encrypted.
- **The server parses `Data` but cannot read the values (FACT).** It checks the shape, and it looks at which fields are present, for example to see whether an item holds passkeys. A newer "blob" format, marked by a top-level `format_version` key, carries all of the item's content inside `Data`, and then `Name` is not used.
- **The server has no key (FACT for this code path).** Nothing here decrypts. Validation is about shape and length only.
- **If validation fails**, a filter answers 400 before the action runs. An empty body gets the message "Body is empty."

## The service

`SaveDetailsAsync` handles both create and update. This is the update half (FACT):

```code lang=csharp file="src/Core/Vault/Services/Implementations/CipherService.cs  lines 202 to 212" hl=3,6,7,10
@note line=4: The new revision date is set here, in memory.
@note line=10: `a ?? b` means "a, or b if a is null", as in TypeScript.
        else
        {
            ValidateCipherLastKnownRevisionDate(cipher, lastKnownRevisionDate);
            cipher.RevisionDate = DateTime.UtcNow;
            await ValidateChangeInCollectionsAsync(cipher, collectionIds, savingUserId);
            await _cipherRepository.ReplaceAsync(cipher);
            await _eventService.LogCipherEventAsync(cipher, Bit.Core.Enums.EventType.Cipher_Updated);

            // push
            await _cipherSyncPushService.PushSyncCipherUpdateAsync(cipher, collectionIds ?? Array.Empty<Guid>());
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherService.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Services/Implementations/CipherService.cs#L202-L212)

Before this block, the method has already checked three things (FACT, lines 151 to 163):

- **Edit permission.** The owner of a personal item may edit it. For an organization item a stored procedure answers. A "no" is thrown as `BadRequestException("You do not have permissions to edit this.")`, so the client sees **400, not 403**.
- **Two newer guards** for features called partial ciphers and leasing. Their insides were not read.

The out-of-date check is short enough to show whole (FACT):

```code lang=csharp file="src/Core/Vault/Services/Implementations/CipherService.cs  lines 1022 to 1035" hl=8
@note line=3: `.HasValue` is the null check on a nullable value. `default` is the all-zero Guid, which means "not saved yet".
@note line=8: `.Value` unwraps the nullable. It throws at run time if the value is null, which is why line 3 checks first.
    private void ValidateCipherLastKnownRevisionDate(Cipher cipher, DateTime? lastKnownRevisionDate)
    {
        if (cipher.Id == default || !lastKnownRevisionDate.HasValue)
        {
            return;
        }

        if ((cipher.RevisionDate - lastKnownRevisionDate.Value).Duration() > TimeSpan.FromSeconds(1))
        {
            throw new BadRequestException(
                "The item cannot be saved because it is out of date. To edit this item, first sync your vault, or log out and back in."
            );
        }
    }
```

**What this means for a client (FACT):** if the client sends `lastKnownRevisionDate`, the server refuses an edit made on a copy that is more than one second older or newer than the stored one. If the client leaves the field out, the check is skipped and the last write wins.

## The repository and the stored procedure

The whole repository method (FACT):

```code lang=csharp file="src/Infrastructure.Dapper/Vault/Repositories/CipherRepository.cs  lines 183 to 192" hl=6,7
@note line=3: `using (...) { }` closes the connection when the block ends, like `try/finally`.
@note line=6: `$"..."` is a template string. `Schema` is "dbo".
@note line=7: The object's properties become the procedure's parameters, matched by name.
    public async Task ReplaceAsync(CipherDetails obj)
    {
        using (var connection = new SqlConnection(ConnectionString))
        {
            var results = await connection.ExecuteAsync(
                $"[{Schema}].[CipherDetails_Update]",
                obj,
                commandType: CommandType.StoredProcedure);
        }
    }
```

**Dapper** is a small library that runs SQL and maps rows to objects. Here it does almost nothing: it calls a procedure and passes `obj.FolderId` as `@FolderId`, `obj.Favorite` as `@Favorite`, and so on.

The procedure does the work. This part shows the one surprising idea in the `Cipher` table (FACT):

```code lang=sql file="src/Sql/dbo/Vault/Stored Procedures/Cipher/CipherDetails_Update.sql  lines 30 to 80, with the marked lines left out" hl=8-16,27,31
    UPDATE
        [dbo].[Cipher]
    SET
        [UserId] = CASE WHEN @OrganizationId IS NULL THEN @UserId ELSE NULL END,
        [OrganizationId] = @OrganizationId,
        [Type] = @Type,
        [Data] = @Data,
        [Folders] =
            CASE
            WHEN @FolderId IS NOT NULL AND [Folders] IS NULL THEN
                CONCAT('{', @UserIdKey, ':"', @FolderId, '"', '}')
            WHEN @FolderId IS NOT NULL THEN
                JSON_MODIFY([Folders], @UserIdPath, CAST(@FolderId AS VARCHAR(50)))
            ELSE
                JSON_MODIFY([Folders], @UserIdPath, NULL)
            END,
        -- left out: [Favorites] and [Archives], set the same way as [Folders]
        -- left out: [Attachments], [Reprompt], [CreationDate]
        [RevisionDate] = @RevisionDate,
        -- left out: [DeletedDate]
        [Key] = @Key
    WHERE
        [Id] = @Id

    IF @OrganizationId IS NOT NULL
    BEGIN
        EXEC [dbo].[User_BumpAccountRevisionDateByCipherId] @Id, @OrganizationId
    END
    ELSE IF @UserId IS NOT NULL
    BEGIN
        EXEC [dbo].[User_BumpAccountRevisionDate] @UserId
    END
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Sql/dbo/Vault/Stored%20Procedures/Cipher/CipherDetails_Update.sql)

- **One row serves everyone who can see the item (FACT).** An organization item has one row, however many members can see it.
- **Folder, favourite and archive state are per user (FACT).** So they cannot be plain columns. Each is a JSON object keyed by user id, stored in a text column and edited with `JSON_MODIFY`. Example: `Folders` might hold `{"<your user id>": "<your folder id>"}`.
- **Every write bumps a date on the user (FACT).** `User_BumpAccountRevisionDate` sets `AccountRevisionDate` to now. For an organization item, the other procedure does it for every confirmed member with access to one of the item's collections.
- **Why that date matters (INFERENCE):** a client can ask for its account revision date and compare it with the date of its last sync, to decide whether a full sync is needed. The client side of this was not read for this page.

## The other database path

On PostgreSQL, MySQL and SQLite there are no stored procedures. A second `CipherRepository`, in the `Infrastructure.EntityFramework` project, does the same job in C# (FACT). One setting picks between them at startup:

```code lang=csharp file="src/SharedWeb/Utilities/ServiceCollectionExtensions.cs  lines 99 to 106" hl=1
        if (provider != SupportedDatabaseProviders.SqlServer)
        {
            services.AddPasswordManagerEFRepositories(globalSettings.SelfHosted);
        }
        else
        {
            services.AddDapperRepositories(globalSettings.SelfHosted);
        }
```

**The cost (FACT):** every repository method exists twice, and a change to stored data touches the procedure, the C# twin and the migrations for each database. [Data access and migrations](4-2-data-and-migrations.md) is about exactly this.

<!-- chapter: Errors and response shapes -->

**The answer first:** an action returns an object and the client gets 200 with JSON. To fail, code anywhere below throws an exception, and one filter maps the exception type to a status code and a JSON error body. Response objects carry a field named `object` that says what they are.

## Where a request can be refused

| Where | What went wrong | Status |
|---|---|---|
| Pipeline | Too many requests from one address (cloud) | 429 (set in `appsettings.json`), with the message "Slow down! Too many requests. Try again in ..." |
| Pipeline | Token missing, expired or badly signed | 401 (INFERENCE: framework default) |
| Pipeline | Token lacks a claim the policy demands | 403 (INFERENCE: framework default) |
| Pipeline | The endpoint is behind a feature flag that is off | 404 (read in a test comment, not in the middleware's own code). `PUT /ciphers/{id}` has no such flag. |
| Before the action | The body fails validation | 400 |
| Controller | The item does not exist, or this user cannot see it | 404 |
| Controller | The organization in the body does not match the stored item | 400 |
| Service | The user may not edit the item | 400 |
| Service | The client's copy is out of date | 400 |
| Controller, after the save | The item is behind the leasing feature and the client cannot show partial items | 404 |
| Anywhere | An exception nobody planned for | 500 |

## The exception filter

Every controller gets the same two filters, added by a convention at startup and not by an attribute on each class (FACT). One checks validation before the action. The other catches exceptions after it:

| Exception thrown | Status |
|---|---|
| `BadRequestException` | 400 |
| `NotFoundException` | 404, with the message "Resource not found." |
| `UnauthorizedAccessException` | 401 |
| `SecurityTokenValidationException` | 403 |
| `ConflictException` | 409 |
| `UnprocessableEntityException` | 422 |
| `ApplicationException` | 402 |
| `NotSupportedException` with a message, `AggregateException` | 400 |
| Payment errors (`GatewayException`, Stripe card errors) | 400 |
| Billing and other Stripe errors | 500 |
| Anything else | 500, with the message "An unhandled server error has occurred." |

```code lang=csharp file="src/Api/Utilities/ExceptionHandlerFilterAttribute.cs  lines 124 to 128"
@note line=1: `exception is NotFoundException` is `exception instanceof NotFoundException`.
        else if (exception is NotFoundException)
        {
            errorMessage = "Resource not found.";
            context.HttpContext.Response.StatusCode = 404;
        }
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Utilities/ExceptionHandlerFilterAttribute.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Api/Utilities/ExceptionHandlerFilterAttribute.cs#L124-L128)

**Two habits worth knowing (FACT):**

- **"You may not" is usually 400 or 404, rarely 403.** The cipher service throws `BadRequestException` for a permission failure. Newer authorization code throws `NotFoundException`, so that a caller cannot tell "forbidden" from "does not exist".
- **In a development build the error body also carries the exception message and stack trace.** In production it does not.

## The error body

A failed validation looks roughly like this. (INFERENCE: the field names come from the C# class and its messages. The exact casing and key format were not observed on a running server.)

```code lang=json file="Example: an error response"
{
  "object": "error",
  "message": "The model state is invalid.",
  "validationErrors": {
    "Name": ["Name is not a valid encrypted string."]
  }
}
```

Identity's errors are different. They follow OAuth, with an `error` field written by the Duende library (INFERENCE), and Bitwarden adds its own `ErrorModel` beside it (FACT).

## Response conventions

```code lang=csharp file="src/HttpExtensions/ResponseModel.cs  lines 8 to 19" hl=10,11
@note line=1: `abstract`: you cannot create one directly, only a subclass.
@note line=11: `{ get; private set; }`: anyone can read it, only this class can set it.
public abstract class ResponseModel
{
    public ResponseModel(string obj)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(obj);

        Object = obj;
    }

    [JsonPropertyOrder(-200)] // Always the first property
    public string Object { get; private set; }
}
```

- **Response classes of the internal Api extend a `ResponseModel` base class (FACT)** and pass their own name: `"cipher"`, `"folder"`, `"error"`. (The public API, the one organizations script against, has its own response classes.)
- **Lists have one shape (FACT):** `{ "object": "list", "data": [...], "continuationToken": null }`.
- **Where `object` sits (INFERENCE).** Classes on the newer base class shown above put it first. The cipher responses still use an older base class, and where `object` lands in their JSON was not observed.
- **C# properties are `PascalCase`, JSON fields are `camelCase` (INFERENCE).** That is the default of the JSON library, and no override was found.
- **There are two copies of these base classes (FACT).** An older one in `src/Core/Models/Api` is marked obsolete, and `CipherResponseModel` still uses it.

## How to find any endpoint's contract

A recipe for a client engineer (INFERENCE, from the conventions above):

1. **Find the controller.** Search `src/Api` for the route text, for example `[Route("ciphers")]`. Most controllers sit in a folder per team: `src/Api/Vault/Controllers`, `src/Api/Auth/Controllers`, and so on. A route can have more than one controller: `ciphers` also matches `ImportCiphersController`.
2. **Find the action** by its verb attribute: `[HttpPut("{id}")]`.
3. **The parameter marked `[FromBody]` is the request.** Open that class, usually under `Models/Request` (some teams name the folder `Models/Requests`). Its properties are the JSON fields, and its attributes are the validation rules.
4. **The return type is the response.** Open that class, usually under `Models/Response`. If it is `abstract`, the JSON comes from one of its subclasses in the same file.
5. **For the failures, read the action and the service method it calls**, and look for `throw new`.

**One newer exception (FACT):** a few endpoints are not controllers at all. They are written as short mapping calls (`MapGet`, `MapPut`), mostly in `src/Libraries` (one set is in `src/Api/Pam`), and wired up in `Startup.Configure`. They have no `[Route]` attribute to search for, so search for the URL text instead.

<!-- chapter: The newer style -->

**The answer first:** `CipherService` is 1,384 lines and does everything about items. Bitwarden decided in 2022 to stop growing classes like it (ADR 0008; an ADR is an architecture decision record in the contributing docs). New work goes into small classes that each do one thing: a **command** changes something, a **query** reads something. The docs call this CQS, command query separation.

**How far it has got (FACT, file counts in `src/Core` by name):**

| Files named | Count |
|---|---|
| `*Command.cs` | 340 |
| `*Query.cs` | 128 |
| `*Service.cs` | 131 |

Interface files are part of each count: 170 of the commands, 64 of the queries and 52 of the services. So both styles are alive, and you will meet both.

## One command, whole

Deleting several folders at once (FACT):

```code lang=csharp file="src/Core/Vault/Commands/DeleteManyFoldersCommand.cs  lines 8 to 35" hl=1-4,26
@note line=1: A **primary constructor**: the parameters after the class name are the dependencies, usable in every method. Like `constructor(private folderRepository: IFolderRepository)` in TypeScript.
@note line=4: `: IDeleteManyFoldersCommand` means "implements this interface".
@note line=8: `folderIds?.ToHashSet()` is optional chaining, as in TypeScript.
@note line=15: `.Where(...)` is `.filter(...)`.
public class DeleteManyFoldersCommand(
    IFolderRepository folderRepository,
    IPushNotificationService pushService)
    : IDeleteManyFoldersCommand
{
    public async Task DeleteManyAsync(IEnumerable<Guid> folderIds, Guid userId)
    {
        var requestedIds = folderIds?.ToHashSet();
        if (requestedIds == null || requestedIds.Count == 0)
        {
            throw new BadRequestException("No folder ids provided.");
        }

        var folders = await folderRepository.GetManyByUserIdAsync(userId);
        var deletingFolders = folders.Where(f => requestedIds.Contains(f.Id)).ToList();

        if (deletingFolders.Count == 0)
        {
            return;
        }

        await folderRepository.DeleteManyAsync(deletingFolders.Select(f => f.Id), userId);

        // Deleting folders also re-assigns the ciphers filed under them, so clients need a full vault sync
        // rather than a per-folder delete notification.
        await pushService.PushSyncVaultAsync(userId);
    }
}
```

Open the file: [whole file](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Commands/DeleteManyFoldersCommand.cs) · [these lines](https://github.com/bitwarden/server/blob/98d3ed2bdcdba92612674ea048b3d8a64c9ca890/src/Core/Vault/Commands/DeleteManyFoldersCommand.cs#L8-L35)

The same four moves as the big service, in 28 lines: check the input, read, write, push. The controller action that calls it only adds a size limit (500 folders per call in the cloud) and passes the user id.

```callout tone=info title="Reading the C#: interfaces everywhere"
Almost every class has a twin interface whose name starts with `I`: `ICipherService` and `CipherService`, `IDeleteManyFoldersCommand` and `DeleteManyFoldersCommand`. Code asks for the interface. A line at startup, such as `services.AddScoped<ICipherService, CipherService>()`, tells the container which class to build for it. `AddScoped` means one instance per request, `AddSingleton` one for the whole process, `AddTransient` a new one every time.

The practical tip: to find the code behind `_cipherService.SaveDetailsAsync(...)`, search for the class name without the `I`.
```

## Authorization the newer way

Older code checks permissions by hand, as `CipherService` does. Newer code uses a framework feature called resource-based authorization (FACT, decided in ADR 0022 in 2024). The shape:

1. **An operation** is a named constant, for example `SecurityTaskOperations.Update`.
2. **A handler** is a class that answers "may this user do this operation on this object?"
3. **The caller** writes one line: `AuthorizeOrThrowAsync(user, resource, operation)`.

When the answer is no, that helper throws `NotFoundException`. The client sees 404, which hides whether the thing exists.

<!-- chapter: C# for a TypeScript reader -->

Every construct used in the excerpts on this page, in one table. The left column is what you will see. The right column is the TypeScript you already know.

| C# | TypeScript equivalent |
|---|---|
| `async Task<Foo> GetAsync()` | `async getAsync(): Promise<Foo>` |
| `async Task SaveAsync()` | `async saveAsync(): Promise<void>` |
| `var x = ...` | `let x = ...` with an inferred type. It can be reassigned, but its type is fixed. |
| `public string Name { get; set; }` | A class field. `{ get; private set; }` makes it read-only from outside. |
| `Guid` | A 128-bit id. A real type here, not a string. |
| `Guid?`, `DateTime?` | `Guid \| null`. Use `.HasValue` to test and `.Value` to unwrap (it throws if null). |
| `a ?? b`, `a?.B` | The same operators. |
| `$"[{Schema}].[Name]"` | A template string. |
| `x => x.Id`, `(a, b) => { ... }` | Arrow functions. |
| `.Select(...)`, `.Where(...)`, `.Any(...)`, `.ToList()` | `.map`, `.filter`, `.some`. `.Select` and `.Where` are lazy: nothing runs until something such as `.ToList()` or `.Any()` asks for the result. |
| `IEnumerable<Guid>` | `Iterable<Guid>` |
| `new[] { "a" }`, `[a, b]` | Array literals. |
| `[HttpPut("{id}")]`, `[FromBody]`, `[Authorize("...")]` | Decorators, but passive: labels that the framework reads. |
| `class Foo(IBar bar) : IFoo` | `class Foo implements IFoo { constructor(private bar: IBar) {} }` |
| `private readonly IBar _bar;` set in a constructor | The same thing, written the long way. Older files use this form. |
| `IFoo` and `Foo` | An interface and its one implementation. The interface is what code asks the container for. |
| `services.AddScoped<IFoo, Foo>()` | A provider registration, as in Angular or NestJS. |
| `static X AddPush(this IServiceCollection services)` | An **extension method**. Callers write `services.AddPush()` as if the method were built in. Every `services.AddX()` and `app.UseX()` is one. |
| `exception is NotFoundException` | `exception instanceof NotFoundException` |
| `x is Foo foo` | `instanceof`, plus a new variable `foo` of the narrowed type. |
| `using (var c = ...) { }` | `try { } finally { c.dispose() }` |
| `throw new BadRequestException("...")` | `throw new Error(...)`. The type decides the HTTP status. |
| `out var value` in a call | A second return value. `TryGetValue("k", out var v)` returns a boolean and fills `v`. |
| `abstract`, `sealed`, `internal` | Cannot be instantiated. Cannot be extended. Visible only inside its own project. |
| `where T : ResponseModel` | `<T extends ResponseModel>` |
| `nameof(Update)` | The string `"Update"`, checked by the compiler. |
| `#nullable disable` at the top of a file | Like a file with `strictNullChecks` off. 607 of the 3,118 `.cs` files under `src` turn it off (FACT). Almost all do so at the top, with a note to fix it. |
| `#if OSS ... #endif` | A build-time switch. See [Cloud, self-hosted and licensed code](4-6-cloud-self-hosted-licensed.md). |
| `[Obsolete("...")]` | `@deprecated` |

**Three naming habits (FACT):**

- **Methods that return a `Task` end in `Async`.**
- **Private fields start with `_`.**
- **A file usually holds one class with the same name.** `CipherService` is in `CipherService.cs`, so searching by file name usually works. Response-model files are the exception: `CipherResponseModel.cs` holds twelve related classes.

**Where things are (FACT):** a `.csproj` file is a project, roughly a `package.json`. The folder it sits in is the project. A project compiles to one assembly, and `internal` means "this assembly only". [The server map](4-0-server-map.md) lists the projects.

<!-- chapter: Docs, gaps and commits -->

## Where Bitwarden's docs and the code differ

- **The docs prefer commands and queries. The code is mixed (FACT).** ADR 0008 (accepted July 2022) and the page "Command Query Separation" in the contributing docs describe the newer style. The edit followed on this page still runs through a 1,384-line service, and `*Service.cs` files are still numerous.
- **The docs describe resource-based authorization as the way to authorize (FACT, ADR 0022).** Cipher editing checks permission inside the service and answers 400.
- **`CurrentContext` (FACT).** The code has started a smaller replacement, `ICurrentUserContext`, in `src/Libraries/CurrentUser`. Most code has not moved to it.

None of this is a mistake in either place. The docs say where the code is going, and the code shows how far it has got.

## Not checked

- **Nothing was run.** No request was sent to a server. The JSON casing, the order of fields and the exact shape of `validationErrors` are read from classes, not observed.
- **Library internals.** Duende IdentityServer and Microsoft's `JwtBearer` were not read. Statements about them are marked INFERENCE.
- **The 401 and 403 answers** are those libraries' defaults, not something read in Bitwarden's code. No override for them was found in the server's `src` folder.
- **The feature-flag middleware** lives in the `Bitwarden.Server.Sdk` package, whose code is not in these repos.
- **Where `object` sits in a cipher response**, as said in "Errors and response shapes".
- **Which login sets `amr` to `external`** was not traced.
- **Inside the service:** the leasing guard, the partial-cipher guard, and the collection checks in `ValidateChangeInCollectionsAsync` were not read.
- **Inside the controller:** the details of how `BuildWriteReturnResponseAsync` decides between a full response, a partial one and a 404.
- **The second database path** was read only far enough to see that it repeats the procedure's logic in C#. Whether the two paths behave the same for every field was not tested.
- **The clients.** That the edit is `PUT /ciphers/{id}` was checked in the SDK (`cipher_client/edit.rs`). How the clients use the account revision date and when they refresh tokens was not read for this page.
- **The cloud's routing.** How `/api` and `/identity` reach the services was read only in the self-hosted nginx template.

## Commits read

| Repo | Commit | Date |
|---|---|---|
| `bitwarden/server` | `98d3ed2bd` | 11 Dec 2026 |
| `bitwarden/clients` | `707d337e0a` | 11 Dec 2026 |
| `bitwarden/sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `bitwarden/contributing-docs` | `07fbe90` | 11 Dec 2026 |
