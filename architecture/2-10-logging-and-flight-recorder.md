---
title: Logging and Flight Recorder
objective: Where a log line goes in each client, what Flight Recorder is, how it gathers lines from several processes into one file, and what has and has not been built.
status: read from code, not run
repo: clients https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84
---

<!-- chapter: The short version -->

Part 2 (the TypeScript clients), page 2.10. [Back to the map of the clients](2-0-clients-map.md).

- **Flight Recorder is a small in-memory record of recent log lines that a user can download and send to support.** It is not telemetry. Nothing leaves the device unless the user clicks Download and sends the file themselves.
- **The record lives inside the Rust SDK.** Each JavaScript context that loads the SDK has one buffer holding the last 1,000 events. When the buffer is full the oldest event is dropped.
- **Rust and TypeScript lines land in the same buffer.** Rust log events are captured as they are logged. TypeScript `LogService` calls are copied in through a small bridge, so one timeline shows both.
- **One context per client collects for the others.** In the extension the background collects from the popup and other extension pages. On desktop the main process collects from the renderer. The events travel over the SDK-based IPC.
- **The file is a CSV.** `Bitwarden-diagnostic-report-YYYY-MM-DD.csv`, one row per event, with a column saying which process produced it.
- **Half of it is behind a feature flag.** Copying TypeScript lines in, and forwarding between processes, need the server flag `pm-30935-flight-recorder-ts-logging`, whose built-in default in the clients is off. Capturing Rust events and the Download button are not gated.
- **Everyday logging is one class.** Almost all TypeScript code logs through `LogService`. It prints to the console everywhere, and on desktop also writes a file, `app.log`.
- **Platform owns it.** In the clients' `CODEOWNERS` both logging libraries are listed under `@bitwarden/team-platform-dev`. In sdk-internal the crate falls under the default rule, which names the same team.

```stepper figure=figures/2-10-line.svg title="One log line in the extension, from the call to the CSV"
code: cls libs/logging/src/console-log.service.ts | prints and copies
code: rec libs/logging/src/flight-recorder-log-recorder.ts | the bridge into the SDK
code: dialog libs/logging-angular/src/troubleshooting-dialog/troubleshooting-dialog.component.ts | the Download button

# A line is logged
parts: call e-log cls
key: Code in the popup calls `logService.info(...)`. `LogService` is the one logging API in the clients, and `ConsoleLogService` is the class behind it.

Calling `console.log` directly is a lint error in this repository.

# It is printed
parts: cls e-console console
key: `ConsoleLogService` prints the line to the console of the context it runs in. For the popup that is the popup's own DevTools window.

In a production build `debug` lines stop here before anything else happens: they are neither printed nor recorded.

# It is copied to the recorder
parts: cls e-tee rec
key: Before printing, the same line is handed to a recorder object. The code calls this the tee.

The copy happens before any output filter. The comment in the code says it: "the filter gates output only, never what gets recorded".

# The recorder waits for two things
parts: rec e-write pbuf
key: `FlightRecorderLogRecorder` holds lines in a queue until the SDK has loaded and until it has been told whether the feature flag is on.

If the flag is on, the queue is written into the SDK with each line's original time. If it is off, the queue is thrown away and later lines are ignored. The queue holds at most 1,000 lines, and the first on-or-off answer is final for the life of that context.

# The popup's SDK forwards
parts: pbuf e-batch bbuf
key: The popup's SDK also captures its own Rust events. With forwarding on, it sends its events to the background in batches, at most one every 250 ms, instead of keeping them. Events logged by the IPC code itself stay in the popup.

The popup first waits up to 30 seconds for the background to answer. If nothing answers, events stay in the popup's own buffer.

# The background collects
parts: bown e-own bbuf
changed: bbuf
key: The background's buffer receives the batches and also the background's own events. It labels each forwarded event with the process it came from, and labels its own events when it answers a read.

The label comes from the IPC transport, not from the sender. The background accepts batches only from its own extension's pages, because web pages can also reach it over IPC.

# The user downloads the file
parts: dialog e-read pbuf e-read-ipc bbuf e-csv csv
changed: csv
key: The Troubleshooting dialog asks the popup's SDK to read. The SDK turns that into a request to the background, which answers with everything it holds. The result is sorted by time and saved as a CSV.

The popup's SDK adds what it kept for itself: its own IPC events and anything not yet sent. If the background does not answer within 5 seconds the file holds only what the popup still has.
```

<!-- chapter: Everyday logging -->

