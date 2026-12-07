# Changelog of Fixes

### Fix #4 — HTML scanner edge cases, CREDITS.md guards, and catalog validation fixes (REKARUPA-FEAT-DESIGN-004)

| Field | Value |
|---|---|
| Date | 2026-12-07 |
| Files | `skills/reka-rupa/scripts/check-web.py`, `skills/reka-rupa/scripts/fetch-images.py`, `skills/reka-rupa/scripts/pick-direction.py` |
| Problem | During `REKARUPA-FEAT-DESIGN-004` review and QA: `check-web.py` risked quadratic scans on unclosed `<script>`/`<style>`/`<!--` (`Part 1 F-1`) and repeated bare `<` (`QA-2`), raised `IndexError` or shifted text on Unicode characters whose `.lower()` expands length such as `'İ'` (`QA-1`), and lacked `MAX_BYTES`/root-containment/`is_file()` guards on `CREDITS.md` causing `FileNotFoundError` on dangling symlinks (`Part 1 F-2`, `QA-3`); `fetch-images.py` diverged between `UI-CREDIT:` and `CREDITS.md` on pipe/newline creators (`Part 1 F-3`), lacked a `MAX_BYTES` cap on `200 OK` GET fallback (`Part 3 F-1`), and did not enforce `Content-Type: image/*` (`Part 3 F-2`); `pick-direction.py` missed hyphenated queries like `"case-study"` (`Part 2 F-1`) and raised tracebacks on malformed preset schemas (`Part 2 F-2`). |
| Root cause | `visible_html_text()` and `style_blocks()` used regex or unbounded `find(">")` with `text.lower()` (which changes string length on `'İ'`), while `parse_credits_md()` called `stat()` before checking `is_file()`, `MAX_BYTES`, and root containment; `fetch-images.py` sanitized creator strings in only one branch and trusted HTTP status codes in `check_url_ok()`; `pick-direction.py` did not tokenize preset `keywords` or validate preset field types in `load_catalog()`. |
| Fix | Rewrote `visible_html_text()` and updated `style_blocks()` in `skills/reka-rupa/scripts/check-web.py` to scan in O(n) using `_ASCII_LOWER = str.maketrans(...)` plus a `has_gt` fast-path for bare `<`, and added `is_relative_to(root_real)`, `is_file()`, and `MAX_BYTES` guards in `parse_credits_md()`; unified `clean_credit_text()` across `UI-CREDIT:` and `CREDITS.md` and enforced `Content-Type: image/*` plus `MAX_BYTES` on `200 OK` GET fallback in `skills/reka-rupa/scripts/fetch-images.py`; tokenized `keywords` and added strict schema validation in `load_catalog()` in `skills/reka-rupa/scripts/pick-direction.py`. |
| Verification | All 10 findings marked `FIXED-VERIFIED` in `.agents/plans/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-004-small-model-guardrails-part1.md`, `part2.md`, and `part3.md`; full QA passed `12/12` Spec ACs (`MET`) and live `40/40` Wikimedia URLs `OK` in `.agents/qa/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-004-qa.md`; QA recheck Verdict `PASS` (`0` open findings) in `.agents/qa/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-004-qa-r2.md` (`QA-1`: `'İ'` + `<` and `<style>`/`<STYLE>` `0` `IndexError`; `QA-2`: `200,000` bare `<` reduced from `0.6504s` to `0.0024s`; `QA-3`: dangling/directory symlink `CREDITS.md` skipped cleanly; `check-web.py` `web-good` `OK`, `web-bad` `FAILED 32`; `check-skill.py --strict` `OK` at `12170` words; `pick-direction.py --list` `OK`; `fetch-images.py --validate-catalog` `10 categories, 40 entries` `OK`). |
| Lesson | When slicing an original string by offsets found in a lowercased copy, use fixed-length ASCII translation (`str.maketrans`) instead of `.lower()`; guard linear scanners against repeated absent delimiters (`has_gt`), check `is_file()` before `stat()` on symlinkable paths, and enforce `Content-Type` plus size caps on every HTTP fallback branch. |
| Log keywords | `REKARUPA-FEAT-DESIGN-004`, `QA-1`, `QA-2`, `QA-3`, `F-1`, `F-2`, `F-3`, `check-web.py`, `fetch-images.py`, `pick-direction.py`, `visible_html_text`, `CREDITS.md` |

