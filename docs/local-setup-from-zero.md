# Local setup from zero

**Status: checked against a running build.** Every step below that has a time next to it was run on 13 to 14 Dec 2026 on one machine: macOS 26.7.3 on Apple silicon (M5, 24 GB), with `clients` at commit [`707d337e0a`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/) and the published Bitwarden lite image `2026.11.3`. The commands were run by an agent on my own machine, in a scratch folder with throwaway accounts, using a copy of the scripts in [`local-setup/`](../local-setup). I have not yet repeated them by hand. Anything that was read and not run says **not run**.

This is the long version of [local-setup.md](local-setup.md), written for someone who has never built the clients. It goes in order: tools, clone, install, server, web vault, an account, the other clients, clean-up. Each step has the command, what I saw, how long it took, and the failure I think is most likely with its fix.

The official instructions are the [contributing docs](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/clients/index.md). They build the server from source. This page uses a ready-made server image instead, which is quicker and enough for work on the clients alone.

## What you end up with

- **A server in a container** on `http://localhost:8088`, with a mail inbox on `http://localhost:8025`.
- **The web vault built from source**, served on `https://localhost:8080` by a dev server that rebuilds when a file changes.
- **The command-line client** built from source and logged in to the same server.
- **The browser extension and the desktop app** built from source. On this run neither was logged in. Step 8 and step 9 say how far each got.

Nothing here talks to Bitwarden's cloud. All ports listen on this machine only.

## What it costs

| | Measured on this run |
| --- | --- |
| Time, first time through steps 2 to 7 | About 10 minutes of waiting, most of it the clone and the server images |
| Disk | The clone is 1.7 GB, `node_modules` adds 1.6 GB, the server image is 2.8 GB, and build caches add several GB more |
| Memory | The web vault build peaked at 8.8 GB. The server's virtual machine takes 6 GB. The extension build peaked at 7.2 GB |

On a 16 GB machine I would not run the web vault build and the extension build at the same time.

## 1. Tools

These were already on the machine, so the install commands are **not run**. The check commands were run.

| Tool | What it is for | Check | What I saw |
| --- | --- | --- | --- |
| Xcode Command Line Tools | git and a C compiler | `xcode-select -p` | a path |
| git | cloning | `git --version` | 2.56.0 |
| Node 24 with npm 11 | every build | `node -v` and `npm -v` | v24.22.0 and 11.19.1 |
| colima and the Docker command line | running the server container | `colima version` and `docker --version` | 0.10.3 and 29.9.1 |
| Rust through rustup | only the desktop app and the SDK | `rustup toolchain list` | stable, 1.97.1 and 1.99.0 |

