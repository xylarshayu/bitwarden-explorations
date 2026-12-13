---
title: 3.1 Reading Rust as a TypeScript person
objective: Enough Rust to read the SDK code shown in this part. Every example is real code from sdk-internal, set next to the TypeScript idea it is closest to. This page teaches reading, not writing.
repo: SDK https://github.com/bitwarden/sdk-internal/blob/3bc96009
status: read from code, not run
---

[← Back to the SDK map](3-0-sdk-map.md)

```callout tone=info title="The short version"
- **Most Rust in the SDK reads like strict TypeScript with different punctuation.** Types come after the name, as in TypeScript. Functions are `fn`. Objects are `struct`. Interfaces are `trait`.
- **Three ideas have no TypeScript twin, and they explain most of the odd symbols.** Ownership (the `&` and `.clone()` you see everywhere), errors as return values (`Result` and `?`), and code that writes code (lines starting `#[`, and names ending in `!`).
- **There is no `null`, no `undefined` and no `throw`.** A value that may be missing is `Option<T>`. A call that may fail returns `Result<T, E>`.
- **You can skip some things when reading.** Lifetimes (`'a`), most generic bounds (`where T: ...`), and `Send + Sync` matter when writing. When reading for what the code does, pass over them.
```

Everything here is real code from the SDK at the commit in the last chapter. Where an excerpt leaves lines out, it says so.

<!-- chapter: 1. One method, read slowly -->

## Creating a vault item

This is the method the TypeScript apps call to create a vault item (an organization admin creating an organization item goes through `ciphers().admin().create` instead). It is in [`cipher_client/create.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher_client/create.rs#L170-L198).

```figure src=figures/3-1-anatomy.svg title="One Rust method, piece by piece"
The create method of the ciphers client with seven labelled pieces: pub async fn, &self, an argument moved in, the Result return type, the question mark, ok_or turning an Option into a Result, and .await. Lines marked with three dots are left out.
```

- **`pub async fn create(...)`** declares a public async method. `pub` is `export`. Without `pub`, a function is private to its module (usually its file) and the modules inside it.
- **`&self`** is `this`. Rust makes you write it. The `&` makes it a shared borrow: the method cannot reassign the object's fields directly. It can still change state kept behind a lock or cell (`Mutex`, `RwLock`, `OnceLock`), which is how the SDK's `&self` methods update the client. `&mut self` is an exclusive borrow, which may change the fields.
- **`request: CipherCreateRequest`** has no `&`, so the method takes the request for itself. The caller cannot use `request` after the call. Chapter 3 explains.
- **`-> Result<CipherView, CreateCipherError>`** is the return type. The method gives back either a `CipherView` or a `CreateCipherError`. Nothing is thrown.
- **`?`** after a call means: if this returned an error, stop here and return that error from my function. It replaces a `try`/`catch` that rethrows.
- **`.ok_or(NotAuthenticatedError)?`** turns "maybe a user id" into "a user id, or this error", and then `?` returns early if it was the error.
- **`.await`** comes after the call, not before it. `foo().await` is TypeScript's `await foo()`.
- **The last expression is the return value.** There is no `return` and no semicolon on the final `create_cipher(...).await`. A line without a trailing semicolon at the end of a block is what the block evaluates to.

<!-- chapter: 2. The cheat sheet -->

## TypeScript on the left, Rust on the right

