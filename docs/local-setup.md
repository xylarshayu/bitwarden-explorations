# Running the clients against a local server

**Status: checked against a running build, once.** Everything under "What ran" was run on 13 Dec 2026 on one machine: macOS 26.7.3 on Apple silicon (M5), with `clients` at commit [`707d337e0a`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/) and the published Bitwarden lite image `2026.11.3`. The commands were run by an agent on my own machine, in a scratch folder and a throwaway VM. I have not yet repeated them by hand. The last section lists what is still open.

**First time building the clients?** [local-setup-from-zero.md](local-setup-from-zero.md) is the same route written out step by step, from installing the tools to cleaning up, with the CLI, extension, desktop and SDK builds added.

The paths below are this repository's. The run used the same scripts from a scratch folder. `start.sh` and `stop.sh` were tidied afterwards (they now remember and restore the Docker context, and stop waiting after five minutes) and were run once more on the same machine, server only.

The contributing docs describe the full setup, with the server built from source: [server guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/server/guide.md) and [web vault](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/clients/web-vault/index.mdx). This page covers a narrower case: trying a client-side change against a real server without building the server. It runs the published lite image in a container and points the web vault dev server at it.

## The shape

```text
browser, CLI
   |  https://localhost:8080
   v
webpack dev server            web vault built from the clients checkout
   |  proxies /api /identity /events /notifications /icons
   v
http://localhost:8088         Bitwarden lite container (SQLite)
   |  SMTP
   v
http://localhost:8025         Mailpit, catches every email
```

All three ports are bound to `127.0.0.1` only. The installation id in `settings.env` is a locally generated placeholder, the push relay address is blank, and mail goes to Mailpit, so nothing here talks to Bitwarden's cloud.

## Versions used

