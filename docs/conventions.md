# Conventions you can read off the public code

**Status: read from code, not run.** Unofficial notes, not Bitwarden's documentation. Read at [clients 707d337e0a](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84) and [contributing-docs 07fbe909cc](https://github.com/bitwarden/contributing-docs/tree/07fbe909cc3eca56573c95704ed74e55364cd3e3), both from 11 December 2026.

Most of what a newcomer needs to know about how the TypeScript clients are written is already public. It is spread over four places: the contributing docs, the architecture decision records (ADRs) inside them, the lint configuration, and a set of rules files in the `clients` repository written for AI coding agents, which read well for people too. This page gathers the rules in one list and says, for each one, where it is written and what enforces it.

Three things to know before reading:

- **A rule is listed only if a public file states it.** Each one links to that file. Nothing here comes from watching how anyone works.
- **Written and enforced are different columns.** Several rules are written down with no lint rule behind them. The page says which.
- **Counts are a snapshot.** They come from `rg` over the `clients` checkout at the commit above. Each count says whether `*.spec.ts` (test) and `*.stories.ts` (story) files are in or out.

## Where code goes

| Convention | Written in | Enforced by |
| --- | --- | --- |
| Code in `libs/common` uses no Angular APIs. Interfaces are abstract classes, and the CLI wires its dependencies by hand. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L29), [dependency injection doc](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/clients/dependency-injection.md#L14-L30) | `import/no-restricted-paths`, error: one zone blocks imports into `libs/common` from `node_modules/@angular*` and `libs/angular` ([config](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L173-L207)). No file under `libs/common/src` mentions `@angular`. |
| `libs/common` does not import a listed set of `@bitwarden/*` libraries, including `@bitwarden/angular`. | [`eslint.config.mjs`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L27-L42) | `no-restricted-imports`, error, applied to `libs/common/src` [here](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L579-L586). The config describes these lists as temporary. |
| New code goes as deep and narrow as it can, and moves to a shared library only when a second client needs it. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L33) | Review only. |
| No relative imports from one library into another. | [TypeScript style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/typescript.md#L19-L29) | `no-restricted-imports`, error, through a shared pattern with the message "Prevent relative imports across libs" ([config](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L945-L971)). |

Nx project files carry `scope:` and `type:` tags, for example [`libs/state/project.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/state/project.json#L6). No lint rule reads them at this commit: a search of the checkout for `enforce-module-boundaries` and `depConstraints` finds nothing.

## Angular

| Convention | Written in | Enforced by |
| --- | --- | --- |
| Prefer composition over inheritance. Keep components thin and put shared logic in services. | [ADR 0009](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0009-angular-composition-over-inheritance.md#L22-L28), [Angular style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L137-L152) | Review only. |
| Signals in components and presentational services, RxJS everywhere else, bridged with `toSignal()` and `toObservable()`. | [ADR 0029](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0029-angular-signals.md#L21-L37), [Angular style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L212-L214) | [`@angular-eslint/prefer-signals`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L128), error. |
| Prefer `computed()` to a function called from the template. | [`.claude/rules/angular-components.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/angular-components.md#L36) | Review only. |
| Components use OnPush change detection. | [Angular style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L19-L20) | [`prefer-on-push-component-change-detection`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L126), error. |
| In OnPush components, class properties are `readonly` and mutable state lives in signals. | [the rule's own message](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/eslint/components/enforce-readonly-angular-properties.mjs#L10-L12) | A local lint rule, error, enabled for `*.component.ts`, `*.directive.ts` and `*.service.ts` files [with `onlyOnPush: true`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L232-L237). That option limits it to `@Component` classes that set OnPush ([rule](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/eslint/components/enforce-readonly-angular-properties.mjs#L95-L101)). |
| Avoid explicit subscriptions and prefer the `async` pipe. Any explicit subscription is piped through `takeUntilDestroyed`. | [Angular style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L268-L272), [same page](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L312-L317) | [`rxjs-angular/prefer-takeuntil`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L111) with `takeUntilDestroyed` as an alias, error. |
| Members used only by the template are `protected`. | [`.claude/rules/angular-components.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/angular-components.md#L130) | Review only. |
| Prefer `[class.x]` and `[style.x]` to `ngClass` and `ngStyle`. | [same file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/angular-components.md#L104) | Review only. |
| Inputs and buttons get a descriptive id for QA automation. | [same file](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/angular-components.md#L112-L114) | Review only. |

Where the migration stands at this commit:

- **Signal inputs:** in `.ts` files other than tests and stories, 332 files declare an input with `= input(` or `= input.required(`, and 116 still use `@Input()`. There are 368 `prefer-signals` suppression comments in 143 files, tests included (353 in 134 files without tests and stories).
- **OnPush:** in `.ts` files other than tests and stories, 562 of 969 `@Component` decorators set `ChangeDetectionStrategy.OnPush`, and there are 407 suppression comments for `prefer-on-push-component-change-detection`.
- **zone.js:** still imported by the web vault ([`polyfills.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/web/src/polyfills.ts#L3)) and the extension popup ([`polyfills.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/src/popup/polyfills.ts#L3)). ADR 0029 lists [a clear path to removing it](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0029-angular-signals.md#L58) as a benefit.

## TypeScript

| Convention | Written in | Enforced by |
| --- | --- | --- |
| No new enums. Use a const object and a type of the same name. | [ADR 0025](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0025-ts-deprecate-enums.md#L76-L84), [TypeScript style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/typescript.md#L55-L63) | [A local lint rule](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/eslint/platform/no-enums.mjs#L1), [error](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L134). ADR 0025 describes the lint as a warning; the config sets it to error. |
| Boolean names avoid prefixes such as `is` or `has`, unless the name is unclear without one. | [TypeScript style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/typescript.md#L16-L17) | Review only. |
| File suffixes carry meaning: `.view` is a decrypted model, `.data` is the serialized form, `.request` and `.response` are API models. | [ADR 0012](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0012-angular-filename-convention.md#L42-L46), [Angular style guide](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/code-style/web/angular.md#L106-L110) | Review only. |
| Strict type checking is turned on file by file. | [ADR 0014](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0014-typescript-strict.md#L30-L47) | `"strict": false` in [`tsconfig.base.json`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/tsconfig.base.json#L3) plus [`typescript-strict-plugin`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/tsconfig.base.json#L90-L94), whose CLI runs in `npm run test:types` ([script](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/scripts/test-types.js#L40-L46)). Files not yet converted carry a `// @ts-strict-ignore` comment near the top. |
| An object whose type implements `UsingRequired` is held with the `using` keyword. | [`using-required.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/platform/misc/using-required.ts#L4) | [`required-using`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/eslint/platform/required-using.mjs#L3) and [`no-unawaited-using-return`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/eslint/platform/no-unawaited-using-return.mjs#L3-L4), both error. |
| No code regions. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L13) | Review only. |

At this commit 748 `.ts` files have a `// @ts-strict-ignore` line, tests and stories included (723 without them). 92 comment lines in 81 `.ts` files suppress the `no-enums` rule, none of them in tests or stories.

## Rules with a security reason

| Convention | Written in | Enforced by |
| --- | --- | --- |
| No new encryption logic in this repository. It belongs in the SDK. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L14), [the deprecation note on ADR 0016](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0016-decryption-in-views.md#L14) | Partly: a [restricted import](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L18-L25) on `@bitwarden/legacy-crypto`, error, added by the shared `no-restricted-imports` helper ([config](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L945-L971)). |
| Never log decrypted data, keys or personal data. Never send unencrypted vault data to the API. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L16-L19) | Review only. (`no-console` is set to error, but it does not look at what is logged.) |
| In the browser extension, business logic calls `BrowserApi`, not `chrome.*` or `browser.*` directly. Content scripts and the popup shell are the stated exceptions. | [`apps/browser/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/CLAUDE.md#L3-L11) | Partly: `no-restricted-syntax`, error, flags native `chrome.*.addListener` calls ([selectors](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L977-L993)) in `apps/browser/src` and `libs`, outside background folders, the autofill content-script folders and test files ([applied here](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L286-L303)). |
| Extension background code assumes the service worker can be stopped at any time. | [`apps/browser/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/apps/browser/CLAUDE.md#L20-L22) | Review only. |

## State and feature flags

| Convention | Written in | Enforced by |
| --- | --- | --- |
| Feature flags are short lived and are removed once enabled. | [a comment in `feature-flag.enum.ts`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/common/src/enums/feature-flag.enum.ts#L6), [feature flags doc](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/feature-flags.md#L83-L84), [same doc](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/feature-flags.md#L319-L321) | Review only. |
| State is read for a named user. The "active user" helpers are marked deprecated. | [`libs/state/README.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/state/README.md#L156-L174) | Review only. |

## Interface text, styling and tests

| Convention | Written in | Enforced by |
| --- | --- | --- |
| Every string a user sees is localized. Only the `en` locale is edited by hand, and the key is added to each app that uses it. | [`.claude/rules/i18n.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/i18n.md#L11-L20), [contributing index](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/index.md#L57-L58) | Review only. Other languages come from Crowdin. |
| Tailwind classes carry the `tw-` prefix and use theme tokens, not arbitrary values. | [clients `.claude/CLAUDE.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/CLAUDE.md#L21), [`.claude/rules/tailwind.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/tailwind.md#L12-L18) | The prefix is set in [the base Tailwind config](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/components/tailwind.config.base.js#L31). In HTML under `apps/web`, `apps/browser`, `bit-web`, `bit-pam-components` and `libs`, `tailwindcss/no-custom-classname`, error, flags classes that are neither Tailwind classes nor on a short allow list ([config](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/eslint.config.mjs#L552-L578)). The base config also replaces Tailwind's default colours with theme tokens ([`theme.colors`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/libs/components/tailwind.config.base.js#L35-L36)). No lint rule found for arbitrary values. |
| Tests build mocks with `mock<T>()` from `jest-mock-extended`. | [ADR 0006](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0006-clients-use-jest-mocks.md#L37-L49), [`.claude/rules/testing.md`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules/testing.md#L12) | Review only. |

## How a convention changes

INFERENCE, from ADR 0025 (enums) and ADR 0029 (signals), which both follow the same steps:

1. **An ADR states the decision.** New code must follow it. ADR 0029 adds that existing code will be [migrated gradually](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/architecture/adr/0029-angular-signals.md#L41); ADR 0025 lets existing enums stay.
2. **A lint rule is set to error in the config.** Existing code gets a suppression comment, so the count of suppressions gives a rough size of the work left.
3. **Bulk changes use Angular's own migrations where one exists.** The `clients` repository says so in [its modernization notes](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.claude/skills/angular-modernization/SKILL.md#L18).

The local lint rules live in `libs/eslint`. `CODEOWNERS` assigns [that folder](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/CODEOWNERS#L163-L164) to `@bitwarden/team-platform-dev`, and its `components/` subfolder to `@bitwarden/team-ui-foundation`.

## Contributing from outside

These come from the public contributing docs and apply to community pull requests:

- **Post first for features.** Before writing code for a new feature, or a bug fix with significant UX changes, the docs ask for a post in the matching GitHub Discussions category ([contributing index](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/index.md#L21-L31)).
- **Sign the Contributor Agreement.** A pull request cannot be merged without it ([same page](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/index.md#L43-L47)).
- **Review has stages.** The Product team assesses the change first. Then the engineering team or teams that own the code, found through GitHub code owners, assess it, and an engineer from each team reviews it while the team's QA engineers test it ([community pull request process](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/community-pr-process.md#L18-L64)).
- **No set commit message format.** The docs recommend grouping related changes into one commit, set no standard structure for messages, and encourage keeping them within 50 characters ([pull requests page](https://github.com/bitwarden/contributing-docs/blob/07fbe909cc3eca56573c95704ed74e55364cd3e3/docs/contributing/pull-requests/index.md#L80-L90)).

## Rules files for AI coding agents

The `clients` repository keeps its agent instructions in the open: 11 tracked `CLAUDE.md` files (one in `.claude/`, one for each of the four apps, two in `pam` feature folders and four inside libraries) and 12 files in [`.claude/rules/`](https://github.com/bitwarden/clients/tree/707d337e0ae7b25fe09659743cca01e063790e84/.claude/rules), each scoped by a `paths:` list in its front matter. `CODEOWNERS` assigns [`.claude/`](https://github.com/bitwarden/clients/blob/707d337e0ae7b25fe09659743cca01e063790e84/.github/CODEOWNERS#L316) to `@bitwarden/team-ai-sme` and `@bitwarden/tech-leads`. Many rows above link to these files because they are the shortest statement of a rule that the contributing docs explain at length.

## Not checked

- **Whether CI fails on each lint rule.** The rules are set to error in the config. No lint run was made for this page.
- **Whether review really holds the "review only" rows.** That is not visible in the code.
- **The other repositories.** This page covers `clients` and the contributing docs only. The server and the SDK have their own conventions.