**One API.** `LogService` is an abstract class in `libs/logging`. Any service or component gets it by injection and calls one of four methods.

| Method | Where the line goes |
|---|---|
| `debug(...)` | Development builds only. In production it returns at once. |
| `info(...)` | `console.log` |
| `warning(...)` | `console.warn` |
| `error(...)` | `console.error` |

`LogService` also has three methods for timing: `measure`, `startMeasurement` and `mark`. They write entries that show up as tracks in the DevTools Performance panel. The `@measured` decorator writes the same kind of DevTools track entry directly, without going through `LogService`. `SdkLoadService.loadAndInit` is one user.

**One implementation.** `ConsoleLogService` is the class behind `LogService` in every client, directly or through a small subclass (desktop main, desktop renderer and the CLI each have one). It takes three constructor arguments: whether this is a development build, an optional filter that hides some levels from the console, and an optional recorder.

**The rule against `console`.** The lint setting `no-console` is an error across the repository. `ConsoleLogService` is the main exception. Elsewhere the rule is turned off one line at a time: 37 such comments name `no-console`, 21 of them outside spec and story files, for example in content scripts, where `LogService` is not available. A few build scripts and test tools turn it off for a whole file.

**Unhandled Angular errors.** `LoggingErrorHandler` in `libs/angular` replaces Angular's default error handler and calls `logService.error("Unhandled error in angular", ...)`.

**No crash reporter.** A search of the clients' code and dependencies found no package that sends errors or crashes to a service. What a developer sees is the console. What support sees is whatever the user sends.

**Old import paths still work.** `@bitwarden/common/platform/abstractions/log.service` and two neighbours are now one-line re-exports of `@bitwarden/logging`. A lot of code still imports the old paths.

<!-- chapter: Where the lines go, by client -->

| Context | Where its TypeScript lines appear | Kept on disk? |
|---|---|---|
| Extension background | The background's console (the service worker's DevTools) | No |
| Extension popup and other extension pages | That page's console | No |
| Extension helper loggers: the offscreen document, the clipboard helper, the background's start-up error logger and the code that registers content scripts | The console of the context they run in, through `new ConsoleLogService(false)` with no recorder | No, and never in Flight Recorder |
| Extension content scripts | The web page's console, by calling `console` directly. `LogService` is not available there. | No, and never in Flight Recorder |
| Web vault | The tab's console | No |
| Desktop renderer | The renderer's console, and sent to main | Yes, through main |
| Desktop main | The file `app.log`, and also the main process's terminal output, because `electron-log` keeps its console output on by default. A user normally sees only the file. | Yes |
| CLI | Warnings and errors only, on the standard error stream. With `BITWARDENCLI_DEBUG=true` info lines are printed too, on standard output (on standard error when `BW_RESPONSE=true`). | No |

**The SDK's own lines.** The Rust code logs through the SDK's own logger, which prints to the console of whichever context runs that copy of the WebAssembly. TypeScript sets only the level: info everywhere, errors only in the CLI. That level filters the SDK's whole logging pipeline, not only the console, which matters for the recorder (see "Two ways in" below).

```figure src=figures/2-10-desktop.svg title="Desktop: one renderer line takes two roads to main"
The upper road is the older one. The renderer sends each line over the Electron channel `ipc.log` and the main process writes it to `app.log`. The lower road is Flight Recorder: the renderer's SDK forwards its buffer to the main process's SDK over the SDK-based IPC. The two do not know about each other.
```

**`app.log`.** `ElectronLogMainService` writes with the `electron-log` library to `app.log` in the app's user data folder, at level info in production and debug in development. Lines from the native Rust module (see [desktop](2-3-desktop.md)) arrive through a callback and are prefixed `[NAPI]`. The code sets no size or rotation of its own, so `electron-log`'s defaults apply: at 1 MB the file is renamed to `app.old.log` and a new one is started.

<!-- chapter: What Flight Recorder is -->

**The name.** A flight recorder on an aircraft keeps the last stretch of data so it can be read after something went wrong. This one keeps the last 1,000 log events of a client in memory so a user with a problem can hand them to support.

**One event.** Every row has the same six parts.

