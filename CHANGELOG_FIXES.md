# Changelog of Fixes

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
