# What has been checked, and by whom

The pages were drafted by AI agents. This file records what has been done since to check them. It is here so that a reader can see which pages have had the most scrutiny, and so that I can keep track of which ones I have read closely myself.

## Passes so far

- **13 December 2026, every page.** A second agent, given one page and the checkouts at the pinned commits, re-read each statement against the code and the public docs, fixed what it found and reported counts. The table has its numbers. They are the agent's own counts of its own work, so read them as a rough guide to how much each draft needed, not as a measurement.
- **13 December 2026, five pages and the conventions list.** A third agent read pages 2.5, 2.6, 2.8, 2.9 and 3.5 and [conventions.md](conventions.md) as someone who knows that code would, and checked about 260 statements. It found none wrong and four imprecise, and those are fixed. It also re-ran ten of the counts on those pages and they matched.
- **14 December 2026, three statements found after the first pass.** Reading the same code for another page turned up three statements the passes above had let through, and each was checked against the pinned commits before it was changed. [Page 1.2](../architecture/1-2-life-of-one-secret.md) named ASP.NET's own password hasher where the server uses Bitwarden's `UserPasswordHasher`, which [page 1.3](../architecture/1-3-one-action-end-to-end.md) already said. [Page 2.6](../architecture/2-6-how-processes-talk.md) still spoke of three message systems in one sentence and one chapter title after the rest of the page had been corrected to two. [Page 3.3](../architecture/3-3-crypto-and-keys.md) gave a passkey's PRF output as the example for `SecretProtectedKeyEnvelope`, which passkey unlock does not use today. The table counts them.
- **Counts on [page 1.4](../architecture/1-4-teams-and-ownership.md)** come from [`tools/codeowners-share.py`](../tools/codeowners-share.py), which anyone can run on the three checkouts.

Nothing on the architecture pages has been run. [local-setup.md](local-setup.md) and [local-setup-from-zero.md](local-setup-from-zero.md) are the two pages backed by a running build.

## Page by page

"Wrong" means false at the pinned commit. "Imprecise" means true in outline but worded so that it would mislead. Both were corrected in the page. "Not settled" means the public code and docs could not confirm or refute it; those statements are marked INFERENCE, listed under "Not checked" on the page, or were taken out. "Removed" counts statements taken out.

The last column is mine. I tick a page once I have read it closely against the code myself.

