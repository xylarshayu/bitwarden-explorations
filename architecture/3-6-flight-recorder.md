---
title: 3.6 Logging and the Flight Recorder
objective: How the Rust SDK logs, what the Flight Recorder keeps and where, how logs from two processes end up in one report, what is kept out of logs on purpose, and what is merged, flagged and still open.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
repo: Clients https://github.com/bitwarden/clients/blob/707d337e0a
repo: Docs https://github.com/bitwarden/contributing-docs/blob/07fbe90
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **The Flight Recorder is a list of the last 1000 log events, kept in memory inside the SDK. [FACT]** When it is full, the oldest event is dropped. Nothing is written to disk and nothing is sent to a server.
- **The only way out is a user pressing Download. [FACT]** The app turns the list into a CSV file, the "diagnostic report", which the user can send to support.
- **Rust log events always go in. TypeScript log lines go in only behind a feature flag. [FACT]** The flag is `pm-30935-flight-recorder-ts-logging` and defaults to off.
- **Each JavaScript context has its own SDK, so each has its own list. [FACT]** The extension popup and the desktop window therefore send their events to a longer-lived process over IPC: the extension background, or the desktop main process. That part merged on 16 November (SDK) and 8 December 2026 (clients). It runs only when the flag is on.
- **What a downloaded report holds depends on the flag. [FACT]** With the flag off, a report holds only the Rust events of the context where Download was pressed: the web vault page, the extension popup, or the desktop window. With the flag on, it also holds TypeScript lines, and in the extension and the desktop app it holds the background's or main process's events too. The CLI cannot download a report.
- **Function arguments are never logged by default. [FACT]** The SDK wraps the standard Rust logging attribute so that it records nothing about arguments unless a field is named explicitly. The exception is a build with the `dangerous-crypto-debug` feature: `init_sdk` then prints a warning that it "MUST NOT BE USED IN PRODUCTION BUILDS".
- **`@bitwarden/team-platform-dev` owns it in both repositories. [FACT]** In `clients` through the `libs/logging` and `libs/logging-angular` lines of `CODEOWNERS`, in `sdk-internal` as the default owner.
```

Rust syntax on this page is explained on [3.1 Reading Rust](3-1-reading-rust.md). The IPC used in chapter 3 is explained on [3.5 IPC](3-5-ipc.md).

<!-- chapter: 1. What the Flight Recorder is -->

## One picture

The name comes from aircraft: a recorder that always runs and keeps only the most recent stretch, for reading after something went wrong. Here it holds log events.

The figure shows the browser extension with the flag on, because then its two contexts work together. The web vault and the CLI have one context each: for them, picture only the right-hand box.

```stepper figure=figures/3-6-flight-recorder.svg title="From a log line to a diagnostic report"
code: rs crates/bitwarden-wasm-internal/src/init.rs | init_sdk sets up logging
code: layer crates/bitwarden-logging/src/layer.rs | FlightRecorderLayer
code: buffer crates/bitwarden-logging/src/circular_buffer.rs | CircularBuffer
code: sink crates/bitwarden-logging/src/ipc.rs | the forwarding sink and the collector
code: ts [Clients] libs/logging/src/flight-recorder-log-recorder.ts | the TypeScript recorder that calls write()
code: bgsrc [Clients] apps/browser/src/background/main.background.ts | where the background starts collecting
code: dialog [Clients] libs/logging-angular/src/troubleshooting-dialog/troubleshooting-dialog.component.ts | the dialog
code: csv [Clients] libs/logging/src/flight-recorder-export.ts | buildFlightRecorderCsvExport

# A ring buffer of 1000 events
parts: buffer
key: The buffer is bounded by a count of events, not by bytes or by time. It lives in memory and ends with the process.

A ring buffer is a fixed-size list where adding to a full list removes the oldest entry.

Each entry is a `FlightRecorderEvent`: a timestamp in milliseconds, a level such as `INFO`, a target (the Rust module path), a message, a map of extra fields, and the name of the process it came from.

The size is the third argument of `init_sdk`. It defaults to 1000. Passing 0 switches the recorder off. The TypeScript apps pass only the first argument, so every app gets 1000.

# Rust events reach it through a layer
parts: rs layer e-rs
key: Rust code logs with the tracing library. The Flight Recorder is one more listener on that library, next to the console.

Rust code writes `tracing::info!("...")`. `tracing` is the standard Rust logging library. It hands each event to every registered **layer**, which is a listener.

