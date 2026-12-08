# Changelog

## 0.6.0

- Cross-model design guardrails and deterministic design checker (`REKARUPA-FEAT-DESIGN-010`):
  - Added `skills/reka-rupa/scripts/check-design.py` (Python 3 stdlib CLI) for exported JSON design
    documents (FigCraft `.figcraft`/`inspect_document` and generic viewport frames) to flag horizontal
    overflow, child-to-parent clipping, text wider than its container, decorative hero eyebrow pills,
    em-dashes in visible copy, duplicate hero/card photos, placeholder credits, and missing `CREDITS.md`
    `CC BY`/`CC BY-SA` canvas attributions, plus `WARN` for oversized pill radii on multi-word controls.
  - Updated `SKILL.md` (Steps 4–5), `references/hero-review.md` (numbered pre-gate steps and host-agnostic
    separate-agent fresh review / `"Fresh review not done"` fallback), and `references/design-craft.md`
    (anti-slop parity across design-tool and text-spec modes, distinct hero/card photo slots, and verbatim
    `CREDITS.md` canvas credits) within existing strict word budgets.
  - Added `evals/fixtures/design-good/`, `evals/fixtures/design-bad/`, `evals/compliance.json`, and
    `evals/run-compliance.py` (`--validate` offline static suite plus optional live host/model runner).
- `check-skill.py --strict` OK at 12,528 total words (`SKILL.md` 1,670/1,671, `design-craft.md`
  1,029/1,032, `hero-review.md` 302/305; existing budgets kept).

## 0.5.0

- Hero-first gate and fresh-context review (`REKARUPA-FEAT-DESIGN-009`): added `references/hero-review.md`
  (275/305 words) to the `design` load and `Agent` to `allowed-tools`; Step 4 designs and gates only
  the hero first on page-shaped screens/flows before remaining sections, and Step 5 runs a fresh-context
  reviewer receiving only the design or text spec, a short brief/direction block, and the checklist
  (falling back to `"Fresh review not done"` when no separate agent is available).
- Expanded direction presets (`REKARUPA-FEAT-DESIGN-008`): expanded `scripts/directions.json` from 7
  to 18 bilingual EN/ID domain presets and added `--validate-catalog` to `scripts/pick-direction.py`.
- Redesign contract snapshots (`REKARUPA-FEAT-DESIGN-007`): added `--before` and `--kept` to
  `scripts/check-web.py` to capture and verify per-page `href`s, forms/fields, button/interactive
  `id`s, and `h1`/`h2` headings across redesigns.
- Default `CC0`/`PDM` reference photos (`REKARUPA-FEAT-DESIGN-006`): updated `scripts/photos.json`
  (10 categories, 40 entries) and `scripts/fetch-images.py` to default to `CC0`/`PDM` (`UI-CREDIT:
  none`) with `--allow-attribution` opting into commercial `CC BY`/`CC BY-SA`.
- Anti-AI-slop guardrails (`REKARUPA-FEAT-DESIGN-005`): `scripts/check-web.py`,
  `references/design-craft.md`, and `references/copy-and-mock.md` detect decorative hero eyebrow
  pills, pulsing status dots, default purple-to-blue gradients, excessive glassmorphism, em-dashes,
  and AI copy clichés (`web-bad` 32 → 42).
- `check-skill.py --strict` OK at 12,498 total words (`SKILL.md` 1,671/1,671; existing budgets kept).

## 0.4.4

- Curated local photo catalog `scripts/photos.json` (10 categories, 40 verified non-ND Wikimedia Commons
  entries: `workspace`, `coffee`, `architecture`, `nature`, `portrait`, `food`, `product`, `interior`,
  `team`, `abstract`) checked before Openverse fallback; `scripts/fetch-images.py` gains
  `--orientation`, default `ND` licence exclusion, ready-to-use `UI-CREDIT:` output, and
  `--validate-catalog`.
- Deterministic visual direction catalog `scripts/directions.json` (7 presets) and
  `scripts/pick-direction.py` (`--list`, `--query`, `--screen`) for Step 3 dials, composition,
  decoration doses, and anti-patterns while preserving project-token precedence.