| Part | What it holds | Example |
|---|---|---|
| `timestamp` | When it was logged, in milliseconds | `2026-12-11T09:14:03.120Z` in the CSV |
| `level` | `INFO`, `WARN`, `ERROR` (and `DEBUG` if the floor allowed it) | `INFO` |
| `target` | For Rust, the module that logged. For TypeScript, the word `typescript`. | `bitwarden_core::client` |
| `message` | The text | `Sync completed` |
| `fields` | Extra named values from a Rust log call, as strings. Empty for TypeScript lines. | `{"count":"12"}` |
| `process` | Which context produced it | `browser-popup`, `browser-background`, `desktop-renderer`, `desktop-main` or `web`. The SDK also defines `cli`, but no current path writes it. |

The example values are made up to show the shape.

**Where it is set up.** `init_sdk`, the function every loader calls once (see [the SDK from TypeScript](2-9-sdk-from-typescript.md)), installs the buffer. It takes two optional arguments for the recorder's level and size. The clients pass neither, so they get the defaults: level info, 1,000 events.

**Two ways in.** Rust code logs with the `tracing` library, and a hook in that pipeline copies each event into the buffer. TypeScript calls `FlightRecorderClient.write(timestamp, level, target, message)`, which applies the recorder's own level floor (info) and pushes to the same buffer.

**The CLI records less Rust.** In the CLI the recorder keeps only error-level Rust events, because the SDK's console level filter applies to the whole logging pipeline and the recorder's hook is part of that pipeline. (`init_sdk` adds an `EnvFilter` to the subscriber with `.with()`, next to the recorder's layer, and an `EnvFilter` used that way filters events for every layer.) TypeScript lines are written to the buffer directly, so they still go down to info. In the other clients both levels are info, so nothing is lost.

**What the flag does and does not gate.**

| Piece | Needs `pm-30935-flight-recorder-ts-logging`? |
|---|---|
| Capturing Rust events in each context's buffer | No. Always on (error level only in the CLI). |
| Copying TypeScript `LogService` lines into the buffer | Yes |
| Forwarding from popup to background, and renderer to main | Yes |
| The background and desktop main acting as collectors | No. They always listen. |
| The Download button | No |

> **With the flag off, a download still works, and is thin.** INFERENCE from the table: the file then holds only the Rust events of the context the user clicked in. From the popup that means none of the background's events.

**How each context learns the flag.** `DefaultConfigService` tells the log service (`gateLogRecorder`) whenever a stored config that is not older than the retrieval interval passes through it; a freshly fetched config is stored first and then passes through. A fallback config given out after a failed or slow fetch does not count. Only the first answer counts. So a change to the flag takes effect when that context next starts. The desktop main process has no `ConfigService`; at startup it reads the flag from the no-user configs saved on disk, one per server address, and treats it as on if any of them has it on.

```code lang=ts file=libs/logging/src/flight-recorder-log-recorder.ts
  record(level: LogLevel, message?: any, ...optionalParams: any[]): void {
    if (this.enabled === false) {
      return;
    }

    try {
      const timestamp = Date.now();
      const sdkLevel = toSdkLevel(level);
      const text = this.format(message, optionalParams);

      if (this.client != null && this.enabled) {
        this.client.write(timestamp, sdkLevel, this.target, text);
      } else if (this.queue.length < MAX_QUEUE) {
        this.queue.push({ timestamp, level: sdkLevel, message: text });
      }
    } catch {
      // Ignore error
    }
  }
```

**How TypeScript values become text.** `safeStringify` turns each argument into a string without ever throwing. An `Error` becomes its name, message and the first 200 characters of its stack. Binary buffers keep only their type and size.

<!-- chapter: Collectors and forwarders -->

**The problem this solves.** Each context has its own copy of the SDK, so each has its own buffer. Before aggregation, a download from the popup had no background events, and the popup's events were lost when it closed.

**Two roles.** A collector keeps events for the whole client. A forwarder sends its events to the collector.

| Client | Collector | Forwarders |
|---|---|---|
| Browser extension | Background | Extension pages that run the popup's Angular app (the SDK's comment names popup, popout and sidebar) |
| Desktop | Main process | Renderer |
| Web vault | None: one context, one buffer | |
| CLI | None: one process, one buffer | |

**It rides on the SDK-based IPC.** The batches and the read request are ordinary messages on the IPC described in [how processes talk](2-6-how-processes-talk.md). In the terms of that chapter the shape is hub and spoke: a forwarder talks only to its collector.

**The numbers in the Rust code.**

| Setting | Value |
|---|---|
| How often a forwarder sends a batch | At most every 250 ms |
| How long a forwarder waits for its collector at start | Up to 30 seconds. If the collector answers with an error because it is still starting, the forwarder asks again after 250 ms. |
| How long a read waits for the collector's answer | 5 seconds |
| What a forwarder keeps for itself | Events logged by the IPC code itself, because forwarding those would loop |
| What happens to a batch that fails to send | It is dropped |

