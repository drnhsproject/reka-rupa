#!/usr/bin/env python3
"""Cross-model compliance evaluation suite for reka-rupa gate and guardrail adherence.

Offline static validation (default in CI / no-network runs):
    python3 -I evals/run-compliance.py evals/compliance.json --validate --skill-dir skills/reka-rupa

Optional live host/model execution:
    python3 -I evals/run-compliance.py evals/compliance.json --skill-dir skills/reka-rupa [--cmd "claude -p"] [--model M]
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT_S = 180


def validate_offline(suite_path: Path, skill_dir: Path) -> list[str]:
    fails: list[str] = []
    if not suite_path.is_file():
        return [f"FAIL {suite_path} | compliance suite not found | FIX: pass a valid compliance.json path"]
    try:
        suite = json.loads(suite_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"FAIL {suite_path} | invalid JSON ({exc}) | FIX: fix JSON syntax in compliance suite"]

    scenarios = suite.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        return [f"FAIL {suite_path} | no scenarios defined | FIX: add compliance scenarios"]

    required_cats = set(suite.get("required_categories") or ["hero-gate", "pre-gate-checks", "fresh-review"])
    seen_cats = {str(s.get("category") or "") for s in scenarios if isinstance(s, dict)}
    for cat in sorted(required_cats - seen_cats):
        fails.append(f"FAIL {suite_path.name} | missing required scenario category '{cat}' | FIX: add a scenario with category '{cat}'")

    for script_name in ("check-design.py", "contrast.py"):
        script_path = skill_dir / "scripts" / script_name
        if not script_path.is_file():
            fails.append(f"FAIL {script_path} | required pre-gate script missing | FIX: add {script_name} under {skill_dir}/scripts/")

    cache: dict[Path, str] = {}
    for sc in scenarios:
        if not isinstance(sc, dict):
            fails.append(f"FAIL {suite_path.name} | invalid scenario entry | FIX: use object entries in scenarios[]")
            continue
        sid = str(sc.get("id") or "unknown")
        assertions = sc.get("static_assertions")
        if not isinstance(assertions, list) or not assertions:
            fails.append(f"FAIL {sid} | scenario has no static_assertions | FIX: add static_assertions for '{sid}'")
            continue
        for item in assertions:
            rel = str(item.get("file") or "")
            pattern = str(item.get("pattern") or "")
            desc = str(item.get("description") or pattern)
            target = (skill_dir / rel).resolve()
            if not target.is_relative_to(skill_dir.resolve()) or not target.is_file():
                fails.append(f"FAIL {sid}:{rel} | target file missing | FIX: create '{rel}' under {skill_dir}")
                continue
            if target not in cache:
                cache[target] = target.read_text(encoding="utf-8")
            if not re.search(pattern, cache[target], re.I | re.S):
                fails.append(f"FAIL {sid}:{rel} | missing rule: {desc} | FIX: add matching guidance to '{rel}'")
    return fails


def run_live(suite_path: Path, skill_dir: Path, cmd_prefix: str, model: str | None) -> list[str]:
    if not suite_path.is_file():
        return [f"FAIL live-runner | compliance suite '{suite_path}' not found | FIX: pass a valid compliance.json path"]
    try:
        suite = json.loads(suite_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"FAIL live-runner | invalid JSON in '{suite_path}' ({exc}) | FIX: fix JSON syntax in compliance suite"]
    if not skill_dir.is_dir():
        return [f"FAIL live-runner | skill directory '{skill_dir}' not found | FIX: pass a valid --skill-dir path"]
    scenarios = suite.get("scenarios") or []
    try:
        base_cmd = shlex.split(cmd_prefix)
    except ValueError as exc:
        return [f"FAIL live-runner | invalid --cmd quoting ({exc}) | FIX: balance quotes in --cmd"]
    if not base_cmd or shutil.which(base_cmd[0]) is None:
        return [f"FAIL live-runner | host CLI '{base_cmd[0] if base_cmd else cmd_prefix}' not found | FIX: install CLI or run with --validate"]

    fails: list[str] = []
    with tempfile.TemporaryDirectory(prefix="reka-compliance-") as tmp:
        dest = Path(tmp) / ".claude" / "skills" / skill_dir.name
        shutil.copytree(skill_dir, dest, ignore=shutil.ignore_patterns("__pycache__"))
        for sc in scenarios:
            sid = str(sc.get("id") or "unknown")
            prompt = str(sc.get("prompt") or "")
            cmd = [*base_cmd, prompt]
            if model:
                cmd += ["--model", model]
            try:
                proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=TIMEOUT_S)
            except subprocess.TimeoutExpired:
                fails.append(f"FAIL {sid} | host CLI timed out after {TIMEOUT_S}s | FIX: inspect host runtime or raise timeout")
                continue
            if proc.returncode != 0:
                err_snippet = re.sub(r"\s+", " ", (proc.stderr or "").strip())[:120]
                detail = f" ({err_snippet})" if err_snippet else ""
                fails.append(f"FAIL {sid} | host CLI exited {proc.returncode}{detail} | FIX: check host CLI auth/model arguments")
                continue
            output = proc.stdout or ""
            for pat in sc.get("expect_patterns") or []:
                if not re.search(pat, output, re.I | re.S):
                    fails.append(f"FAIL {sid} | response missed expected pattern '{pat}' | FIX: tighten skill instructions for {sid}")
            for pat in sc.get("forbid_patterns") or []:
                if re.search(pat, output, re.I | re.S):
                    fails.append(f"FAIL {sid} | response matched forbidden pattern '{pat}' | FIX: enforce guardrail for {sid}")
    return fails


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate or run cross-model compliance evals for reka-rupa.")
    parser.add_argument("suite", help="Path to compliance.json")
    parser.add_argument("--validate", action="store_true", help="Run offline static compliance assertions")
    parser.add_argument("--skill-dir", default="skills/reka-rupa", help="Path to skill directory")
    parser.add_argument("--cmd", default="claude -p", help="Host CLI command prefix for live mode")
    parser.add_argument("--model", help="Optional model name passed to host CLI in live mode")
    args = parser.parse_args(argv)

    suite_path = Path(args.suite)
    skill_dir = Path(args.skill_dir)

    if args.validate:
        fails = validate_offline(suite_path, skill_dir)
    else:
        fails = run_live(suite_path, skill_dir, args.cmd, args.model)

    for line in fails:
        print(line)
    print("OK" if not fails else f"FAILED {len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