- `scripts/check-web.py` gains missing local image path checks, mechanical sloplint (placeholder copy,
  generic/filename `alt` text, decorative emoji/sparkle/robot glyphs), and automatic `CREDITS.md` UI
  attribution verification for `CC BY` / `CC BY-SA` photos (`web-bad` 26 → 32).
- Fixed word budgets kept unchanged (`check-skill.py --strict` OK at 12,170 total words).

## 0.4.3

- Small-model consistency improvements (`REKARUPA-FEAT-DESIGN-002`): moved `smart-interview`
  delegation ahead of inline rounds in `references/interview.md`, required interactive question-tool
  usage with plain-text fallback, added explicit target platform (`web-only`, `mobile-only`,
  `responsive all`) to Screen inventory, split `SKILL.md` Steps 4 and 7 into concise single-action
  bullets, and scoped `scripts/check-reply.py` to `--stack` or automated runs while keeping strict
  word budgets fixed.

## 0.4.2

- New `scripts/fetch-images.py`: fetches free commercial-licence reference photos from Openverse
  without an API key (`--count 3`, `--min-width 800`, `--dry-run`), validates image magic bytes and
  5 MB limit, skips existing files, and writes `CREDITS.md`.
- `references/design-craft.md` (§7) and `SKILL.md` (Steps 3, 4, 6, Output): propose keywords and count
  at the Direction gate (uncounted against `--rounds`), label fetched photos as placeholders, name
  `CREDITS.md`, and remind the user to confirm licences before launch.
- `scripts/check-web.py`: reject remote `http://`/`https://` image URLs in `<img>` `src` and CSS
  `url(...)`; added a remote-image fixture case to `evals/fixtures/web-bad/index.html` (25 → 26).
- Budget raise: `SKILL.md` budget raised from 1,634 to 1,671 words (`check-skill.py --strict` OK).

## 0.4.1

- Fix guided interview delegation in `references/interview.md`: pass the request's `--rounds=<n>`
  budget to `smart-interview`, count the questions it asked toward `--rounds`, and re-ask `assumed`
  entries only within the remaining budget (or stop at the checkpoint).
- Update `README.md` `--load` word counts (`design 6,247 / 6,615`, `code 6,837 / 7,205`) and record
  the 0.4.0 walkthrough covering the `--rounds=4` budget checkpoint and Part 1 execution to
  `Status: DONE`.

## 0.4.0

- New `references/interview.md`: the guided interview before design. It lists the open decisions for a
  screen, a component or a flow, settles them in rounds of at most four questions with the recommended
  answer first, and never records an assumption as the user's answer. Skipped in review mode and for
  `--mode=code` with a source.
- New `--rounds=<n>` flag: the question budget for the whole request, a whole number from 1 to 99, 8 by
  default. Reaching it asks whether to continue instead of assuming the rest.
- Part files now carry `## Key decisions` with `[user | evidence <ref> | assumed]` tags, `Follows:` from
  part 2 on, and a task line with Files, Accept, Verify, Test and an optional BLOCKED_BY. A part states
  what it may not decide alone.
- Step 2b states that the skill runs the plan parts it writes under `.agents/plans/design/`; a plan from
  another planning skill stays with its owner.
- Budget raise: `SKILL.md` was 1,554 words against a 1,385 budget before this work; it is now about
  1,600 against 1,634, and `plan-format.md` is 508 against 517. The raise is deliberate, stated here, not
  hidden.

## 0.3.1

- New "Reply style" block in `SKILL.md`: the reply leads with the answer, with no greeting, announcement or recap; complete short sentences; negations, numbers and units are never shortened; warnings and questions to the user keep full wording. Text saved to files still follows the skill's own file rules.

## 0.3.0