| TypeScript | Rust | Note |
|---|---|---|
| `const x = 1` | `let x = 1;` | Values cannot be changed unless declared `let mut x`. |
| `function f(a: string): number` | `fn f(a: String) -> u32` | Return type after `->`. |
| `export` | `pub` | `pub(crate)` means visible inside this crate only. A crate is Rust's unit of compilation. Each `Cargo.toml` describes a package, which here is usually one library crate. |
| `interface Foo { name: string }` | `struct Foo { name: String }` | A struct is data only. Methods go in a separate `impl Foo { ... }` block. |
| `class Foo implements Bar` | `impl Bar for Foo { ... }` | `Bar` is a `trait`. Implementations are written apart from the struct. |
| `type A = { kind: "x" } \| { kind: "y", n: number }` | `enum A { X, Y { n: i32 } }` | A Rust enum is a discriminated union. Each variant can carry data. |
| `switch (a.kind)` | `match a { A::X => ..., A::Y { n } => ... }` | The compiler rejects a `match` that misses a variant. |
| `T \| undefined` | `Option<T>` | `Some(value)` or `None`. |
| `throw` / `try` / `catch` | `Result<T, E>` and `?` | `Ok(value)` or `Err(error)`. |
| `Promise<T>` | a future; `async fn` returns one | Nothing runs until it is awaited or handed to a runtime. |
| `T[]` | `Vec<T>` | `&[T]` is a borrowed view of one. |
| `Map<K, V>` | `HashMap<K, V>` | |
| `string` | `String`, `&str` | `String` owns its text. `&str` borrows text owned elsewhere. |
| `number` | `u8`, `i32`, `u64`, `usize`, `f64` | `u` is unsigned, `i` is signed, `f` is floating point, the number is the bit width. `usize` is as wide as a pointer. |
| `foo.bar()` on an instance | `foo.bar()` | Same. |
| `Foo.create()` static | `Foo::create()` | `::` is for things on a type or module, `.` for things on a value. |
| `import { A } from "./b"` | `use crate::b::A;` | `crate` is this crate's root. `super` is the parent module. |
| `/** doc */` | `/// doc` | `//!` documents the enclosing module, or the whole crate when it is in `lib.rs`. |
| `new Foo(...)` | `Foo::new(...)` or `Foo { field: value }` | `new` is an ordinary function by convention, not a keyword. |
| `this` | `self` | `Self` with a capital is the type itself. |

<!-- chapter: 3. Who owns a value -->

## Move, borrow, share

TypeScript has a garbage collector, so any number of variables can point at one object. Rust has no garbage collector. Each value has exactly one owner, and the value is freed when its owner goes away. The punctuation says which of three things is happening.

```figure src=figures/3-1-ownership.svg title="Three ways to hand a value to a function"
Three panels. Move: the value leaves the caller and sits in the callee. Borrow: the value stays with the caller and the callee holds a reference. Share: caller and callee each hold a counted pointer to one value.
```

- **Move: `fn f(x: Thing)`.** The function becomes the owner. The compiler stops the caller from touching the value again. Single ownership makes it clear when a secret is wiped: the key types in the crypto crate derive `ZeroizeOnDrop`, so the owner wipes the bytes when it is dropped. A move can still leave a stale copy of the bytes behind, so the crypto crate keeps key bytes in `Pin<Box<...>>` on the heap, where they do not move (its `lib.rs` documents this as "Pinned heap data").
- **Borrow: `fn f(x: &Thing)`.** The function gets a temporary reference. `&` is a shared borrow: read-only, except for state behind a lock or cell. `&mut` is read and write, and while a `&mut` is in use, no other reference to the value, `&` or `&mut`, may be used.
- **Share: `Arc<Thing>`.** `Arc` is a reference-counted pointer that is safe across threads. Calling `.clone()` on an `Arc` copies the pointer and adds one to the count. It does not copy the data.
- **What `.clone()` costs depends on the type.** When you see `.clone()`, check the type. On an `Arc`, or on a struct that holds only `Arc`s (such as `Client`), it copies pointers. On a `Vec` or a `String` it copies every element.

**The SDK's `Client` is the main example of sharing.** The whole struct is one `Arc`:

```code lang=rust file=crates/bitwarden-core/src/client/client.rs
@note line=2: Ask the compiler to write `.clone()` for this struct. Here that clones the one `Arc` inside.
@note line=9: The only field. Everything the client knows lives in `InternalClient`, behind a shared pointer.
/// The main struct to interact with the Bitwarden SDK.
#[derive(Clone)]
pub struct Client {
    // Important: The [`Client`] struct requires its `Clone` implementation to return an owned
    // reference to the same instance. This is required to properly use the FFI API, where we can't
    // just use normal Rust references effectively. For this to happen, any mutable state needs
    // to be behind an Arc, ideally as part of the existing [`InternalClient`] struct.
    #[doc(hidden)]
    pub internal: Arc<InternalClient>,
}
```