`init_sdk` stacks up to four layers: `FlightRecorderLayer`, a console printer, a level filter (an `EnvFilter`, itself a layer) and, only in builds with the `performance-tracing` feature, a performance layer.

The layer drops three kinds of event: events from the logging crate itself, events more verbose than the configured level (default `INFO`), and events made while sending Flight Recorder data.

# TypeScript log lines can go into the same buffer
parts: ts e-ts
key: With the feature flag on, every LogService line is also written into the Rust buffer, so one report holds both languages in time order.

The TypeScript `LogService` has an optional recorder. When enabled, each log line is also passed to `FlightRecorderClient.write(timestamp, level, target, message)`, a WASM function.

The flag `pm-30935-flight-recorder-ts-logging` gates this. Each context settles it once, at the first config it sees, so changing it needs a restart. The desktop main process reads the config saved on disk by an earlier run, so it may need a second restart (INFERENCE from `cachedFlagEnabled` in `apps/desktop/src/main.ts`; not run).

Calls to `debug()` do not get this far in production builds: `ConsoleLogService.debug()` returns early unless the build is a development build. Even in development builds they are dropped by the Rust side, because the Flight Recorder level is `Info`.

# The popup has its own buffer, and it disappears
parts: sink e-layer e-ts
key: Each context loads its own copy of the WASM module, so the popup's events are in the popup's memory. Closing the popup would lose them.

The buffer is a Rust global. A global in WASM belongs to one loaded module, and each JavaScript context loads its own: the background, each popup, each tab.

So, when the flag is on, a short-lived context becomes a **forwarder**. Once its collector answers, its events go into a forwarding sink in place of the local buffer. The sink holds them and, at most once every 250 ms, sends what it has as one batch.

# Batches go to the collector over IPC
parts: sink buffer e-forward
key: The batch is an ordinary bitwarden-ipc message on the topic platform.flight-recorder.batch. The collector stores the events and stamps where they came from.

The **collector** is the long-lived context: the extension background, or the desktop main process. The popup forwards to its background. The desktop window forwards to the desktop main process.

The collector accepts batches only from its own kind of forwarder. Example: the extension background accepts them from `BrowserForeground` sources and ignores web pages, which can also send it IPC messages.

It labels each event with a process name taken from the IPC source, for example `browser-popup`.

If a send fails, that batch is dropped. The code's comment calls this "Best-effort".

# The collector's own logs go in directly
parts: bgsrc buffer e-bg
key: The collector's buffer ends up holding its own events and its forwarders' events, interleaved.

The background runs the same layer. Its events go straight into its buffer without a label. They get the label `browser-background` when a forwarder reads the buffer.

Collection is always switched on in the extension background and the desktop main process. The flag is checked on the forwarding side.

# The user downloads a report
parts: dialog buffer csv e-read e-csv
key: With the flag on, the dialog asks the collector for its whole buffer and adds this context's own events. With the flag off, it reads only this context's buffer. Then it sorts by time and writes a CSV file.

In the extension: Settings, About, Troubleshooting. In the desktop app: Help, Troubleshooting, Download diagnostic report. In the web vault the Download button is on the Troubleshooting page at `/settings/data-recovery`; at this commit no link in the clients repository points to that route.

From a forwarder, the read is an IPC request named `ReadFlightRecorder` with a 5-second limit (the default when no abort signal is passed, and the clients pass none). The result is merged with this context's own local buffer (mainly IPC events, which are never forwarded) and the events still waiting in the sink. This happens only in a forwarder, so only when the flag is on. With the flag off, the popup or desktop window reads only its own buffer, and the background's or main process's events are not in the report.