- New `references/micro-interactions.md`: motion tokens with defaults (a project's own tokens win),
  state baseline, patterns for core components, feedback patterns, reduced motion, checklist.
  Loaded in Steps 4 and 6 and in review. `design-craft.md` §9 now points to it.
- `check-web.py` gains motion checks: `transition: all` / `transition-all`, a transition on a layout
  property (also `transition-[..]` and longhands such as `margin-left`), `@keyframes` or `animation:`
  with no `prefers-reduced-motion` in the folder, and an `animate-*` class without `motion-safe:` or
  `motion-reduce:`. A project that passed before may now fail on these.

## 0.2.2

Tag `v0.2.1` was cut one commit too early (the files still said 0.2.0), so this release
replaces it. Use `v0.2.2`.

Changes:

- Size gate (Step 2b) also splits a heavy design-tool build (several frames, about 60+ layers),
  one frame per part, with small checked batches and a save per part (`design-systems.md` §4).
- Each part is saved as a plan in the `smart-plan` format under `.agents/plans/design/`
  (`references/plan-format.md`). `scripts/parts.py` now only reads those files (`list`, `next`);
  the plan header `Status: DONE` is the single record, so `add` and `done` and `parts.json` are gone.
- Plan template shortened (Status, Part/Series, Context, Tasks with `Verify`, Execution log);
  `parts.py` warns on stderr about a plan whose header it cannot read instead of skipping it silently.

## 0.2.0

Goal: a skill that is light on tokens and works the same on a strong and on an ordinary model,
without losing the design and code rules. Method: shorter `SKILL.md`, one order for clashing
rules, mechanical checks moved into scripts with plain failure lines, big requests split into parts.
The reference files were deliberately kept whole: their lines carry subtle rules.

Changed:
- `SKILL.md` went from 2,434 to 1,289 words (-47%). The 8 non-negotiables, 9 flags and the gates are kept.
- One **Precedence** block decides every clash: the user's words and flags, the stop-and-ask
  list, the project's rules, the design source, then this skill's defaults. Gates are never
  skipped at any level. The per-file "Conflicts" notes and the adoption rule now point to it.
- One checklist of 8 lines, with one tie-break: an item the source does not show is answered
  `no, because the source` and reported.
- Review mode moved to `references/review.md`, loaded only with `--mode=review`.
- The front-matter `description`, loaded in every session, went from 110 to 69 words; all nine
  trigger phrases are kept.
- The size gate (Step 2b): more than one screen, six components or one flow is split into parts,
  each with its own gate, tracked in `.agents/reka-rupa/parts.json`.
- Step 7 runs the scripts below and reruns until `OK`. A failure that the project or the source
  forces goes in the differences table.
- References: two stale "Hard stops" citations now say "Stop and ask"; three files point to
  Precedence. Three lines added, two replaced, none removed.

Added (all Python 3, standard library only; every failure line reads
`FAIL <file>:<line> | <what is wrong> | FIX: <what to do>`, last line `OK` or `FAILED n`):
- `scripts/check-web.py`: inline `style`, px in layout and media queries, `<img>` without
  alt, width or height, a lazy first image, `href="#"`, not exactly one `<h1>` or `<title>`,
  raw colours (`--tokens <file>` skips the token file), files over 2 MB.
- `scripts/check-reply.py`: the final reply carries the adapter lines, the differences table
  and, with `--stack tailwind-static`, the mock-data and mobile-menu items; English or
  Indonesian labels. It proves presence, not correctness.
- `scripts/parts.py`: `add`, `list`, `next`, `done`, so a new session continues a split request.
- `scripts/check-skill.py`: a growth guard for the skill's own files (`--strict`) and a load
  report (`--load`).
- `evals/fixtures/` with good and bad examples for each checker; 4 more trigger queries (28).

Measured (`check-skill.py --load`, words loaded per kind of run, now / before):
- design 4,903 / 6,048 (-19%); code 5,462 / 6,607 (-17%); adopt a design 7,680 / 8,825 (-13%);
  adopt with the preset 8,769 / 9,914 (-12%); review 6,339 / 7,017 (-10%).
- The folder as a whole is not smaller (references 8,482 words, `review.md` 467): the saving is
  per run, not in total.

Tested:
- Each script on its fixtures and on hostile input (the slowest case now ends in under 1 s).
- Trigger evals, haiku, one run per query, 28 queries: 18 pass with the new 69-word description
  (15 of the 24 old queries). The same run with the 0.1.2 description of 110 words, on the same
  day: also 18 of 28 (14 of 24). Four queries flipped, two each way, so the shorter description
  shows no measurable loss. The 18 of 24 recorded for 0.1.2 did not repeat today, even with its
  own description: one run per query is noisy and other installed skills compete for the same
  queries. The misses are cases where the model explored with `Glob` or `Grep` instead of
  calling the skill; the 11 queries that must not trigger all passed.
- Parts 1 to 3 each had an independent review, and QA rounds followed: 29 issues in the scripts
  and in `SKILL.md` were found and fixed before this release (false positives such as
  `hsl(var(--x))`, English-only reply labels, quadratic regexes, a lost rule in Step 7).

Known limits:
- Design runs with a small model (the menu and `mock-data.json` bar of 0.1.2, 3 of 3 runs on the
  largest design) were not repeated for 0.2.0; until they are, `check-reply.py` is the only guard for
  those two items. The trigger evals are one run per query, not statistics.
- `check-web.py` does not read SVG attributes or a comment that spans lines between a selector
  and its brace. `check-reply.py` accepts any table of 5 or more columns.
- The scripts need Python 3; without it the steps are done by hand and said so.

## 0.1.2

Changed:
- `tailwind-static`: when navigation no longer fits, the agent builds a disclosure
  menu (button with `aria-expanded` and `aria-controls`, the same links) and
  reports it as extrapolated, instead of only asking and leaving the links
  wrapped.
- A "Required in every reply" block at the top of the preset names the mobile
  menu and the `mock-data.json` proposal (three or more of the same component,
  with its name and count). `SKILL.md` Step 6 and Step 7 name the block, and the
  checklist lines are split so each states one fact.

Tested (details in the README):
- Two independent runs on page 1 of a design with 1440 and 390 px frames: both
  built the menu and both proposed `mock-data.json`. Two runs, one design.

Known limits:
- Two runs are not statistics. The design that failed in 0.1.1 was not re-run.
- Where the menu appears is the agent's choice (one run used 24rem, one 360 px).
- The disallowed Bash call reported in 0.1.1 was not looked at in these runs and is not addressed here.

## 0.1.1

Added:
- `--stack=tailwind-static`, an opt-in preset (`references/stack-tailwind-static.md`)
  for a static page built from a design: Tailwind with `@apply`, GSAP only where
  the design shows motion, `assets/`, a 2.75rem hit area on links and controls,
  and a note that the Play CDN is not a production delivery. Choosing the flag
  approves Tailwind and GSAP and nothing else.
- Four rules adopted from an external Figma-slicing skill: no static inline
  `style`, mobile-first styles, hover/active/focus feedback with reduced-motion
  overrides, and a `mock-data.json` proposal when a project has no mock layer.
- `references/design-systems.md` and the `--design-system=` flag: a design system
  the user gives outranks the project's tokens, and conflicts and gaps are
  reported. Design-tool servers are handled by capability, not by product.
- Two slice queries in `evals/triggers.json` and a `--skill` option for the
  trigger runner.

Changed:
- The skill description is English-only and mentions slicing and tidying a layout.
- `fidelity-protocol.md`: a live site is not adopted from its source text alone.
- Step 7 of `SKILL.md`: with `--stack` set, the preset's checklist is reopened
  before replying, and counts in the reply come from a folder listing.

Tested (details and numbers in the README):
- The preset on three FigCraft designs (a landing page, a sign-up form, and a
  1440 x 2691 px page with images and icons), rendered in headless Chrome:
  3.1% to 6.7% of pixels differ at 1440 px, inside text and small vertical drift.
- Trigger queries: 18 of 24 passed with a small model, one run each; five of the
  six misses also miss with the previous description. The two slice queries
  passed once each.
- Design mode with FigCraft and with a user-reported Figma MCP run.

Known limits:
- Not run against a real Figma file or a client project; one run per design.
- In two runs on the largest design the agent did not propose a mobile menu or
  a `mock-data.json`, and it used one Bash call it was not allowed. Read the
  agent's Questions list for those.
- Widths between 320 and 1440 px were not compared with a design.
- Figma Console, Claude Design and following a design system given with
  `--design-system=` were never run.

## 0.1.0

First public version. Design, code, both and review modes; project adapter;
pixel-fidelity protocol with `pixeldiff.py`; web standards; WCAG contrast
script with alpha blending. Tested on review mode (two projects) and one
screenshot-to-code build; design mode with a live design tool was untested at that release.
