# Security classes for review in a password manager

**Status: read from code, not run.** Public pull request history from 14 December 2025 to 14 December 2026, with the repositories read at clients `707d337e0a`, server `98d3ed2bdc`, sdk-internal `3bc960095e`, contributing-docs `07fbe909cc`. `evidence.md` has the links and the method.

Seventeen classes of security-relevant finding, built from what reviewers and the review bot raised in public review over the year: 14,370 comments by people and 5,181 by the bot were screened by keyword, 1,020 were read, and 309 findings in 213 pull requests were classified by one reader. Counts below are pull requests where the class was raised, by people and by the bot.

No pull request numbers are given on this page. The patterns are described so they can be recognised, not traced.

Bitwarden's own rules already state the absolute ones: no new encryption logic in the clients, never send unencrypted vault data to the API, never log decrypted data, keys or personal data (the `clients` agent file, and the security definitions in the contributing docs). This page is about what review found beyond those.

## How to use it

For each changed area, ask the class question. A "yes" or "not sure" is a blocking question to the author, not a verdict. The author's reasoned answer is a fine outcome: 48 bot findings in 31 pull requests were declined with a reason, and 27 of those merged with approval.

## The eight large classes

### Authorization (people 20, bot 22)

- **Ask:** Is the permission check enforced on the server, at the command or handler layer? Does it cover every route to the same data?
- **Seen in review:** a policy enforced in the UI and not on the server path the CLI uses; a state check that proved the state was issued but not that the same user finished the flow; a member able to act on someone with a higher role; an admin route that bypassed a deletion policy; a bulk delete that reached other users' data; a test-only path that accepted a blank credential.
- **Who catches what:** people ask where the check lives; the bot finds paths that skip it. Mostly server.
- **House fix:** move the guard to the server-side handler; enforce in one place every route goes through.

### Keys (people 19, bot 23)

- **Ask:** Where does key material go, who can receive it, how long does it live in memory, and what clears it on lock, logout and account switch? Does rotation replace everything that the old key protected?
- **Seen in review:** key material synced to every registered endpoint instead of the matching one; decrypted items cached and never cleared on lock; data encrypted under one kind of key passed to an API meant for another through a type cast; a path that could replace an existing key pair; zeroing of memory removed from a crate; an outer key rotated without the inner one.
- **Who catches what:** the bot is good at lifetimes (zeroing, caches). People raise rotation and replacement semantics. The class with the most blocking findings (13 pull requests).
- **House fix:** typed keys, clearing tied to lock and logout, and `@bitwarden/team-key-management-dev` as a reviewer.

### Trust (people 17, bot 15)

- **Ask:** What value or peer is trusted here without validation, and who controls it? Public keys from the server, ids from the caller, lengths and counts from the wire, names that become paths.
- **Seen in review:** a suffix match on a domain that a look-alike domain passes; a null that skipped validation; a public key fetched from the server and used without verification; a caller-supplied id trusted by a guard; an item name used as a path in an archive; a proxy that failed open on malformed input.
- **Note:** the class with the most bot false alarms among the large ones, usually for inputs already generated or validated elsewhere. Ask the author where validation happens before insisting.

### Cryptography (people 14, bot 11)

- **Ask:** Is any cryptographic construction new or changed, and is it in the SDK? With the server as the adversary, does this give it a chosen-plaintext lever, a downgrade, or a way to swap one format for a weaker one?
- **Seen in review:** encrypting a value the server chooses; an unauthenticated header that broke a binding guarantee; a partial-decryption path weaker than the main format; a general-purpose big-number library used for cryptography; nonce reuse under concurrent sends; an old signature hash still accepted.
- **Who catches what:** people raise design-level issues under a server-as-adversary model. The bot raises primitive-level ones (nonces, constant time, random source), which often get no reply.
- **House fix:** the construction goes to the SDK and its owners review it.

### Logging (people 9, bot 9)

- **Ask:** Can a secret, key, token, full URL or personal data reach a log line, a trace, an error message or a debug representation?
- **Seen in review:** a key carried as a plain string that any logger could print; request headers traced with credentials in them; masking that left the first and last characters; a full URL logged where the hostname would do; a failed token response body reaching CI logs.
- **House fix:** in the SDK, make the type safe to log (a wrapper whose debug output redacts) instead of relying on nobody logging it.

### Supply chain (people 7, bot 8)

