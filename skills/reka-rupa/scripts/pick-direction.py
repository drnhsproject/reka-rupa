#!/usr/bin/env python3
"""Select curated visual direction presets deterministically from directions.json.

Usage: pick-direction.py (--list | --query "<keywords>" [--screen <kind>] | --screen <kind>) [--limit 2]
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


def fail_exit(what: str, fix: str) -> int:
    print(f"FAIL {what} | FIX: {fix}")
    print("FAILED 1")
    return 1


def tokenize(text: str) -> set:
    return {t for t in re.split(r"[^a-z0-9]+", str(text).lower()) if len(t) >= 2}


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
    parser.add_argument("--query", default="", help="Domain or screen keywords (e.g. 'saas dashboard')")
    parser.add_argument("--screen", default="", help="Target screen kind (e.g. landing, dashboard, blog)")
    parser.add_argument("--limit", type=int, default=2, help="Maximum matching presets to print (default: 2)")
    args = parser.parse_args()

    if args.limit < 1:
        return fail_exit("limit must be at least 1", "pass --limit 1 or higher")
    query_str = args.query.strip()
    screen_str = args.screen.strip().lower()
    if not args.list and not query_str and not screen_str:
        return fail_exit("no selector filter supplied", "pass --list, --query <keywords>, or --screen <kind>")

    try:
        catalog = load_catalog()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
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