### Fix #3 — Missing orientation in fetch-images SAVED output (REKARUPA-FEAT-DESIGN-003)

| Field | Value |
|---|---|
| Date | 2026-12-07 |
| Files | `skills/reka-rupa/scripts/fetch-images.py` |
| Problem | `fetch-images.py` omitted `orientation` from its `SAVED` output line (`F-1`), whereas `--dry-run` printed `orientation` and the `REKARUPA-FEAT-DESIGN-003` Spec contract required every saved or previewed line to include `orientation` and `licence`. |
| Root cause | `skills/reka-rupa/scripts/fetch-images.py:266` formatted `SAVED {dest} ({title} | {creator} | {licence})` without reading `item.get("orientation")`. |
| Fix | Added `ori = item.get("orientation") or "unknown"` and updated `skills/reka-rupa/scripts/fetch-images.py:265-267` to print `SAVED {dest} ({title} | {ori} | {creator} | {licence})`. |
| Verification | Regression test failed before fix (`AssertionError: missing orientation in SAVED line`) and passed after fix (`SAVED /tmp/rr-f1-test/coffee-1.png (... | landscape | ... | CC BY 4.0)`); `QA: PASS` (`10/10` checks passed, `9/9` Spec ACs `MET`) in `.agents/qa/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-003-qa.md`, including live Openverse download `SAVED /tmp/rr-qa-live/lighthouse-1.jpg (... | landscape | tsbl2000 | CC BY-ND 2.0)`. |
| Lesson | When a CLI script adds a contract field to `--dry-run` output, update the live `SAVED` output branch in the same task so both modes share the same contract shape. |
| Log keywords | `REKARUPA-FEAT-DESIGN-003`, `F-1`, `fetch-images.py`, `orientation`, `SAVED` |

### Fix #2 — Remote CSS false positives, URL scheme guard, and fetch-images edge cases (REKARUPA-FEAT-DESIGN-001)

| Field | Value |
|---|---|
| Date | 2026-12-07 |
| Files | `skills/reka-rupa/scripts/check-web.py`, `skills/reka-rupa/scripts/fetch-images.py`, `README.md` |
| Problem | `CSS_REMOTE_URL` flagged `@font-face` and `@import` remote URLs as images (`BUG-1`); `IMG_REMOTE_SRC` ignored `srcset` (`BUG-2`); `fetch-images.py` accepted non-HTTP schemes via `urlopen` (`SEC-1`), recreated `SSLContext` per request (`PERF-1`), downloaded before checking existing files (`PERF-2`), and exited `0` without warning on partial counts (`BUG-3`); `README.md` had stale `--load` word counts (`BUG-4`). |
| Root cause | `check-web.py` matched raw `url(...)` across all CSS rules and only `src=` on `<img>`; `fetch-images.py` lacked scheme validation, `SSLContext` caching, pre-download file checks, and a shortfall warning; `README.md` was not updated after `SKILL.md` grew. |
| Fix | Restricted `CSS_REMOTE_URL` to image-bearing properties and added `IMG_REMOTE_SRCSET` in `skills/reka-rupa/scripts/check-web.py`; added `is_http_url()`, `@functools.lru_cache(maxsize=1)` on `ssl_context()`, pre-download `.jpg`/`.png`/`.webp` existence skip, and `WARN` on `idx < args.count` in `skills/reka-rupa/scripts/fetch-images.py`; updated `--load` word counts in `README.md:182-184`. |
| Verification | `BUG-1`–`BUG-4`, `SEC-1`, `PERF-1`–`PERF-2` marked `FIXED-VERIFIED` in `.agents/plans/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-001-theme-reference-photos.md:97-103` and `PASS WITH FOLLOW-UPS` (`11/11` checks passed, `11/14` Spec ACs `MET`, `3/14` `NOT TESTED` pending `OWNER-VERIFY`) in `.agents/qa/2026/12/07/2026-12-07-REKARUPA-FEAT-DESIGN-001-qa.md`; `check-skill.py --strict --load` `OK` (`TOTAL 12207`); `check-web.py` `web-good` `OK`, `web-bad` `FAILED 26`; `SEC-1` blocked `file:///etc/passwd` with `ValueError`. |
| Lesson | Scope CSS URL checks to image-bearing properties so font/import rules are never misflagged, and validate URL schemes plus local file existence before any network download. |
| Log keywords | `REKARUPA-FEAT-DESIGN-001`, `BUG-1`, `BUG-2`, `BUG-3`, `BUG-4`, `SEC-1`, `PERF-1`, `PERF-2`, `check-web.py`, `fetch-images.py` |