| Item | Value |
| --- | --- |
| macOS | 26.7.3, arm64 |
| Node, npm | v24.22.0, 11.19.1 (the repo's `.nvmrc` says `v24`; `engines` says node `>=24.17.0`, npm `~11`) |
| colima, Docker client | 0.10.3, 29.9.1 |
| rustc | 1.99.1 |
| clients | `707d337e0a` (web vault 2026.11.3, CLI 2026.11.2, browser extension 2026.11.1) |
| Server | `ghcr.io/bitwarden/lite:2026.11.3`, the same image as `latest` that day; `/api/config` reported version 2026.11.3 |
| Mail | `axllent/mailpit:v1.27` |
| Headless browser | the Playwright that `clients` installs (`@playwright/test` 1.64.1) |

## Before you start

- **Tools:** colima and the Docker command line, Node 24 and npm 11, and Rust for the desktop build. The versions used are in the table above.
- **A `clients` checkout.** The scripts look for it in `CLIENTS_DIR`, or in a folder called `clients` next to this repository:

  ```bash
  export CLIENTS_DIR=/path/to/clients
  ```

- **Run every command below from the root of this repository.** Where a step works inside the clients checkout, it is wrapped in parentheses so the shell comes back.

## What ran

The scripts are in [`local-setup/`](../local-setup).

### 1. Server

```bash
local-setup/start.sh        # 82 s
```

`start.sh` makes `settings.env` from `settings.env.example` on first use, starts a colima profile called `bwx-check` (4 CPUs, 6 GB of memory, a 20 GB disk) if it is not up, then a Docker network, Mailpit and lite, and waits until `http://127.0.0.1:8088/api/alive` answers. The 82 seconds are from the second run and include starting the profile and pulling the lite image (2.78 GB). On the first run the profile was started by hand (22 s) and the script then took 71 s.

On this run the first signup failed until the lite container had been restarted once. See "Things that needed a second look".

### 2. Web vault from source

```bash
cp local-setup/web-local.json "$CLIENTS_DIR/apps/web/config/local.json"
(cd "$CLIENTS_DIR" && npm ci)
(cd "$CLIENTS_DIR/apps/web" && npm run build:bit:selfhost:watch)
```

The last command keeps running and rebuilds on every change, so the later steps need a second terminal. `https://localhost:8080` then serves the vault. `node local-setup/check-web.cjs` loads the login page headless and confirms `/api/config` comes back through the proxy.

Why `local.json`: the web config is merged in the order base, environment, local ([`config.js`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/config.js#L1-L26)). [`selfhosted.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/config/selfhosted.json#L2-L9) points the proxies at the ports of a server run from source and sets the dev server port to 8081, so `local.json` overrides both. `apps/**/config/local.json` is [gitignored](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.gitignore#L57).

### 3. An account and an item

```bash
SEED_PASSWORD=... node local-setup/seed-accounts.cjs someone@example.test
BW_EMAIL=someone@example.test BW_PASSWORD=... node local-setup/vault-check.cjs add "A test login"
```

Signup went straight to the set-password step with no email verification, and a "Welcome to Bitwarden!" mail arrived in Mailpit. `vault-check.cjs` logs in, adds one login item, reloads and reads the list back. Doing the same by hand in a browser works the same way; the scripts exist so the check can be repeated.

### 4. CLI

```bash
(cd "$CLIENTS_DIR/apps/cli" && npm run build:oss)
BW_PASSWORD=... local-setup/cli-check.sh http://localhost:8088 someone@example.test
```

`cli-check.sh` keeps its data in `local-setup/.cli-data` through [`BITWARDENCLI_APPDATA_DIR`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts#L418-L419), so it does not touch an installed `bw`. Config, login, sync, list and logout all worked against lite directly. For the dev server address, see the certificate note below.

### 5. Browser extension and desktop: build only

```bash
(cd "$CLIENTS_DIR/apps/browser" && npm run build:chrome)
(cd "$CLIENTS_DIR/apps/desktop" && npm run build-native && npm run build:dev)
```

All three finished without errors. Neither app's interface was opened.

### 6. Stop

```bash
local-setup/stop.sh
```

This removes the two containers and deletes the colima profile with everything in it, the test accounts included. `KEEP_VM=1 local-setup/stop.sh` stops the profile and keeps it.

## Measured on that run

Times are wall clock. Peak memory is "maximum resident set size" from macOS `/usr/bin/time -l`, which is the largest single process, not the total.

| Step | Time | Peak memory | Size on disk |
| --- | --- | --- | --- |
| `npm ci` | 86 s | 2.5 GB | `node_modules` 1.6 GB |
| Web vault, first compile | 59 s | 6.6 GB | |
| Web vault, restart with a warm cache | 32 s | 6.1 GB | `node_modules/.cache` 2.9 GB by the end |
| CLI `build:oss` | 20 s | 1.9 GB | 32 MB |
| Extension `build:chrome` | 81 s | 6.7 GB | 152 MB |
| Desktop `build-native` | 56 s | 0.8 GB | Rust `target` 1.8 GB |
| Desktop `build:dev` | 41 s | 3.4 GB | 105 MB |

The Rust build had a warm cargo registry and the lite image was not cached. After every step the clients checkout had grown from 0.9 GB to 7.7 GB.

## Things that needed a second look

Each of these happened on the run above. None is a claim about how things always behave.

**colima switches the Docker context.** `docker context show` printed `default` before `colima start bwx-check` and `colima-bwx-check` after. The scripts set `DOCKER_CONTEXT` for their own commands. `start.sh` writes the context it found to `local-setup/.docker-context`, and `stop.sh` switches back to it.

**The first signup after the very first boot got HTTP 500s.** `register/finish` returned 200 and the account existed, but `GET /api/sync` and `POST /api/accounts/key-management/user-key-id` returned 500. The API log had twelve of these:

```text
System.InvalidOperationException: Value could not be unprotected.
 ---> System.Security.Cryptography.CryptographicException: The key {...} was not found in the key ring.
```

`/etc/bitwarden/data-protection` held two keys at that point. The API's start-up log shows it creating one of them, and the errors name the other. My reading is that more than one service made a data-protection key on first boot, and the API did not know about a key that another service wrote after it had started. One `docker restart bwx-lite` fixed it: no further errors, and a second account made afterwards saw no failed request at all. The errors were seen once and not investigated further. On the second run, a clean first boot again left two keys in that folder; no account was made on that run, so whether the errors come back is not known.

**The dev server's certificate is self-signed, and three things reject it.**

- The CLI: `bw config server https://localhost:8080` then any request fails with `self-signed certificate` (`DEPTH_ZERO_SELF_SIGNED_CERT`). Either talk to lite directly at `http://localhost:8088`, or trust the shared dev certificate for that one process: `NODE_EXTRA_CA_CERTS="$CLIENTS_DIR/apps/web/dev-server.shared.pem"`. Both worked.
- The extension's service worker: a `fetch` from the built extension's worker to `https://localhost:8080/api/alive` failed with `net::ERR_CERT_AUTHORITY_INVALID`, while `http://localhost:8088/api/alive` returned 200 (`check-extension-sw.cjs`, headless Chromium).
- A browser, until the warning is accepted. The contributing docs suggest [making a locally trusted certificate with mkcert](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/clients/web-vault/index.mdx#L16-L27); the dev server picks up `dev-server.local.pem` [when it exists](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/webpack.base.js#L233-L246). Not tried here.

**A new account passes two screens before the vault.** After the first login the vault redirects to `#/setup-extension` ("Add it later", then "Skip to web app"), and then shows a welcome tour dialog with a "Skip" button. Only worth knowing when writing a script against the interface.

**npm prints a warning about install scripts.** `npm ci` ended with `15 packages have install scripts not yet covered by allowScripts` (among them `esbuild`, `@swc/core`, `nx`, `lmdb` and `fsevents`). Every build above passed anyway.

**Desktop `npm start` is not the watch mode.** Read from [`package.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/package.json#L23), not run: `start` launches whatever is already in `./build`, and [`electron`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/package.json#L66) is the script that runs `scripts/start.js`.

**`colima delete --force` left the VM's data disk.** On both runs, with colima 0.10.3, the profile was gone but `~/.colima/_lima/_disks/colima-bwx-check` (20 GiB sparse, 2.7 GB used on the first run) stayed. This removed it. The second time the disk was already unlocked and the first command only printed a warning:

```bash
LIMA_HOME="$HOME/.colima/_lima" limactl disk unlock colima-bwx-check
LIMA_HOME="$HOME/.colima/_lima" limactl disk delete colima-bwx-check
```

## Not run yet

To be filled in as I do each of these by hand. Until then, nothing on this page says they work.

- [ ] The whole sequence above, repeated by hand on my own machine.
- [ ] The extension loaded in a real browser and logged in to the local server.
- [ ] The desktop app launched and logged in.
- [ ] The "Send email" button on the verify-email banner. One scripted attempt timed out without a request reaching the server; cause not looked into.
- [ ] Whether `POST /api/accounts/key-management/user-key-id` succeeds on a clean lite `2026.11.3`. Its only call on this run was one of the 500s above.
- [ ] Sync pushed between two clients over the notifications hub.
- [ ] The Playwright suites under `e2e/`, and Storybook.
- [ ] Linux and Windows. Docker Desktop in place of colima.
- [ ] The server built from source, as the contributing docs describe.