- **Ask:** New dependency, new or changed workflow, changed pin, changed audit threshold, changed agent or tool allow-list? Who has signed off?
- **Seen in review:** crates that handle private keys pinned to a fork; a workflow reachable from a fork's pull request with elevated context; a workflow input interpolated into a shell; an audit level raised so that lower severities stop showing; an allow-list that granted arbitrary execution through package install.
- **Note:** least often fixed inside the pull request (2 of 15). The usual route is a separate approval step. As a reviewer, hold approval until that step is recorded in the thread.

### Session (people 4, bot 9)

- **Ask:** Do lock, password reprompt, user verification and account switch still gate this action? Is state keyed to the right account at the time of use? Does a gate fail closed?
- **Seen in review:** a cache not cleared on account switch that replayed the other account's state; a user id captured once and used after a switch; an action that skipped reprompt; unlock side effects that ran before a trust choice was recorded; a new unlock path that skipped a step the others have.
- **Note:** the bot raises these about twice as often as people, and most of its findings here ended without a visible reply. A person confirming or dismissing them is the missing step.

### Compatibility (people 5, bot 1)

- **Ask:** After this change, does an older client, an older server or data already stored lose a protection, or fail open?
- **Seen in review:** older clients omitting a new field and thereby losing a protection; a renamed persisted field that reads as false on existing installs so a check passes; a second rotation that strands devices holding an older key; a conversion to a format older clients cannot read.
- **Note:** the only class fixed every time it was raised, and almost always raised by a person. It depends on knowing how the product is deployed, so it is the class a reviewer adds most.

## Nine smaller classes

| Class | People / bot | Ask | Seen in review |
| --- | --- | --- | --- |
| Network | 4 / 4 | Can a request be redirected, or a token sent, to a host the user did not choose? Does every path use the configured HTTP client and its TLS checks? | A request guard bypassed by following redirects; a code path that skipped the configured client; a server-supplied redirect host followed |
| Autofill and page injection | 3 / 5 | Could a page learn or receive something it should not? Is matching on the full URL? Are hidden fields left alone? | A phishing check on hostname instead of full URL; secret material shown in a page-injected menu; a prefix match that injected scripts into unintended hosts |
| Enumeration | 4 / 3 | Does a status code, error text, timing or ordering of checks reveal whether an account, domain or credential exists? | A feature that would let a compromised site enumerate stored credentials (declined for that reason); two checks reordered into an oracle |
| Privacy and zero knowledge | 2 / 5 | Does the server or a third party learn something new about vault contents or usage? | A proxy change that gave the server an oracle; response padding dropped; a third-party request from the vault origin; recipients shown to each other |
| Local exposure | 1 / 5 | Does a secret reach the clipboard history, disk, the screen, or an error detail? | A clipboard flag dropped; an imported secret shown in clear. The noisiest class: half of the bot's findings were declined |
| Rendering and injection | 2 / 4 | Does untrusted text reach HTML, a CSV cell, or a SQL identifier? | Formula injection in an export; markup passed to `innerHTML`; a sanitizer whose tests missed guarded characters |
| Flags and defaults | 2 / 3 | With the flag off or the setting absent, is the protected state the default? | A gated product reachable with the flag off; a validator that returned true for a missing user; a dev-only capability reachable in release builds |
| Audit events | 3 / 2 | Is the event logged on the server, for the right actor, even if later steps fail? | Events logged from the client, which a client can block; an event lost when cleanup threw; the actor in the wrong field |
| Native and inter-process | 2 / 1 | Does a guarantee rest on something the operating system does not guarantee? Are lengths from a socket bounded? | A check on an application name string; unbounded allocation from a length prefix |

## People and the bot find different things

| | People | Bot |
| --- | --- | --- |
| Findings that ended in a fix | 41% | 22% |
| Findings with no visible response | 13% | 47% |
| Pull requests where both raised the same class | 6 | 6 |

- **People and the bot rarely overlap,** so neither replaces the other.
- **The bot's severity label is not a guide.** Of 25 findings it marked critical, 12 were declined with a reason and 2 were fixed. Its "important" findings were the ones most often fixed.
- **A reply from a person is what turns a bot finding into a decision.** One unanswered bot finding about a request guard was followed by a revert the next day.

## What review did not catch

- **72 pull requests in the year were security fixes** to already merged code. In 20, an earlier pull request on the same files had a security finding in review. In none did that earlier review name the defect later fixed.
- **Sensitive paths do not get more reviewers** once the number of owning teams is matched. They get more discussion: 0.4 more threads on average, most on stored procedures (2.8 more), cryptography (1.1) and key management (0.6).
- **Half of the findings were outside the sensitive paths.**

INFERENCE: review here is good at the defect in front of it and, like review anywhere, weak at the defect next to it. The questions above are phrased to make a reviewer look at the neighbouring path: the other route, the other client, the older version, the off state.
