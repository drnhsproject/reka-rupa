# Guided interview

Settles the choices the request, the code and the source leave open before any direction is
built. Runs once for the whole request, never per part.

## When it runs and when it is skipped

Runs for a screen, a component or a flow, after Step 1 and before Step 3.

Skipped for `--mode=code` with a source, and in review mode (`review.md` replaces Steps 2 to 7).
Skipped too when they settle every decision: say "no open decisions" and go on.

## Decision inventory

List the decisions the target leaves open; one the list misses joins it.

- Screen: purpose and audience; direction and energy; source; fidelity; which states must exist
  (default, loading, empty, error, plus disabled, selected, focused); content source and
  mock-data permission; scope and widths; design system; delivery mode.
- Component: its job and place; states and variants to show; sizes; data and copy; token or
  component to reuse; whether the surrounding page changes.
- Flow: start and end; steps between; what each branch does; which states matter per step; data
  source; what the user sees on failure; whether the flow repeats.

For several targets, list per target, ask only what all share; the rest go with their part.

## Evidence first

Check request, code, rules, source and earlier answers before asking. A decision they settle is
recorded as `settled: <decision> -> <answer> [user]` when the user said it, or `[evidence <ref>]`
when code, rules or source settle it, and is never asked. Settled and open decisions both go in the
reply, one line each.

## Rounds of at most four questions

Ask the highest-impact decisions first, one line each, recommended answer first with its
consequence. When a round's answers open new decisions, ask another round. `--rounds=<n>` sets the
question budget for the whole request; `<n>` counts questions, not rounds, 1 to 99, 8 by default.

## Budget and checkpoint

The budget covers the whole request, not one part. Reaching it stops the questions: ask whether to
continue with another round or to plan on the evidence gathered. The answer decides; nothing is
assumed to fit the budget.

## No silent assumption

An unanswered decision is asked again next round, or listed under Questions with its
recommendation. Never record a guess as the user's answer. If the user stops, the open decisions
stay under Questions and the direction is labelled a draft.

## Delegation to smart-interview

When the `smart-interview` skill is installed, hand it the decision list with this request's
`--rounds=<n>` budget and take its record: `[user]` and `[evidence]` entries settle here; count
the questions it asked toward `--rounds`, and ask `assumed` entries again only within the remaining
budget (or stop at the checkpoint). Otherwise run this procedure inline. Either way the reply lists
what stayed open.