**Who a collector listens to.** The background accepts batches only from its own extension pages, and desktop main only from its renderer. The module's comment gives the reason: "The browser background also receives IPC traffic from web pages, which must not be able to read or inject events." The process label is taken from where the transport says the message came from: "forwarders do not self-declare".

**Where it is switched on.** The collectors call `enableFlightRecorderCollection` during startup, straight after IPC is ready. The forwarders call `FlightRecorderForwardingService.enable(...)` from their Angular init service, which checks the flag first.

<!-- chapter: The export -->

**Where the button is.**

| Client | How the user gets there | What opens |
|---|---|---|
| Browser extension | The About page has a "Troubleshooting" row | The Troubleshooting dialog, with a Download button and a link to Bitwarden's contact page |
| Desktop | The Help menu has a "Troubleshooting" submenu with "Download diagnostic report" | The same dialog, shared from `libs/logging-angular` |
| Web vault | The page at `settings/data-recovery`, titled "Troubleshooting" | A download component on that page. No menu link to the page was found by search. |
| CLI | Nothing | The CLI records but has no command to export |

**What Download does.** It reads the events, labels any that have no process with the context it is running in, sorts by time, and builds the CSV with the Papa Parse library.

**The file.** Columns are `timestamp, level, target, message, fields, process`. Every value is quoted. Values that begin with `=`, `+`, `-`, `@`, tab or carriage return are escaped so a spreadsheet does not run them as formulas.

**Nothing is uploaded.** The dialog saves a file. Its text asks the user to share that file with Bitwarden Support and links to `https://bitwarden.com/contact/`.

<!-- chapter: What is not there -->

- **No persistence.** INFERENCE: the buffer is WebAssembly memory and no code path writes it to storage, so it is gone when the context ends. Quitting the app, closing the popup before a batch is sent, or the browser stopping the extension's service worker each lose events.
- **No redaction inside the recorder.** It stores whatever text it is given. Keeping secrets out is the job of the code that logs. On the Rust side there are two aids: a wrapper type that prints a placeholder instead of a secret value, and a logging macro that refuses to record function arguments by default. On the TypeScript side the only automatic aid is that the recorder keeps only the type and size of binary buffers. Beyond those, the docs rule "Never log sensitive data" applies.
- **Some extension code is outside it.** The offscreen document, the clipboard helper, the background's start-up error logger, the code that registers content scripts, and every content script print to a console with no recorder.
- **The CLI has no export.**
- **Size is a count, not bytes.** 1,000 events, however long each one is.
- **Two different things are called event logs.** `EventCollectionService` sends organization audit events to the server for administrators. It has nothing to do with diagnostics. The web component that downloads the Flight Recorder file happens to be named `DownloadEventLogsComponent`.
- **Mobile is separate.** The SDK's mobile bindings take a logging callback and install no Flight Recorder buffer. What the mobile apps do with the callback lives in the mobile repositories, which were not read.

<!-- chapter: History and open work -->

Dates are the dates of the squash-merge commits in each repository's history. The open pull request was read on GitHub on 13 Dec 2026.

