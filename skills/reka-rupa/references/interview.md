# Guided interview

Settles the choices the request, the code and the source leave open before any direction is
built. Runs once for the whole request, never per part.

## When it runs and when it is skipped

Runs for a screen, a component or a flow, after Step 1 and before Step 3.

Skipped for `--mode=code` with a source, and in review mode (`review.md` replaces Steps 2 to 7).
Skipped too when they settle every decision: say "no open decisions" and go on.

## Delegation to smart-interview

When `smart-interview` is installed, hand it the decision list with `--rounds=<n>` and take its
record: `[user]` and `[evidence]` settle here; count asked questions toward `--rounds`, and
re-ask `assumed` entries only within the remaining budget (or stop at the checkpoint). Otherwise run
inline below.

## Decision inventory

List the decisions the target leaves open; one the list misses joins it.

- Screen: target platform (`web-only`, `mobile-only`, or `responsive all`); purpose and audience;
  direction and energy; source; fidelity; required states (default, loading, empty, error, plus
  disabled, selected, focused); content source and mock-data permission; widths; design system;
  delivery mode.
- Component: job and place; states and variants; sizes; data and copy; token or component to reuse;
  whether the surrounding page changes.
- Flow: start and end; steps and branches; states per step; data source; failure view; whether the
  flow repeats.

For several targets, list per target, ask only what all share; the rest go with their part.

## Evidence first

Check request, code, rules, source and earlier answers before asking. A settled decision is
recorded as `settled: <decision> -> <answer> [user]` or `[evidence <ref>]` and is never asked.
Settled and open decisions both go in the reply, one line each.

## Rounds of at most four questions

Ask the highest-impact decisions first using the interactive question tool (`ask_question` or
`AskUserQuestion`), max 4 per round, recommended option first with its consequence. Fall back to
one-line plain-text questions only if no interactive question tool exists. When answers open new
decisions, ask another round. `--rounds=<n>` sets the total question budget (1 to 99, default 8).

## Budget and checkpoint

The budget covers the whole request, not one part. Reaching it stops the questions: ask whether to
continue with another round or to plan on the evidence gathered. The answer decides; nothing is
assumed to fit the budget.

## No silent assumption

An unanswered decision is asked again next round, or listed under Questions with its
recommendation. Never record a guess as the user's answer. If the user stops, open decisions
stay under Questions and the direction is labelled a draft.