### Fix #1 — Delegated interview budget overflow and incomplete walkthrough proof (REKARUPA-FEAT-001)

| Field | Value |
|---|---|
| Date | 2026-12-04 |
| Files | `skills/reka-rupa/references/interview.md`, `README.md` |
| Problem | Delegating the guided interview to `smart-interview` ignored `--rounds=<n>` (defaulting to 8) and re-asked `assumed` items on a fresh budget (up to 12 questions under `--rounds=4`, failing `AC-4`); separately, `REKARUPA-FEAT-001-T9` was marked `DONE` while its walkthrough used default budget 8 and stopped at Step 3 (`Status: DRAFT`) without proving `--rounds=4` checkpoint (`AC-4`) or Part 1 execution (`AC-10`). |
| Root cause | `skills/reka-rupa/references/interview.md:54-56` handed only the decision list to `smart-interview` without forwarding `--rounds=<n>` or deducting asked questions; T9's initial walkthrough stopped at the Step 3 direction gate instead of exercising the budget checkpoint and Part 1 execution. |
| Fix | Updated `skills/reka-rupa/references/interview.md:54-58` to forward `--rounds=<n>` to `smart-interview`, count questions it asked toward `--rounds`, and re-ask `assumed` entries only within the remaining budget (or stop at the checkpoint); ran a fresh `self`-subagent walkthrough (`--rounds=4 --source=none --mode=both`) hitting the `4/4` checkpoint and executing Part 1 through Steps 3–7 to `Status: DONE`; updated `README.md:179-181` (`--load` numbers) and `README.md:205-213` (walkthrough record). |
| Verification | `QA-1` and `QA-2` marked `FIXED-VERIFIED` in `.agents/plans/2026/12/02/2026-12-02-REKARUPA-FEAT-001-reka-rupa-guided-interview-part3.md:105-106` and `PASS` in `.agents/qa/2026/12/04/2026-12-04-REKARUPA-FEAT-001-qa-r2.md` (`12/12` Spec ACs `MET`); `check-skill.py --strict --load` `OK` (`interview.md` `462/476`, total `12119`, `LOAD design 6247/6615`, `code 6837/7205`); `check-reply.py` `OK` (`reply-good.md`, `reply-id.md`); `check-web.py` `OK` (`web-good` and walkthrough Part 1); `check-plan.py` `OK` on both walkthrough parts; `parts.py` `1/2 DONE` / `2/2 DRAFT`; `contrast.py` `13/13 PASS`; `node --check` exit `0` on 4 JS files. |
| Lesson | Whenever one skill delegates a budgeted loop to another skill, pass the budget flag explicitly and subtract spent steps from the shared total before any re-ask loop; never mark a walkthrough task `DONE` unless every `Accept` criterion it claims (`AC-4`, `AC-10`) actually ran. |
| Log keywords | `REKARUPA-FEAT-001`, `QA-1`, `QA-2`, `smart-interview`, `--rounds`, `interview.md`, `walkthrough`, `AC-4`, `AC-10` |