So `client.clone()` gives a second handle to the same client. That is why sub-clients (the smaller objects that `client.vault()`, `client.auth()` and the like hand out) can each hold "a client" without there being more than one. Source: [`client/client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-core/src/client/client.rs#L12-L21).

**Lifetimes.** Sometimes a type has a tick mark in it, as in `KeyStoreContext<'a, Ids>`. The `'a` is a lifetime: a name for how long a borrow is valid. When reading, treat it as "this object borrows from something and cannot outlive it" and move on.

<!-- chapter: 4. No null, no exceptions -->

## Option and Result

- **`Option<T>` is `T | undefined` that you are forced to check.** `Some(x)` holds a value, `None` does not. You cannot use the inside without saying what happens for `None`.
- **`Result<T, E>` is a return value that is either `Ok(value)` or `Err(error)`.** The error type is part of the signature, so you can see what a function can fail with.
- **`?` passes the failure up.** On `None` or `Err`, the function returns right there.
- **`.unwrap()` and `.expect("...")` crash on failure.** A crash in Rust is called a panic. The WASM build script compiles with `panic_abort` ([`build.sh`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-wasm-internal/build.sh#L81)), so a panic there cannot be caught inside Rust. INFERENCE: it surfaces in JavaScript as a WebAssembly trap (a `RuntimeError`), after which the module's state cannot be trusted, so in non-test code these are worth a second look.
- **`if let Some(s) = settings { ... }`** runs the block only when there is a value, and names it `s`.

## How errors are declared

Each fallible operation has an enum that lists its failure cases. This one belongs to the method in chapter 1:

```code lang=rust file=crates/bitwarden-vault/src/cipher/cipher_client/create.rs
@note line=1: A Bitwarden macro. It makes the error cross into TypeScript as a JS Error whose `variant` names the case.
@note line=2: `Error` here comes from the `thiserror` library. It writes the standard error plumbing.
@note line=5: `#[from]` lets `?` convert a `CryptoError` into this enum automatically. That is how one `?` works across error types.
#[bitwarden_error(flat)]
#[derive(Debug, Error)]
pub enum CreateCipherError {
    #[error(transparent)]
    Crypto(#[from] CryptoError),
    #[error(transparent)]
    Api(#[from] ApiError),
    #[error(transparent)]
    VaultParse(#[from] VaultParseError),
    #[error(transparent)]
    MissingField(#[from] MissingFieldError),
    #[error(transparent)]
    NotAuthenticated(#[from] NotAuthenticatedError),
    #[error(transparent)]
    Repository(#[from] RepositoryError),
}
```

Source: [`cipher_client/create.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/cipher/cipher_client/create.rs#L22-L37).

<!-- chapter: 5. Structs, enums and traits -->

## A struct is data

```code lang=rust file=crates/bitwarden-vault/src/folder/folder_models.rs
@note line=1: Write conversion to and from JSON and other formats, a debug printer and equality for me.
@note line=2: Use camelCase names in JSON, so `revision_date` becomes `revisionDate`.
@note line=3: Only when building for mobile: also make this a UniFFI record (UniFFI is the tool that generates the Swift and Kotlin side).
@note line=4: Only when building for WASM: also make this a TypeScript type.
#[derive(Serialize, Deserialize, Debug, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[cfg_attr(feature = "uniffi", derive(uniffi::Record))]
#[bitwarden_ffi::wasm_record]
pub struct FolderView {
    pub id: Option<FolderId>,
    pub name: String,
    pub revision_date: DateTime<Utc>,
}
```

Source: [`folder/folder_models.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/folder/folder_models.rs#L32-L40). This one struct is the folder type in Rust, in TypeScript and in Swift and Kotlin.

## An enum is a tagged union

The IPC crate (messaging between the apps' processes) has an `Endpoint` that says where a message is going. Some variants carry data and some do not. (Doc comments and attributes are removed from this excerpt.)

```code lang=rust file=crates/bitwarden-ipc/src/endpoint.rs
pub enum Endpoint {
    Web { tab_id: i32, document_id: String },
    BrowserForeground { id: i32 },
    BrowserBackground { id: HostId },
    Cli { id: HostId },
    DesktopRenderer,
    DesktopMain,
}
```

And `match` takes one apart. This converts a message's source into an endpoint that can be replied to:

```code lang=rust file=crates/bitwarden-ipc/src/endpoint.rs
@note line=4: Pull out two fields and ignore the rest (`..`).
@note line=3: Every variant must be handled. Add a variant to `Source` and this stops compiling until it has a line here.
impl From<Source> for Endpoint {
    fn from(source: Source) -> Self {
        match source {
            Source::Web {
                tab_id,
                document_id,
                ..
            } => Endpoint::Web {
                tab_id,
                document_id,
            },
            Source::BrowserForeground { id } => Endpoint::BrowserForeground { id },
            Source::BrowserBackground { id } => Endpoint::BrowserBackground { id },
            Source::Cli { id } => Endpoint::Cli { id },
            Source::DesktopRenderer => Endpoint::DesktopRenderer,
            Source::DesktopMain => Endpoint::DesktopMain,
        }
    }
}
```

Source: [`src/endpoint.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-ipc/src/endpoint.rs#L111-L129).

## A trait is an interface that can be added from outside

In TypeScript a class lists the interfaces it implements. In Rust you can write `impl SomeTrait for SomeType` in a different place from the type, even in another crate, as long as your crate defines either the trait or the type. The vault crate defines `VaultClientExt` itself, so it can implement it for core's `Client`. The SDK uses this to let each feature crate add its own method to the shared `Client`:

```code lang=rust file=crates/bitwarden-vault/src/vault_client.rs
@note line=1: Declare an interface with one method.
@note line=5: Implement it for `Client`, a type that lives in a different crate, bitwarden-core.
@note line=7: `self.clone()` is cheap: it copies the Arc, as chapter 3 showed.
pub trait VaultClientExt {
    fn vault(&self) -> VaultClient;
}

impl VaultClientExt for Client {
    fn vault(&self) -> VaultClient {
        VaultClient::new(self.clone())
    }
}
```

Source: [`src/vault_client.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/src/vault_client.rs#L68-L76). This is called an extension trait. After `use bitwarden_vault::VaultClientExt;`, every `Client` has a `.vault()` method. The core crate does not know the vault crate exists.

**Two more spellings you will meet**

- **`dyn Trait`**, as in `Arc<dyn Repository<Cipher>>`, means "some object that implements this trait, chosen at run time". It is the closest thing to holding a value by its TypeScript interface.
- **`impl Trait`** in a signature, or `<T: Trait>`, means "any one type that implements this trait, fixed at compile time". Read both as "something that can do Trait".

<!-- chapter: 6. Lines that start with #[ -->

## Attributes and macros

A line starting `#[` is an attribute. It attaches an instruction to the item below it. A name ending in `!` is a macro call. Both are handled at compile time. Some generate code (`derive`, Bitwarden's own macros), some switch code on or off (`cfg`), some only change warnings (`allow`). They look like decorators, but the attribute itself does its work while compiling; only the code it generates runs.

| You see | It means |
|---|---|
| `#[derive(Clone, Debug)]` | Write the standard implementation of these traits for this type. |
| `#[derive(Serialize, Deserialize)]` | Write conversion to and from JSON and other formats (the `serde` library). |
| `#[cfg(feature = "wasm")]` | Compile the next item only when the `wasm` feature is on. Like an `#ifdef`. |
| `#[cfg_attr(feature = "uniffi", derive(uniffi::Record))]` | Apply the inner attribute only when the feature is on. |
| `#[cfg(test)]` | Compile only when running tests. |
| `#[bitwarden_ffi::wasm_object]`, `#[bitwarden_ffi::wasm_record]`, `#[bitwarden_ffi::wasm_export]` | Bitwarden's own macros. They expose a type or its methods to TypeScript. Page 3.2 covers them. |
| `#[bitwarden_error(flat)]` | Make this error enum cross into TypeScript and mobile. |
| `#[derive(FromClient)]` | Bitwarden's macro. It writes the code that fills a sub-client's fields from the `Client`. |
| `#[deprecated(note = "...")]`, `#[allow(missing_docs)]` | Compiler warnings: raise one, or silence one. |
| `vec![1, 2, 3]`, `format!("{x}")`, `todo!()` | Standard macros: build a list, build a string, crash with "not written yet". |
| `key_slot_ids! { ... }`, `register_repository_item!(...)` | Bitwarden macros that declare key slots and stored types. Pages 3.3 and 3.4. |

**A feature is a compile-time switch.** Each crate's `Cargo.toml` lists its features. Two features show up across the SDK: `wasm` (in 42 of the 66 crates under `crates/`) and `uniffi` (in 26 of them). The same source file builds for the browser with one and for mobile with the other. Example: [`bitwarden-vault/Cargo.toml`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-vault/Cargo.toml).

<!-- chapter: 7. Files, modules and tests -->

## How a crate is laid out

```filetree
. crates/bitwarden-vault/
.   Cargo.toml -- name, dependencies, features; the crate's package.json
.   src/
.     lib.rs -- the root; lists the modules and what is public; the crate's index.ts
.     vault_client.rs -- one module per file
.     folder/ -- a module with sub-modules
.       mod.rs -- the folder module's own index
.       folder_client.rs
.       folder_models.rs
```

- **`mod folder;` declares that a module exists.** Rust does not find files by itself. A file is part of the crate only if some parent says `mod name;`.
- **`pub use folder::*;` re-exports.** It is `export * from "./folder"`.
- **Some crates also have a `tests/` folder next to `src/`.** Those are integration tests, which can only use the crate's public items. `bitwarden-vault` has none.
- **Unit tests live in the same file as the code.** Look at the bottom of a file for this shape:

```code lang=rust file=crates/bitwarden-encoding/src/b64.rs
@note line=1: This module exists only in test builds.
@note line=3: Bring everything from the parent module (the rest of this file) into scope, private items included.
@note line=5: Marks a test function. `#[tokio::test]` is the async version.
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_b64_from_vec() {
        let data = vec![72, 101, 108, 108, 111];
        let b64 = B64::from(data.clone());
        assert_eq!(Vec::<u8>::from(b64), data);
    }
}
```

Source: [`src/b64.rs`](https://github.com/bitwarden/sdk-internal/blob/3bc96009/crates/bitwarden-encoding/src/b64.rs#L123-L132) (the file's other tests are left out).

<!-- chapter: 8. Async and threads -->

## What to know

- **`async fn` and `.await` work as in TypeScript, with one difference.** A Rust future does nothing until something awaits it or hands it to a runtime. There is no built-in event loop.
- **The runtime differs by target.** On mobile the SDK uses the `tokio` library with real threads. Async tests also run on `tokio`. In the browser, WASM has one thread and futures run on the JavaScript event loop.
- **`Send` and `Sync` are markers for thread safety.** `Send` means a value may move to another thread. `Sync` means it may be shared between threads. They appear in bounds like `T: Send + Sync`. JavaScript objects are neither, which causes most of the special handling on page 3.2.
- **`Mutex<T>` and `RwLock<T>` guard shared data.** To change something inside an `Arc`, the code usually locks it first: `.lock()`, `.read()` or `.write()`. A `OnceLock` (as for the client's user id) is set once and needs no lock to read.

## A reading order for a Rust file

1. Read the `use` lines to see which crates it talks to.
2. Find the `pub struct` or `pub enum`. That is the data.
3. Find the `impl` blocks. Those are the methods. An `impl Trait for Type` block is an interface being implemented.
4. Skip attributes on the first pass, then come back to `#[cfg(...)]` and the `wasm` and `uniffi` ones to see which platform a piece is for.
5. Scroll to `mod tests` at the bottom for examples of how the code is meant to be called.

<!-- chapter: 9. Sources -->

## Commits read

| Repository | Commit | Date |
|---|---|---|
| `sdk-internal` | `3bc96009` | 11 Dec 2026 |

Every excerpt was copied from that commit. A second agent pass, with the source open, re-checked the claims against the code at that commit. No app was built or started. The general statements about Rust on this page are standard language facts, not Bitwarden specifics.

**Going further.** The contributing docs link an internal list of Rust learning resources from [`sdk/index.md`](https://github.com/bitwarden/contributing-docs/blob/07fbe90/docs/architecture/sdk/index.md). The public book *The Rust Programming Language* covers chapters 3 to 5 of this page in depth (its chapters 4, 5, 6, 9 and 10).