The file is named `Bitwarden-diagnostic-report-` plus the date. Columns: timestamp, level, target, message, fields, process. Cells that start with `=`, `+`, `-`, `@`, a tab or a carriage return are escaped so a spreadsheet does not run them as formulas.
```

## The same thing as a table

| Context | Role | Where its events end up |
|---|---|---|
| Extension background | Collector | Its own buffer |
| Extension pages: popup, popout, sidebar | Forwarder (when the flag is on) | The background's buffer |
| Desktop main process | Collector | Its own buffer |
| Desktop window | Forwarder (when the flag is on) | The main process's buffer |
| Web vault | Neither. One context. | Its own buffer |
| CLI | Neither. One context. | Its own buffer. There is no way to read it. **[FACT]** |
| iOS and Android | Not this code | The SDK gives the mobile apps a callback for Rust log events (`LogCallback`). **[FACT]** Its doc comment says mobile implementations forward these to their Flight Recorder; the mobile code was not read. |

<!-- chapter: 2. The Rust side in three excerpts -->

## Setting it up

This is the function every TypeScript app calls once, before anything else in the SDK.

```code lang=rust file=crates/bitwarden-wasm-internal/src/init.rs
@note line=2: `Option<T>` is "a T or nothing". TypeScript may leave each argument out.
@note line=8: `unwrap_or` supplies the default.
@note line=11: `NonZeroUsize::new(0)` gives `None`, so size 0 means "no recorder".
@note line=14: `.map` on an Option: build the layer only if there is a size.
@note line=21: The stack of listeners: the flight recorder, the console printer, a level filter (itself a layer) and an optional performance layer.
pub fn init_sdk(
    log_level: Option<LogLevel>,
    flight_recorder_level: Option<LogLevel>,
    flight_recorder_buffer_size: Option<usize>,
) {
    console_error_panic_hook::set_once();

    let log_level = convert_level(log_level.unwrap_or(LogLevel::Info));
    let flight_recorder_level = convert_level(flight_recorder_level.unwrap_or(LogLevel::Info));
    let flight_recorder_buffer_size =
        NonZeroUsize::new(flight_recorder_buffer_size.unwrap_or(1000));

    // If the flight recorder buffer size we get is zero, we disable the flight recorder entirely.
    let flight_recorder_layer = flight_recorder_buffer_size.map(|size| {
        let config = FlightRecorderConfig::new(size, flight_recorder_level);
        init_flight_recorder(config)
    });

    // ... build `fmt` (console output) and `filter` (console level) ...

    let _ = tracing_subscriber::registry()
        .with(flight_recorder_layer)
        .with(fmt)
        .with(filter)
        .with(perf_layer)
        .try_init();

    // ... a `dangerous-crypto-debug` warning ...
}
```

Full text: [`init_sdk in init.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/src/init.rs#L27-L78).

```callout tone=warning title="The console level also limits the Flight Recorder"
**[FACT, from reading the `tracing-subscriber` 0.3.23 source; not run.]** The level filter is added with `.with(filter)`, which in `tracing-subscriber` is a global filter: when any layer's `enabled` returns false, the event reaches no layer (`layer/layered.rs` lines 105-119). So the Flight Recorder never sees a Rust event below the console level, and setting `flight_recorder_level` more verbose than the console level has no effect.

With both levels at `Info` this changes nothing. The CLI sets the console level to `Error` (`cli-sdk-load.service.ts`). So the CLI's buffer holds only Rust errors. TypeScript lines are not affected: `write()` goes around the `tracing` stack.
```

## Deciding what to keep

```code lang=rust file=crates/bitwarden-logging/src/layer.rs
@note line=1: "FlightRecorderLayer implements the Layer interface, for any subscriber type S."
@note line=5: Called by `tracing` for every log event in the process.
@note line=9: Events from this crate are skipped, so logging about logging cannot loop.
@note line=14: In `tracing`, a more verbose level compares as greater. `DEBUG > INFO`.
@note line=18: True while the forwarder is sending a batch.
@note line=22: `event.into()` converts the `tracing` event into a `FlightRecorderEvent`.
impl<S> Layer<S> for FlightRecorderLayer
where
    S: Subscriber,
{
    fn on_event(&self, event: &Event<'_>, _ctx: Context<'_, S>) {
        let metadata = event.metadata();

        // Filter out our own logging to prevent recursion
        if metadata.target().starts_with("bitwarden_logging") {
            return;
        }

        // Skip events more verbose than configured level
        if *metadata.level() > self.level {
            return;
        }

        if is_suppressed() {
            return;
        }

        self.sink.push(event.into());
    }
}
```