| When | What | Where |
|---|---|---|
| Apr 2026 | The Rust crate, the capture hook, and its exposure to WebAssembly | sdk-internal #908, #909, #910 |
| Apr to May 2026 | A TypeScript wrapper, then the user-facing Download button | clients #20171, #20420 |
| Aug to Sep 2026 | A level floor and a write function in Rust; TypeScript lines copied in; wired into every client behind the flag | sdk-internal #1318, #1319; clients #22379, #22613, #23448 |
| 16 Nov 2026 | Forwarding over IPC in the SDK | [sdk-internal #1614](https://github.com/bitwarden/sdk-internal/pull/1614) |
| 8 Dec 2026 | The clients use it: background and desktop main collect | [clients #24805](https://github.com/bitwarden/clients/pull/24805) |
| Open, draft | Log Angular route changes to the recorder | [clients #25458](https://github.com/bitwarden/clients/pull/25458) |

**What the open pull request adds.** #25458 was opened on 9 Dec 2026 and was still a draft when read on 13 Dec. It adds a `RouterLogService` that logs a line such as `[Router] Navigated to /vault` on each navigation. It logs route patterns only, never the full address, query or fragment, with an allow-list for the few route parameters that are safe to show. It is not in the code this page was read at.

**What that pull request says about the state of things.** Its description places it under an epic labelled "Flight Recorder Phase 2". It adds `LogService.recorderEnabled()` and `LogRecorder.whenDecided()` so that route logging follows the recorder's on-or-off decision, and says this gate "goes away with PM-44113". At the pinned commit the flag plumbing in `DefaultConfigService` carries the comment "Remove with `PM30935_FlightRecorderTsLogging`".

<!-- chapter: Where is what -->

On GitHub: [`logging/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/libs/logging/) and [`bitwarden-logging/`](https://github.com/bitwarden/sdk-internal/tree/3bc960095e35f0adfcfe4d24079a9cebe1b10481/crates/bitwarden-logging/).

```filetree
. clients/
.   libs/logging/src/
.     log.service.ts -- the LogService API
.     console-log.service.ts -- the one implementation; the tee
.     flight-recorder-log-recorder.ts -- TypeScript lines into the SDK, with the waiting queue
.     flight-recorder.ts -- read, label, sort
.     flight-recorder-export.ts -- the CSV
.     safe-stringify.ts -- any value to text, without throwing
.   libs/logging-angular/src/
.     flight-recorder-forwarding.service.ts -- checks the flag, turns forwarding on
.     flight-recorder.service.ts -- the injectable reader
.     troubleshooting-dialog/ -- the dialog with the Download button
.   libs/angular/src/platform/services/logging-error-handler.ts -- unhandled Angular errors
.   libs/common/src/platform/services/config/default-config.service.ts -- gateLogRecorder: flag to recorder
.   apps/browser/src/background/main.background.ts -- the background's logger and collector
.   apps/browser/src/popup/services/init.service.ts -- the popup turns forwarding on
.   apps/desktop/src/main.ts -- main's recorder, collector and flag-from-disk
.   apps/desktop/src/platform/services/
.     electron-log.main.service.ts -- app.log, the ipc.log handler, [NAPI] lines
.     electron-log.renderer.service.ts -- recorder, console, then ipc.log
.   apps/web/src/app/key-management/data-recovery/ -- the web vault's download
. sdk-internal/
.   crates/bitwarden-logging/src/
.     circular_buffer.rs -- the buffer
.     layer.rs -- the hook that captures Rust events
.     global.rs -- the one buffer per context; the write used by TypeScript
.     event.rs -- the six parts of an event
.     ipc.rs -- collectors and forwarders
.   crates/bitwarden-wasm-internal/src/
.     init.rs -- init_sdk: installs the recorder and the console logger
.     flight_recorder.rs -- what TypeScript can call
```

<!-- chapter: Docs versus code -->

- **contributing-docs does not mention Flight Recorder.** A search of the docs for the name finds nothing. The feature is documented by the crate's README, code comments and pull request descriptions.
- **The docs' logging page is general guidance with one language sub-page, for Rust.** It says "Never log sensitive data" and covers log levels. It does not mention `LogService` or that client logs can now be exported.
- **The docs' Rust logging page teaches the standard `instrument` attribute with a hand-written skip list.** The SDK now has its own stricter macro. This was read in the README of the `bitwarden-logging-macro` crate, not tested.
- **The open pull request says the web vault "has no troubleshooting export yet".** The code at the pinned commit has one, at `settings/data-recovery`. A text search found no menu link to that page.
- **The docs' TypeScript style page imports `LogService` from the old `@bitwarden/common` path.** It works, as a re-export.

Docs read: [`docs/contributing/logging/`](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/logging).

<!-- chapter: Sources and checks -->

**Commits read.** clients `707d337e0a`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`, all dated 11 Dec 2026. Pull requests read on GitHub on 13 Dec 2026.

**How to read the claims.** Everything is FACT (read in the code at that commit) unless marked INFERENCE. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started.

**Not checked.**

- **Nothing was run.** No file was downloaded and no buffer was inspected.
- **What happens to the recorder in a context that never gets a fresh config.** Lines wait in the queue of 1,000; nothing in the code settles it.
- **Whether every extension page type (popout, sidebar) forwards.** The transport labels them as extension pages; which pages load the popup's Angular app was not traced.
- **Whether the web vault's Troubleshooting page has a menu entry.** None was found by text search.
- **Whether the extension's buffer survives the service worker being stopped.** The code suggests not.
- **The mobile apps.**
- **The earlier pull requests in the history table** (all except #25458) were matched to their squash-merge commits by number and title; their descriptions were not read.
