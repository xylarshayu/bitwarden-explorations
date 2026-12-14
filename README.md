# bitwarden-explorations

Notes on how Bitwarden's public code fits together, written down so the next newcomer has an easier time.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/page-dark.png">
  <img src="docs/img/page-light.png" alt="One of the rendered architecture pages: a list of chapters down the side, and a figure of the whole system with one step of a walk-through highlighted." width="100%">
</picture>

These are one new joiner's working notes. I am an engineer at Bitwarden, starting December 2026, and this is my own notebook. It is unofficial, it is not Bitwarden's documentation, and the company has not endorsed it. It can be wrong, and corrections are welcome.

The notes grew out of a few weeks of on-and-off poking around Bitwarden's public repositories, starting in early November 2026. The pages were drafted with AI agents that I run on my own machines at home, out of that exploring. I am still reading through them and correcting as I go. Nothing from inside the company is ever added here: the only sources are public code, public docs and the public pull request history of the same repositories.

## What is here

- **[architecture/](architecture/):** 34 pages and an index on how the system is built, in four parts: the whole, the TypeScript clients, the Rust SDK and the server. Each page answers one question, opens with the short answer and a figure, and links to the code at a pinned commit.
- **[docs/conventions.md](docs/conventions.md):** the written rules of the `clients` repository in one list, each with where it is written and what enforces it.
- **[docs/local-setup.md](docs/local-setup.md):** the web vault built from source and run against the published Bitwarden lite server on a Mac, with what went wrong on the way. The scripts are in [local-setup/](local-setup/).
- **[docs/local-setup-from-zero.md](docs/local-setup-from-zero.md):** the same setup for someone who has never built the clients: every step in order, with what I saw, how long it took and the most likely failure. It adds the CLI, the extension, the desktop app and a locally built SDK.
- **[docs/checks.md](docs/checks.md):** what has been checked on each page, and by whom.
- **[skills/](skills/README.md):** three agent skills for the decisions around the code: taking one change from ticket to merge, reviewing, and planning work that spans many pull requests. They are drawn from a year of public pull request history, counted in aggregate, and each recommendation says how strong its evidence is. [docs/skills.md](docs/skills.md) explains each set and what the evaluations showed.
- **[self-reviews/](self-reviews/):** notes on my own pull requests. None yet, only the template.
- **[tools/](tools/):** the scripts that render the pages, put the rendered pages on a `gh-pages` branch, and count code ownership.

## Reading the pages

**Read them here: [xylarshayu.github.io/bitwarden-explorations](https://xylarshayu.github.io/bitwarden-explorations/).**

The pages are written in markdown and meant to be read rendered: one HTML file each, which works offline and opens straight from disk. On GitHub the sources in [architecture/](architecture/) show the text and the links, and each figure as a block of plain text.

```sh
git clone https://github.com/xylarshayu/bitwarden-explorations
git clone https://github.com/xylarshayu/local-visual-plan
cd bitwarden-explorations
node tools/build.mjs
open site/index.html
```

The second clone is the renderer. The build looks for it next to this repository, or at the path in `RENDERER`. It needs Node and nothing else: there is no `npm install`.

Measured on an Apple silicon Mac (macOS 26.7.3) with Node 24.22:

- **Build:** all 35 pages in about 2 seconds from a fresh clone, 50 MB in `site/`.
- **Page size:** 0.3 MB to 3.8 MB. The large ones have a diagram library inside the file.
- **Network:** none. The build fails if a rendered page has a tag that loads anything from a web address. Every page was also opened from disk and from a local static server in headless Chromium, and none requested anything beyond itself.

Each rendered page has previous and next links and a "mark as read" button. The ticks are kept in the browser's local storage and sent nowhere.

Not checked yet:

- [ ] the build on Linux and on Windows
- [ ] the pages and the read ticks in Firefox and Safari
- [x] a hosted copy of `site/`: five pages loaded from the address above on 13 Dec 2026, not clicked through in a browser yet

## How far to trust this

Every page says under its title which commits it was read at, and one of three things: `read from code, not run`, `checked against a running build`, or `corrected by a maintainer`. Today every architecture page says the first.

The limits:

- **The architecture pages were read, not run.** They are a reading of the source. The only pages backed by a running build are [docs/local-setup.md](docs/local-setup.md) and [docs/local-setup-from-zero.md](docs/local-setup-from-zero.md), and each was one run on one Mac.
- **Agents drafted the pages, and I have not read every one closely yet.** A second agent pass re-read every page against the pinned commits and corrected about one statement in eight. [docs/checks.md](docs/checks.md) has the count for each page and a column for the pages I have read closely myself. That pass shows how much the drafts needed, not how much is left.
- **It is a snapshot.** Everything was read at commits from 11 December 2026. Links are pinned to those commits, so they keep showing what the page saw while `main` moves on.
- **It is a reading from the code alone.** The code shows what is there, not why. Where a page guesses at a reason it says INFERENCE.
- **Coverage is uneven.** It is deepest on the TypeScript clients and the platform layer under them, which is the part I am closest to. Mobile gets one page. Billing, the admin console and Secrets Manager are mentioned only in passing.
- **It does not replace the official docs.** [contributing.bitwarden.com](https://contributing.bitwarden.com) is the source of truth. Where the two disagree, trust the docs and the code.

## Adding to it

[CONTRIBUTING.md](CONTRIBUTING.md) has the rules. The short version: public sources only, no names, and links to code pinned to a commit.

## Licence

- **Text and figures:** [CC BY 4.0](LICENSE).
- **Scripts in `tools/` and `local-setup/`:** [MIT](LICENSE-CODE).
- **Code excerpts quoted from Bitwarden's repositories** stay under the licence of the repository they come from. Each one links to its source.

Bitwarden is a trademark of Bitwarden Inc. This is a personal repository and is not endorsed by Bitwarden.