Full text: [`layer.rs lines 59 to 82`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-logging/src/layer.rs#L59-L82).

- **Only events are recorded. Spans are not. [FACT]** A span is `tracing`'s word for "a stretch of time with a name", such as one function call. The layer implements `on_event` and nothing for spans.
- **Fields attached to a span are therefore not in the report. [FACT]** Example: `Cipher::decrypt` attaches `cipher_id` to its span. An error inside it is recorded, without the cipher id. The console output does show span fields.

## Keeping the last 1000

```code lang=rust file=crates/bitwarden-logging/src/circular_buffer.rs
@note line=2: `Mutex<...>` is a lock around the data. `VecDeque` is a double-ended queue.
@note line=7: Take the lock. The lock is released when `buffer` goes out of scope at the end of the function.
@note line=10: Full: remove the oldest.
@note line=15: Add the newest at the back.
pub struct CircularBuffer<T> {
    buffer: Mutex<VecDeque<T>>,
    capacity: usize,
}
// ... impl<T> CircularBuffer<T> { ...
    pub fn push(&self, item: T) -> Option<T> {
        let mut buffer = self.buffer.lock().expect("CircularBuffer mutex poisoned");

        let evicted = if buffer.len() >= self.capacity {
            buffer.pop_front()
        } else {
            None
        };

        buffer.push_back(item);
        evicted
    }
```

Full text: [`circular_buffer.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-logging/src/circular_buffer.rs#L15-L56).

- **There is no size limit per event in Rust. [FACT]** The bound is 1000 events of whatever length. On the TypeScript side, `safeStringify` caps error stack traces at 200 characters and reduces binary buffers to their type and size before a line is written to the recorder.

<!-- chapter: 3. Two processes, one report -->

## Why IPC is involved

Before forwarding existed, the popup's events "were lost when the popup closed" (the description of [clients #24805](https://github.com/bitwarden/clients/pull/24805)).

| Piece | What it does | Where |
|---|---|---|
| `enableFlightRecorderForwarding(ipcClient, destination)` | Called in a forwarder. Once the collector answers a discover request, replaces the local sink with one that sends batches to `destination`. | SDK `bitwarden-logging/src/ipc.rs`, called from clients `flight-recorder-forwarding.service.ts` |
| `enableFlightRecorderCollection(ipcClient, role)` | Called in a collector. Subscribes to batches and registers the read handler. | Same Rust file, called from `main.background.ts` and desktop `main.ts` |
| `FlightRecorderBatch` | The message. Topic `platform.flight-recorder.batch`. | `ipc.rs` |
| `ReadFlightRecorderRequest` | The request a forwarder sends to read the collector's buffer. Name on the wire: `ReadFlightRecorder`. | `ipc.rs` |

The numbers, all constants in `ipc.rs`: one batch per 250 ms at most; a read waits up to 5 seconds; a forwarder starts sending as soon as its collector answers a discover request. If no answer comes within 30 seconds it gives up, and that context keeps its events locally for the rest of its life.

## Two loops it has to avoid

- **Sending a batch produces log events. [FACT]** The IPC crate logs. If those events were forwarded, each batch would create the next one. The send is wrapped in `without_flight_recorder`, which sets a flag the layer checks (`is_suppressed()` in the excerpt above).
- **The flag does not cover work handed to other tasks. [FACT]** So there is a second guard: events whose target starts with `bitwarden_ipc` or `bitwarden_threading` are never forwarded. They stay in the forwarder's local buffer.

## Who may write into the collector

The comment at the top of `ipc.rs` gives the reason for the source check: "The browser background also receives IPC traffic from web pages, which must not be able to read or inject events."

```code lang=rust file=crates/bitwarden-logging/src/ipc.rs
@note line=2: `match` picks a branch by which variant `self` is.
@note line=3: `matches!` is true if the value fits the pattern. `{ .. }` means "any fields".
fn accepts(self, source: &Source) -> bool {
    match self {
        Self::BrowserBackground => matches!(source, Source::BrowserForeground { .. }),
        Self::DesktopMain => matches!(source, Source::DesktopRenderer),
    }
}
```

This is what page 3.5 describes for any handler that cares who is asking: it checks the source itself.

<!-- chapter: 4. Keeping secrets out of logs -->

## The problem

Rust's standard way to log a function call is the attribute `#[tracing::instrument]`. By default it records every argument. The README of the SDK's wrapper gives the example: forgetting to opt out on a function like `derive_master_key(password, email, ...)` "would log the user's password".

## What the SDK does about it

| Guard | What it does | Where |
|---|---|---|
| `#[bitwarden_logging::instrument]` | A wrapper around the standard attribute that always adds `skip_all`: record no arguments. To record one, name it: `fields(cipher_id = ?self.id)`. | `crates/bitwarden-logging-macro/src/lib.rs` |
| A compile error | Writing `skip` or `skip_all` yourself inside the wrapper is rejected, so the rule cannot be half-applied. | Same file |
| A custom lint | Using the standard `tracing::instrument` directly is flagged. It is a dylint lint, at warn level, run in CI. | `support/lints/tracing_instrument/` **[FACT]** |
| `Sensitive<T>` and key types | Their debug output is `[REDACTED]` (for `Sensitive<T>`) or the type name plus non-secret metadata such as a key id (for symmetric keys), not the key bytes, except in `dangerous-crypto-debug` builds. | `crates/bitwarden-sensitive-value/`, `crates/bitwarden-crypto/` **[FACT]** |

The heart of the wrapper is one generated line:

```code lang=rust file=crates/bitwarden-logging-macro/src/lib.rs
@note line=1: `quote!` builds Rust code as output. This is a macro that writes an attribute.
@note line=4: The standard attribute, with `skip_all` first, then whatever the caller passed.
quote! {
    // ... three comment lines on why the lint is allowed here ...
    #[allow(unknown_lints, tracing_instrument)]
    #[::tracing::instrument(skip_all #(, #args_iter)*)]
    #item2
}
```

A real use, from [`cipher.rs line 1643`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher.rs#L1643):

```code lang=rust file=crates/bitwarden-vault/src/cipher/cipher.rs
@note line=1: `err` logs an event if the function returns an error. `fields(...)` names three values to record: two ids and the cipher type. `?` before a value means "format with Debug".
#[bitwarden_logging::instrument(err, fields(cipher_id = ?self.id, org_id = ?self.organization_id, kind = ?self.r#type))]
```

- **At this commit, every `fields(...)` on the wrapper in production code names ids, key slot ids, or plain settings (the KDF parameters, a format version, the cipher type), not names, passwords or key material. [FACT, from a sweep of `crates/`]** That is a convention the wrapper makes easy, not something it can prove. A plain `tracing::info!("{}", secret)` would still log a secret.

<!-- chapter: 5. Status: merged, flagged, open -->

## Where it stands

| Piece | State | Reference |
|---|---|---|
| Rust crate `bitwarden-logging`, the layer, the WASM functions | Merged, April 2026 | sdk-internal #908, #909, #910 |
| Download button in the web vault | Merged, May 2026 | clients #20420 |
| TypeScript lines written into the Rust buffer | Merged, August and September 2026. Behind the flag. | sdk-internal #1318, #1319; clients #22379, #22613 |
| Forwarding events over IPC, SDK side | Merged 16 November 2026 | sdk-internal #1614 |
| Forwarding events over IPC, clients side | Merged 8 December 2026. Forwarding is behind the flag. | clients #24805 |
| Logging Angular route changes | **Open draft** on 11 December 2026 | clients #25458 |

The dates and numbers in all rows are **[FACT]**, re-read from GitHub on 13 December 2026. #25458 is open, draft, 988 lines added.

## What the open pull request adds

Clients #25458, "Log Angular route changes to the Flight Recorder": **[FACT, read from the pull request]**

- **One log line per navigation.** Example: `[Router] Navigated to /vault`.
- **Route patterns, not real URLs.** A Send link is logged as `/send/:sendId/:key`, so the id and key in the address are not recorded. An allow-list names the few parameter values that are safe.
- **Off unless the recorder is on.** It adds a way to ask the log service whether recording was enabled.

## What the flag does and does not gate

| Thing | Gated by `pm-30935-flight-recorder-ts-logging`? |
|---|---|
| Rust events going into the local buffer | No. Always on. |
| The collector listening in the extension background and desktop main process | No. Always on. |
| TypeScript log lines going into the buffer | Yes |
| The popup and desktop window forwarding to the collector | Yes |
| A report from the popup or desktop window including the background's or main process's events | Yes. The read goes to the collector only from a forwarder. |

## What a downloaded report holds

| Where Download is pressed | Flag off | Flag on |
|---|---|---|
| Web vault page | Rust events from that page | Rust events and TypeScript lines from that page |
| Extension popup | Rust events from the popup only. The background still records its own, but nothing reads them. | The background's buffer (its own events and those forwarded by extension pages), plus the popup's IPC events and unsent events |
| Desktop window | Rust events from the window only. The main process still records its own, but nothing reads them. | The main process's buffer (its own events and those forwarded by the window), plus the window's IPC events and unsent events |
| CLI | No way to download | No way to download |

<!-- chapter: 6. Where is what -->

## In the SDK

```filetree
. crates/bitwarden-logging/ -- Platform
  . src/layer.rs -- FlightRecorderLayer: the listener on tracing
  . src/event.rs -- FlightRecorderEvent and the conversion from a tracing event
  . src/visitor.rs -- pulls the message and fields out of an event
  . src/circular_buffer.rs -- the ring buffer
  . src/global.rs -- the process-wide buffer, sink and level; write_flight_recorder
  . src/sink.rs -- the swappable "where do events go" slot
  . src/suppress.rs -- without_flight_recorder
  . src/ipc.rs -- forwarding, collection, the aggregated read. The largest file, 829 lines.
  . benches/ -- performance targets for capture, push and read
. crates/bitwarden-logging-macro/src/lib.rs -- the instrument wrapper, 60 lines
. crates/bitwarden-wasm-internal/src/
  . init.rs -- init_sdk
  . flight_recorder.rs -- what TypeScript sees: FlightRecorderClient, enableFlightRecorderForwarding, enableFlightRecorderCollection
. crates/bitwarden-uniffi/src/log_callback.rs -- the callback mobile apps use in place of all this
```

## In clients

```filetree
. libs/logging/src/ -- Platform
  . log.service.ts -- the LogService abstract class
  . console-log.service.ts -- the usual implementation; tees lines to a recorder
  . log-recorder.ts -- the recorder interface
  . flight-recorder-log-recorder.ts -- the recorder that calls FlightRecorderClient.write
  . flight-recorder.ts -- read(): asks the SDK, labels and sorts events
  . flight-recorder-export.ts -- builds the CSV
  . safe-stringify.ts -- turns log arguments into text for the recorder, capping stack traces
. libs/logging-angular/src/ -- Platform
  . flight-recorder.service.ts -- Angular wrapper of FlightRecorder; picks the process label (browser-popup, desktop-renderer, web)
  . flight-recorder-forwarding.service.ts -- checks the flag, then enables forwarding
  . troubleshooting-dialog/ -- the dialog with the Download button
. apps/browser/src/background/main.background.ts -- starts collection as "BrowserBackground"
. apps/browser/src/popup/services/init.service.ts -- starts forwarding to the background
. apps/desktop/src/main.ts -- starts collection as "DesktopMain"
. apps/desktop/src/app/services/init.service.ts -- starts forwarding to the main process
. apps/web/src/app/key-management/data-recovery/download-event-logs.component.ts -- the web vault's Download button
```

```callout tone=decision title="The points that matter most"
- **P0: what is in a report and what is not.** Rust events at `INFO` and above (errors only in the CLI, which has no download), TypeScript lines if the flag is on, no arguments, no span fields. In the extension and the desktop app, events from the background or main process appear only when the flag is on. When a report lacks something, this list says why.
- **P0: use `#[bitwarden_logging::instrument]`, never the plain one.** Name ids in `fields(...)`. Never names, secrets or keys.
- **P1: the collector and forwarder split.** Adding a new kind of context (a new window, a worker) means deciding which it is.
- **P1: the open route-logging pull request** is the nearest piece of work in this area.
- **P2: the benchmarks and the mobile callback.**
```

<!-- chapter: 7. Docs versus code, and what was not checked -->

## Where the docs and the code disagree

- **No page in contributing-docs describes the Flight Recorder. [FACT]** The sources are the crate's code and comments and the pull request descriptions. There is nothing to disagree with yet.
- **The default level differs between two places in the code. [FACT]** The Rust config type defaults to `DEBUG`. `init_sdk` passes `Info`. The apps go through `init_sdk`, so `Info` is what runs.
- **The wrapper's README says the lint defaults to `allow`. The lint's code says `warn`. [FACT]** (`bitwarden-logging-macro/README.md`; `support/lints/tracing_instrument/src/lib.rs` line 76). The lint's own comment also describes a crate-level opt-out in `bitwarden-crypto` that is in fact per-function and only under `dangerous-crypto-debug`.

## Not checked

- **No report was downloaded.** Nothing was run. The CSV columns and the menu paths are read from code.
- **The warning in chapter 2 about the console level** is confirmed from the `tracing-subscriber` source, not by a test.
- **The benchmarks were not run.** Their targets are in the bench file; no measured numbers are checked in.
- **The mobile Flight Recorder** lives in the iOS and Android repositories, which were not read. That the mobile apps forward `LogCallback` events to it rests on the SDK's doc comment.
- **The second desktop restart** for the flag (chapter 1) is inferred from how `main.ts` reads the cached config, not observed.
- **The pull request history** was read from GitHub. All were re-read on 13 December 2026.

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |
| `clients` | `707d337e0a` | 11 Dec 2026 |
| `contributing-docs` | `07fbe90` | 11 Dec 2026 |
