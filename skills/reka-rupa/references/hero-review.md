# Hero gate and fresh review

For Steps 4 and 5. Gates are never skipped at any precedence level.

## Pre-gate checks (design tool)

Before showing the hero gate or Step 5 design review, run in order:

1. Save or export the design JSON and run `python3 scripts/check-design.py <file>` (`--credits` if needed).
2. Run `scripts/contrast.py` on all foreground/background pairs.
3. Fix every FAIL until both print `OK`; log source-forced exceptions in the differences table.

## Hero gate

Applies to a page-shaped screen or flow with a hero (top section carrying the main message). Components, hero-less pages, and code-only source runs skip it.

- Design only the hero first, pass pre-gate checks, then stop and wait for an explicit go.
- Show every state and target width with the direction read; state nothing below the hero is designed.
- Revisions redesign only the hero and repeat the gate.
- After go, build remaining sections with the hero's palette, type, spacing and tone.
- Changing an approved hero is a direction change needing a new go.
- Only a go about the hero opens the gate; "looks fine" elsewhere does not.

## Fresh review

Run before Step 5 shows the full design. Use the host's separate-agent or subagent mechanism (regardless of tool name) so the reviewer has not seen the interview, direction talk, or your reasoning. Give it only:

- the finished design, or its text spec;
- the brief and direction in one short block;
- the checklist from the skill.

It edits nothing and returns findings with level (High, Medium, Low, Info; `review.md`) and evidence. Show them at Step 5; High findings do not block the user's decision.

No separate agent available: print `"Fresh review not done"` in one line, suggest reviewing in a new session, and never present self-review as fresh.