- **Which Node.** The repository asks for node `>=24.17.0` and npm `~11` in [`package.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/package.json#L257-L259), and its `.nvmrc` says `v24`.
- **Installing them (not run).** On a Mac the usual route is `xcode-select --install` for the command line tools, then [Homebrew](https://brew.sh) for the rest: `brew install node@24 colima docker`. Rust comes from [rustup.rs](https://rustup.rs). Docker Desktop also works in place of colima, but then `local-setup/start.sh` needs changing, because it starts colima.
- **Most likely failure.** An older Node. The check is `node -v`. With a version manager, `nvm install` inside the clients checkout reads `.nvmrc` (not run).

## 2. Clone

```bash
git clone https://github.com/bitwarden/clients.git          # 212 s
git clone <the address of this repository>
cd bitwarden-explorations
export CLIENTS_DIR="$PWD/../clients"
```

- **What I saw.** The `clients` clone took 212 seconds on a home connection and is 1.7 GB on disk.
- **From here on, every command runs from the root of this repository.** A step that works inside the clients checkout is wrapped in parentheses, so the shell comes back afterwards. `CLIENTS_DIR` has to be set in every new terminal.
- **The commit.** My run was at `707d337e0a`. `main` moves many times a day, so numbers and line links on this page are for that commit. `git -C "$CLIENTS_DIR" checkout 707d337e0a` gets the same code.
- **Most likely failure.** The clone stalls on a slow connection. `git clone --filter=blob:none` downloads less up front (not run).

## 3. Install

```bash
(cd "$CLIENTS_DIR" && npm ci)                                # 31 s
```

- **What I saw.** It finished in 31 seconds with a warm npm cache. An earlier run on the same machine, with a colder cache, took 86 seconds. `node_modules` is 1.6 GB. The last lines include a warning that 15 packages have install scripts not covered by `allowScripts`. Every build below passed anyway.
- **One install for everything.** The repository is one npm workspace. There is one `node_modules`, at the root.
- **Most likely failure.** Running `npm ci` inside an app folder such as `apps/web`. That makes a second `node_modules` and the builds break in confusing ways. The [troubleshooting page](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/clients/troubleshooting.md#L9-L23) describes it. The fix is to delete the stray folder and run `npm ci` at the root again (not run, I did not make this mistake on this run).

## 4. Start the server

```bash
local-setup/start.sh                                         # 122 s the first time
```

- **What it does.** [`start.sh`](../local-setup/start.sh) writes a `settings.env` on first use, starts a small Linux virtual machine with colima (4 CPUs, 6 GB of memory, a 20 GB disk), and runs two containers in it: [Mailpit](https://github.com/axllent/mailpit), which catches every email, and `ghcr.io/bitwarden/lite:2026.11.3`, which is the whole Bitwarden server in one image. Then it waits until the server answers.
- **What I saw.** It printed `Lite: http://localhost:8088   Mail: http://localhost:8025` after 122 seconds. That includes creating the virtual machine and downloading both images. `curl http://localhost:8088/api/config` returned JSON with `"version":"2026.11.3"`.
- **Most likely failure, seen on an earlier run and not on this one.** The first signup after the server's very first boot got HTTP 500 errors. `docker restart bwx-lite` fixed it. [local-setup.md](local-setup.md) has the detail under "Things that needed a second look".
- **A side effect to know about.** Starting colima switches the Docker context for every terminal. `start.sh` writes down the context it found and `stop.sh` switches back.

**The official route, and when you need it (not run).** The contributing docs build the server from source: the [server guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/server/guide.md) needs the .NET SDK, Docker, PowerShell and a SQL Server container, and ends with the services running on their own ports (Api on 4000, Identity on 33656). You need that route when your change touches the server as well, or when the clients on `main` use an endpoint that the last server release does not have yet. On 11 Dec 2026 the server's `main` branch was 113 commits ahead of the point where release `2026.11.3` branched off. With a from-source server, the web vault's default development config already points at those ports, so step 5 needs no `local.json` and the command is `npm run build:bit:watch`. I have not run any of this.

## 5. Run the web vault

```bash
cp local-setup/web-local.json "$CLIENTS_DIR/apps/web/config/local.json"
(cd "$CLIENTS_DIR/apps/web" && npm run build:bit:selfhost:watch)     # 36 s to the first "compiled"
```

- **What I saw.** After 36 seconds the terminal printed `compiled with 6 warnings in 35919 ms`. The build process peaked at 8.8 GB of memory. `https://localhost:8080` then served the vault's login page.
- **It keeps running.** This command does not return. It watches the source and rebuilds on every save. Leave it in its own terminal and open a second one for the next steps (and set `CLIENTS_DIR` there again).
- **Why the copy.** The web build merges its config in the order base, environment, local ([`config.js`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/config.js#L1-L26)). The `selfhost` script picks [`selfhosted.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/config/selfhosted.json#L2-L9), which expects a from-source server and moves the dev server to port 8081. [`web-local.json`](../local-setup/web-local.json) overrides both: it points the proxies at `http://localhost:8088` and keeps port 8080.
- **A quick check without a browser.** `node local-setup/check-web.cjs` loads the login page in a headless browser and confirms that `/api/config` comes back through the dev server. It took 1.5 seconds and passed.
- **Most likely failure.** Forgetting the copy. Then the vault is on port 8081 and every request to the server fails, because nothing listens on the ports it proxies to. Stop the command with Ctrl-C, copy the file, start again.
- **The browser warning.** The dev server uses a self-signed certificate that is [in the repository](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/webpack.base.js#L233-L246), so the browser shows a warning page the first time. Accepting it is fine for `localhost`.

## 6. Make an account

By hand: open `https://localhost:8080`, choose **Create account**, type any address such as `someone@example.test`, and set a master password. The address does not have to exist, because all mail goes to Mailpit.

I ran this step through the script, which drives the same pages in a headless browser:

```bash
SEED_PASSWORD=... node local-setup/seed-accounts.cjs someone@example.test    # 6 s
```

- **What I saw.** Signup went straight to the set-password step with no email check, and the script finished in 6 seconds. A "Welcome to Bitwarden!" mail appeared in the inbox at `http://localhost:8025`.
- **Most likely failure.** The HTTP 500 errors from step 4, on a server that has just booted for the first time.

## 7. See it in the browser

By hand: log in at `https://localhost:8080`. A new account passes two screens before the vault: "add the extension" (choose **Add it later**, then **Skip to web app**) and a welcome tour with a **Skip** button. Then **New**, **Login**, fill in a name, **Save**.

The scripted version of the same thing:

```bash
BW_EMAIL=someone@example.test BW_PASSWORD=... node local-setup/vault-check.cjs add "My first login"    # 10 s
```

- **What I saw.** The script logged in, passed both screens, added one login item, and read it back from the vault list. `POST /api/ciphers` returned 200.
- **Try a change.** With the dev server still running, editing a file under `apps/web/src` triggers a rebuild and the page reloads. A one-line change took 12 seconds to rebuild on an earlier build of the same checkout that night.

## 8. The command-line client

```bash
(cd "$CLIENTS_DIR/apps/cli" && npm run build:oss)                                # 30 s
BW_PASSWORD=... local-setup/cli-check.sh http://localhost:8088 someone@example.test   # 9 s
```

- **What I saw.** The build wrote `apps/cli/build/bw.js` (16 MB) in 30 seconds. `cli-check.sh` then ran `bw --version` (2026.11.2), `config server`, `login`, `sync`, `list items`, `status` and `logout`. All exited 0, and the list showed the one item made in step 7.
- **By hand** it is `node "$CLIENTS_DIR/apps/cli/build/bw.js" <command>`. The script sets [`BITWARDENCLI_APPDATA_DIR`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/cli/src/service-container/service-container.ts#L418-L419) so the test login does not touch an installed `bw`. Do the same when trying it by hand.
- **Most likely failure.** Pointing the CLI at the dev server, `https://localhost:8080`. Node refuses the self-signed certificate. Point it at the server itself, `http://localhost:8088`, as above.

## 9. The browser extension

```bash
(cd "$CLIENTS_DIR/apps/browser" && npm run build:chrome)                  # 116 s
node local-setup/check-extension-sw.cjs "$(mktemp -d)"                    # 2 s
```

- **What I saw.** The build took 116 seconds and peaked at 7.2 GB of memory. It wrote a Manifest V3 extension, 152 MB, to `apps/browser/build`. The check loaded that folder into a headless Chromium: the extension's service worker started. From inside the worker, a request to `http://localhost:8088/api/alive` returned 200, and a request to `https://localhost:8080/api/alive` failed with `net::ERR_CERT_AUTHORITY_INVALID`.
- **What that means.** A development build of the extension is set up to talk to the web dev server ([`development.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/config/development.json)), and its service worker will not accept that server's self-signed certificate.
- **Not run: loading it in a real browser and logging in.** The steps would be `chrome://extensions`, turn on Developer mode, **Load unpacked**, pick `apps/browser/build`. To log in to the local server I expect to need one of two things first: an `apps/browser/config/local.json` that points `devFlags.managedEnvironment.base` at `http://localhost:8088` before building, or a locally trusted certificate made with mkcert as the [web vault guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/getting-started/clients/web-vault/index.mdx#L13-L27) describes. INFERENCE from the config and the failed request. Neither was tried.

## 10. The desktop app

```bash
(cd "$CLIENTS_DIR/apps/desktop" && npm run build-native)                  # 60 s
(cd "$CLIENTS_DIR/apps/desktop" && npm run build:dev)                     # 37 s
```

- **What I saw.** `build-native` compiled the Rust part with a warm cargo cache and produced a 43 MB native module. `build:dev` ran three webpack builds side by side and peaked at 3.9 GB. A test driver then started Electron on the `build` folder: the window and the login form appeared within 5 seconds, and the self-hosted server address `http://localhost:8088` was accepted and saved.
- **Not completed: logging in.** Login stopped at a macOS keychain prompt, and I denied it. The app keeps its keys in the system keychain under the app's name ([`main.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/src/main.ts#L364-L367)).
- **Two things that are easy to miss.** `npm ci` does not build the native module, so `build-native` has to run once before anything else, and again after Rust code changes. And [`npm start`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/package.json#L23) only opens what is already in `build`. It does not build.
- **Not run: the script that looks made for this.** From the repository root, `npm run debug:desktop` runs [`debug-start.js`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/desktop/scripts/debug-start.js#L26-L34), which keeps all of the app's data in a `.debug` folder and builds the native module so that secrets go to a file instead of the keychain. I would try that first next time.

## 11. Stop and clean up

```bash
# Ctrl-C in the terminal that runs the web vault, then:
local-setup/stop.sh                                          # 3 s
rm "$CLIENTS_DIR/apps/web/config/local.json"
docker context show
```

- **What I saw.** `stop.sh` removed both containers, deleted the virtual machine with the test accounts in it, and put the Docker context back. `docker context show` printed the context from before step 4.
- **To keep the server for next time,** run `KEEP_VM=1 local-setup/stop.sh`. It stops the virtual machine and keeps it. The next `start.sh` is then much quicker.
- **Why remove `local.json`.** It is ignored by git and it wins over every other setting. Left in place, it decides where the next web build points, whatever script you run.
- **One thing was left behind.** With colima 0.10.3, deleting the profile left its 20 GB data disk in `~/.colima/_lima/_disks/colima-bwx-check`. These two commands removed it:

```bash
LIMA_HOME="$HOME/.colima/_lima" limactl disk unlock colima-bwx-check
LIMA_HOME="$HOME/.colima/_lima" limactl disk delete colima-bwx-check
```

- **If the dev server's terminal is gone,** find the process by its port: `lsof -nP -t -iTCP:8080 -sTCP:LISTEN` prints the process id, and `kill -INT <id>` stops it. Searching for it by the name "webpack serve" found nothing on this run.

## When the SDK changes too

The Rust SDK reaches the clients as an npm package, `@bitwarden/sdk-internal`, with a WebAssembly file inside. To try an SDK change you build that package locally and link it over the installed one. I ran this with [`sdk-internal`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/README.md#L137-L149) at commit `3bc960095e`, cloned next to `clients`, and the CLI as the client.

```bash
# in the sdk-internal checkout
./crates/bitwarden-wasm-internal/build.sh                                 # 285 s

# back at the root of the clients checkout
npm link ../sdk-internal/crates/bitwarden-wasm-internal/npm               # 29 s
(cd apps/cli && npm run build:oss)                                        # 23 s
```

- **What I saw.** The SDK build exited 0 after 285 seconds and its `target` folder grew to 6.7 GB. After the link, `node_modules/@bitwarden/sdk-internal` was a symlink into the SDK checkout. The rebuilt CLI contained the 32 MB debug WebAssembly file from the local build, and login and status still worked.
- **What it needs.** The Rust version the SDK pins (1.99.0 here), the `wasm32-unknown-unknown` target and the `rust-src` component. All three were already installed on this machine, so `rustup target add wasm32-unknown-unknown` and `rustup component add rust-src` are **not run**. The build script uses [`-Zbuild-std`](https://github.com/bitwarden/sdk-internal/blob/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-wasm-internal/build.sh), which is what needs `rust-src`.
- **A message that looks like an error and is not.** After the link, `npm ls @bitwarden/sdk-internal` reports the package as invalid, because the local build calls itself version `0.1.0` and `clients` asks for an exact published version. `git status` in `clients` stays clean.
- **Most likely failure.** Running `npm ci` afterwards. It puts the published package back and the link is gone. I saw exactly that. The SDK's README says the same. Link again after every install.
- **Not run:** the licensed build, which needs both SDK packages built and linked in one `npm link` command, and any client other than the CLI on a linked SDK.

## Every number in one place

Times are wall clock on a machine that was busy with other work, so read them as rough. Peak memory is the largest single process.

| Step | Time | Peak memory | On disk |
| --- | --- | --- | --- |
| Clone `clients` | 212 s | | 1.7 GB |
| `npm ci`, warm cache | 31 s | | 1.6 GB |
| `start.sh`, first time | 122 s | | lite image 2.8 GB |
| Web vault, first compile | 36 s | 8.8 GB | |
| Web vault, rebuild after a one-line change | 12 s | | |
| Account by script | 6 s | | |
| Add an item by script | 10 s | | |
| CLI build | 30 s | 2.0 GB | 16 MB |
| CLI check | 9 s | | |
| Extension build | 116 s | 7.2 GB | 152 MB |
| Desktop native module | 60 s | | 43 MB |
| Desktop webpack builds | 37 s | 3.9 GB | |
| `stop.sh` | 3 s | | |
| SDK debug build | 285 s | 2.3 GB | 6.7 GB |
| `npm link` of the SDK | 29 s | | |

## Not run

Nothing on this page says these work.

- The whole sequence done by hand, with the clicks in steps 6 and 7 made in a real browser window.
- Installing the tools on a machine that has none of them.
- The extension loaded in a real browser and logged in.
- The desktop app logged in.
- The server built from source.
- Firefox and Safari builds of the extension, and production builds of anything.
- Linux and Windows, and Docker Desktop in place of colima.
