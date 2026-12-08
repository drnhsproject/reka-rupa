#!/usr/bin/env python3
"""Select curated visual direction presets deterministically from directions.json.

Usage: pick-direction.py (--list | --validate-catalog | --query "<keywords>" [--screen <kind>] | --screen <kind>) [--limit 2]
Outputs dials, composition, decoration doses, anti-patterns, and proposal-only palette/typography hints.
Existing project rules and tokens (Level 3) always override proposal-only hints.
Failure lines: FAIL <what> | FIX: <what to do>. Last line: OK or FAILED n.
"""
import argparse
import json
import re
import sys
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent / "directions.json"
MAX_BYTES = 2_000_000
VALID_DIALS = {
    "energy": {"calm", "balanced", "bold"},
    "rhythm": {"uniform", "varied"},
    "motion": {"none", "subtle", "expressive"},
}
DOSE_KEYS = ("radius", "shadow", "surface", "accent")
PROPOSAL_KEYS = ("note", "palette_roles", "typography_pairing")
PRESET_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def fail_exit(what: str, fix: str) -> int:
    print(f"FAIL {what} | FIX: {fix}")
    print("FAILED 1")
    return 1


def tokenize(text: str) -> set:
    return {t for t in re.split(r"[^a-z0-9]+", str(text).lower()) if len(t) >= 2}


def _nonempty_str(val) -> bool:
    return isinstance(val, str) and bool(val.strip())


def collect_catalog_errors(data) -> list:
    """Validate every preset entry against schema, dial enums, uniqueness, and precedence rules."""
    if not isinstance(data, list) or not data:
        return ["FAIL catalog | catalog root must be a non-empty JSON array | FIX: provide a JSON array of direction presets"]
    fails: list = []
    seen_ids: dict = {}
    seen_names: dict = {}
    seen_comps: dict = {}
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            fails.append(f"FAIL preset[{idx}] | entry must be a JSON object | FIX: replace preset[{idx}] with a preset object")
            continue
        raw_id = item.get("id")
        who = raw_id if _nonempty_str(raw_id) else f"preset[{idx}]"
        if not isinstance(raw_id, str) or not PRESET_ID_RE.fullmatch(raw_id):
            fails.append(f"FAIL {who} | invalid or missing kebab-case 'id' | FIX: set lowercase kebab-case 'id' on {who}")
        else:
            norm_id = raw_id
            if norm_id in seen_ids:
                fails.append(f"FAIL {who} | duplicate preset id '{norm_id}' (first at preset[{seen_ids[norm_id]}]) | FIX: make every preset id unique")
            else:
                seen_ids[norm_id] = idx
        for key, seen_map in (("name", seen_names), ("composition", seen_comps)):
            val = item.get(key)
            if not _nonempty_str(val):
                fails.append(f"FAIL {who} | missing or empty '{key}' | FIX: set non-empty '{key}' on {who}")
            else:
                norm_val = re.sub(r"\s+", " ", val).strip().lower()
                if norm_val in seen_map:
                    fails.append(f"FAIL {who} | duplicate '{key}' matching preset[{seen_map[norm_val]}] | FIX: give {who} a distinct '{key}'")
                else:
                    seen_map[norm_val] = idx
        for key, min_len in (("screen_kinds", 1), ("keywords", 1), ("anti_patterns", 2)):
            val = item.get(key)
            if not isinstance(val, list) or not all(_nonempty_str(s) for s in val) or len(val) < min_len:
                fails.append(f"FAIL {who} | '{key}' needs at least {min_len} non-empty string(s) | FIX: populate '{key}' on {who}")
        dials = item.get("dials")
        if not isinstance(dials, dict):
            fails.append(f"FAIL {who} | 'dials' must be a JSON object | FIX: set energy/rhythm/motion dials on {who}")
        else:
            for d_key, allowed in VALID_DIALS.items():
                d_val = dials.get(d_key)
                if not isinstance(d_val, str) or d_val not in allowed:
                    opts = ", ".join(sorted(allowed))
                    fails.append(f"FAIL {who} | invalid dial '{d_key}={d_val!r}' | FIX: set '{d_key}' to one of: {opts}")
        doses = item.get("decoration_doses")
        if not isinstance(doses, dict):
            fails.append(f"FAIL {who} | 'decoration_doses' must be a JSON object | FIX: add radius/shadow/surface/accent on {who}")
        else:
            for dk in DOSE_KEYS:
                if not _nonempty_str(doses.get(dk)):
                    fails.append(f"FAIL {who} | missing or empty decoration_doses.{dk} | FIX: set decoration_doses.{dk} on {who}")
        prop = item.get("proposal_only")
        if not isinstance(prop, dict):
            fails.append(f"FAIL {who} | 'proposal_only' must be a JSON object | FIX: add note/palette_roles/typography_pairing on {who}")
        else:
            for pk in PROPOSAL_KEYS:
                if not _nonempty_str(prop.get(pk)):
                    fails.append(f"FAIL {who} | missing or empty proposal_only.{pk} | FIX: set proposal_only.{pk} on {who}")
            note_low = prop.get("note", "").lower() if isinstance(prop.get("note"), str) else ""
            if _nonempty_str(prop.get("note")) and ("token" not in note_low or "override" not in note_low):
                fails.append(f"FAIL {who} | proposal_only.note must state that project tokens override proposal hints | FIX: update proposal_only.note on {who}")
    return fails