| Page | Statements checked | Wrong | Imprecise | Not settled | Removed | Read closely by me |
| --- | --- | --- | --- | --- | --- | --- |
| [1.0 The whole system on one page](../architecture/1-0-the-whole.md) | 96 | 2 | 11 | 1 | 1 | |
| [1.1 What Bitwarden does, and the apps people use it through](../architecture/1-1-product-and-surfaces.md) | 125 | 2 | 17 | 2 | 0 | |
| [1.2 The life of one secret: what the server can and cannot see](../architecture/1-2-life-of-one-secret.md) | 112 | 6 | 15 | 2 | 1 | |
| [1.3 One action, end to end: log in, sync, unlock, edit, and the other device updates](../architecture/1-3-one-action-end-to-end.md) | 150 | 2 | 12 | 1 | 3 | |
| [1.4 Teams, and who owns what](../architecture/1-4-teams-and-ownership.md) | 118 | 7 | 16 | 2 | 9 | |
| [1.5 How a change ships](../architecture/1-5-how-a-change-ships.md) | 152 | 5 | 22 | 6 | 2 | |
| [1.6 The mobile apps](../architecture/1-6-mobile-apps.md) | 96 | 2 | 10 | 2 | 0 | |
| [1.7 Glossary: Bitwarden's words, and the ones that mean two things](../architecture/1-7-glossary.md) | 160 | 5 | 18 | 3 | 3 | |
| [2.0 The TypeScript clients: a map](../architecture/2-0-clients-map.md) | 96 | 1 | 10 | 0 | 1 | |
| [2.1 The clients repository and its libraries](../architecture/2-1-monorepo.md) | 102 | 6 | 20 | 3 | 1 | |
| [2.2 The browser extension](../architecture/2-2-browser-extension.md) | 120 | 1 | 10 | 1 | 0 | |
| [2.3 The desktop app](../architecture/2-3-desktop.md) | 160 | 1 | 16 | 6 | 0 | |
| [2.4 The web vault and the CLI](../architecture/2-4-web-and-cli.md) | 95 | 2 | 7 | 1 | 1 | |
| [2.5 State and storage](../architecture/2-5-state-and-storage.md) | 96 | 2 | 11 | 1 | 0 | |
| [2.6 How the processes talk to each other](../architecture/2-6-how-processes-talk.md) | 118 | 2 | 9 | 3 | 1 | |
| [2.7 Where a screen gets its data](../architecture/2-7-where-a-screen-gets-its-data.md) | 96 | 0 | 9 | 5 | 1 | |
| [2.8 Config and feature flags](../architecture/2-8-config-and-feature-flags.md) | 80 | 1 | 12 | 2 | 2 | |
| [2.9 The SDK, seen from TypeScript](../architecture/2-9-sdk-from-typescript.md) | 120 | 2 | 17 | 0 | 0 | |
| [2.10 Logging and Flight Recorder](../architecture/2-10-logging-and-flight-recorder.md) | 112 | 1 | 10 | 1 | 2 | |
| [3.0 The Rust SDK: a map](../architecture/3-0-sdk-map.md) | 100 | 2 | 13 | 4 | 3 | |
| [3.1 Reading Rust as a TypeScript person](../architecture/3-1-reading-rust.md) | 86 | 2 | 10 | 1 | 1 | |
| [3.2 One Rust codebase, three languages](../architecture/3-2-wasm-and-mobile.md) | 142 | 3 | 13 | 2 | 0 | |
| [3.3 Crypto and the key store](../architecture/3-3-crypto-and-keys.md) | 118 | 2 | 14 | 4 | 3 | |
| [3.4 State, sync and the server API](../architecture/3-4-state-sync-api.md) | 100 | 3 | 16 | 4 | 3 | |
| [3.5 IPC, the crate that lets Bitwarden apps talk to each other](../architecture/3-5-ipc.md) | 160 | 0 | 8 | 1 | 1 | |
| [3.6 Logging and the Flight Recorder](../architecture/3-6-flight-recorder.md) | 96 | 4 | 11 | 3 | 2 | |
| [3.7 Tests, and how a new SDK version reaches the apps](../architecture/3-7-tests-and-shipping.md) | 150 | 5 | 22 | 3 | 5 | |
| [4.0 The server: a map](../architecture/4-0-server-map.md) | 160 | 3 | 8 | 2 | 1 | |
| [4.1 The server: the life of one request](../architecture/4-1-request-life.md) | 151 | 2 | 16 | 1 | 1 | |
| [4.2 The server: data access and migrations](../architecture/4-2-data-and-migrations.md) | 128 | 3 | 11 | 2 | 1 | |
| [4.3 The server: push and live notifications](../architecture/4-3-push-and-notifications.md) | 112 | 2 | 15 | 3 | 2 | |
| [4.4 The server: config and feature flags](../architecture/4-4-config-and-flags.md) | 96 | 2 | 12 | 3 | 4 | |
| [4.5 The server: mail](../architecture/4-5-mail.md) | 118 | 3 | 4 | 0 | 1 | |
| [4.6 The server: cloud, self-hosted and licensed code](../architecture/4-6-cloud-self-hosted-licensed.md) | 150 | 5 | 8 | 3 | 7 | |
| [The index](../architecture/0-start-here.md) | 62 | 1 | 4 | 0 | 0 | |
| [Conventions](conventions.md) | 62 | 5 | 14 | 1 | 0 | |
| **Total** | **4,195** | **97** | **451** | **79** | **63** | |
