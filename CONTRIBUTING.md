# What goes into this repository

These rules apply to everything added here, by me or by any agent I run.

## Sources

- **Only public sources.** That means Bitwarden's public repositories on GitHub, the public contributing docs at [contributing.bitwarden.com](https://contributing.bitwarden.com), and the public help pages at [bitwarden.com/help](https://bitwarden.com/help).
- **Nothing from inside the company.** Nothing from chat, internal wikis, tickets, private repositories, meetings or conversations goes in, even reworded. If a fact can only be supported from an internal source, it stays out.
- **Agents read public sources only.** Any agent that works on this repository runs on my own machines and reads only what is listed above.

## People

- **No names.** Pages describe the code and the written conventions, not the people who wrote them. A name appears only as the author of a public commit or pull request, and only where a link needs it.
- **Teams by their public handle.** Where ownership matters, a page uses the team handle from the repository's `CODEOWNERS` file.

## Pull request history

The skills in `skills/` use the public pull request history of Bitwarden's repositories. The same rules hold there, with four more:

- **Counts are aggregate.** A number describes a set of pull requests, never a person or a team's standing.
- **A pull request number appears only as an example of a pattern done well.** No negative statement is attached to a pull request.
- **Nothing ranks people or teams.**
- **Raw data stays out.** Responses from GitHub's API carry names, so they are not kept in this repository. Each skill says how its numbers were counted.

## Every page

- **Says what it was read at.** Each page carries the commits it was read at, and links to code are pinned to those commits, never to a branch.
- **Says how far it was checked.** Each page carries exactly one status:
  - `read from code, not run`
  - `checked against a running build`
  - `corrected by a maintainer`
- **Marks guesses.** A statement that is not directly visible in the code or the docs is labelled INFERENCE, or left out.
- **Quotes little.** Code excerpts are short, link to their source, and never come from a `bitwarden_license/` folder.

`node tools/build.mjs` checks the parts of this that a script can check: the status, pinned links, links between pages, and paths from the machine it was built on.

Two files in `architecture/` are written by the build: `0-start-here.md` comes from `_hub.tpl.md`, and `README.md` from the list of pages. Changes go in the template or the script.

## Corrections

If something here is wrong, an issue or a pull request is welcome. A link to the code or doc that shows the right answer is the most useful thing to include.