def validate_catalog() -> int:
    if not CATALOG_PATH.is_file():
        return fail_exit(f"catalog not found at {CATALOG_PATH}", "restore skills/reka-rupa/scripts/directions.json")
    try:
        sz = CATALOG_PATH.stat().st_size
    except OSError as exc:
        return fail_exit(f"cannot stat directions catalog ({exc})", "check skills/reka-rupa/scripts/directions.json")
    if sz > MAX_BYTES:
        return fail_exit(f"catalog exceeds {MAX_BYTES} bytes ({sz})", "trim skills/reka-rupa/scripts/directions.json")
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return fail_exit(f"could not read directions catalog ({exc})", "fix skills/reka-rupa/scripts/directions.json")
    fails = collect_catalog_errors(data)
    if fails:
        for line in fails:
            print(line)
        print(f"FAILED {len(fails)}")
        return 1
    print(f"CATALOG {len(data)} presets")
    print("OK")
    return 0


def load_catalog() -> list:
    if not CATALOG_PATH.is_file():
        raise OSError(f"catalog not found at {CATALOG_PATH}")
    if CATALOG_PATH.stat().st_size > MAX_BYTES:
        raise ValueError(f"catalog exceeds {MAX_BYTES} bytes")
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("catalog root must be a non-empty JSON array")
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"preset[{idx}] must be a JSON object")
        for key in ("id", "name", "composition"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"preset[{idx}] missing non-empty '{key}'")
        for key in ("dials", "decoration_doses", "proposal_only"):
            if not isinstance(item.get(key), dict):
                raise ValueError(f"preset[{idx}] '{key}' must be a JSON object")
        for key in ("screen_kinds", "keywords", "anti_patterns"):
            val = item.get(key)
            if not isinstance(val, list) or not all(isinstance(s, str) for s in val):
                raise ValueError(f"preset[{idx}] '{key}' must be a list of strings")
    return data


def score_preset(item: dict, query_tokens: set, screen: str) -> int:
    score = 0
    kinds = {str(k).lower() for k in (item.get("screen_kinds") or [])}
    raw_kw = {str(k).lower() for k in (item.get("keywords") or [])}
    kw_tokens = set().union(*(tokenize(k) for k in raw_kw)) if raw_kw else set()
    primary = tokenize(item.get("id", "")) | tokenize(item.get("name", "")) | kinds
    if screen:
        if screen in kinds:
            score += 4
        if screen in raw_kw:
            score += 2
    if query_tokens:
        score += 2 * len(query_tokens & primary)
        score += len(query_tokens & kw_tokens)
    return score


def print_preset(item: dict) -> None:
    dials = item.get("dials") or {}
    doses = item.get("decoration_doses") or {}
    avoid = item.get("anti_patterns") or []
    prop = item.get("proposal_only") or {}
    print(f"DIRECTION {item.get('id', '?')} ({item.get('name', '?')}) — screens: {', '.join(item.get('screen_kinds') or [])}")
    print(f"  DIALS: energy={dials.get('energy', '?')}, rhythm={dials.get('rhythm', '?')}, motion={dials.get('motion', '?')}")
    print(f"  COMPOSITION: {item.get('composition', '')}")
    print(
        f"  DOSES: radius={doses.get('radius', '')}; shadow={doses.get('shadow', '')}; "
        f"surface={doses.get('surface', '')}; accent={doses.get('accent', '')}"
    )
    print(f"  AVOID: {'; '.join(avoid)}")
    print(
        f"  PROPOSAL-ONLY: palette={prop.get('palette_roles', '')}; "
        f"type={prop.get('typography_pairing', '')} ({prop.get('note', 'proposal only')})"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Select curated visual direction presets from directions.json.")
    parser.add_argument("--list", action="store_true", help="List all available direction presets")
    parser.add_argument("--validate-catalog", action="store_true", help="Validate directions.json schema, dials, and uniqueness")
    parser.add_argument("--query", default="", help="Domain or screen keywords (e.g. 'saas dashboard')")
    parser.add_argument("--screen", default="", help="Target screen kind (e.g. landing, dashboard, blog)")
    parser.add_argument("--limit", type=int, default=2, help="Maximum matching presets to print (default: 2)")
    args = parser.parse_args()

    if args.limit < 1:
        return fail_exit("limit must be at least 1", "pass --limit 1 or higher")
    query_str = args.query.strip()
    screen_str = args.screen.strip().lower()
    if args.validate_catalog:
        if args.list or query_str or screen_str:
            return fail_exit(
                "--validate-catalog cannot be combined with --list, --query, or --screen",
                "run pick-direction.py --validate-catalog alone",
            )
        return validate_catalog()
    if not args.list and not query_str and not screen_str:
        return fail_exit("no selector filter supplied", "pass --list, --validate-catalog, --query <keywords>, or --screen <kind>")

    try:
        catalog = load_catalog()
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        return fail_exit(f"could not read directions catalog ({exc})", "fix skills/reka-rupa/scripts/directions.json")

    if args.list:
        for item in catalog:
            d = item.get("dials") or {}
            print(
                f"PRESET {item.get('id', '?')} | {item.get('name', '?')} "
                f"| energy={d.get('energy', '?')}, rhythm={d.get('rhythm', '?')}, motion={d.get('motion', '?')} "
                f"| screens={', '.join(item.get('screen_kinds') or [])}"
            )
        print("OK")
        return 0

    q_tokens = tokenize(query_str)
    if query_str and not q_tokens and not screen_str:
        return fail_exit("query had no searchable keywords", "pass words of at least 2 letters or --screen <kind>")

    ranked = []
    for idx, item in enumerate(catalog):
        s = score_preset(item, q_tokens, screen_str)
        if s > 0:
            ranked.append((-s, idx, item))
    ranked.sort(key=lambda row: (row[0], row[1]))

    if not ranked:
        return fail_exit(
            f"no direction preset matched query='{query_str}' screen='{screen_str}'",
            "run pick-direction.py --list or pass broader --query/--screen",
        )

    print("PRECEDENCE: Project tokens and rules (Level 3) always override proposal_only suggestions below.")
    for _, _, item in ranked[: args.limit]:
        print_preset(item)
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
