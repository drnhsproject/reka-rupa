#!/usr/bin/env python3
"""Deterministic checker for exported JSON design documents (.figcraft, inspect_document, generic frames).

Usage:
    python3 -I skills/reka-rupa/scripts/check-design.py <design.json> [--credits <CREDITS.md>]

Emits FAIL / WARN lines and ends with OK (exit 0) or FAILED <n> (exit 1).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
TOLERANCE_PX = 1.0
CONTROL_NAME_RE = re.compile(r"\b(btn|button|tab|filter|cta|pill|chip|action|toggle)\b", re.I)
EYEBROW_NAME_RE = re.compile(r"\b(eyebrow|pill|badge|kicker|tag)\b", re.I)
HERO_NAME_RE = re.compile(r"\bhero\b", re.I)
HEADING_NAME_RE = re.compile(r"\b(h1|heading|headline|title)\b", re.I)
CARD_NAME_RE = re.compile(r"\b(card|menu|item|feature|tile|product|dish|listing)\b", re.I)
EM_DASH_RE = re.compile(r"\u2014")
PLACEHOLDER_CREDIT_RE = re.compile(
    r"\b(?:"
    r"photo\s+by\s+(?:photographer|author|creator|name|tbd|placeholder|unknown|xxx|\.\.\.)|"
    r"(?:photo|image)\s+credit\s*:?\s*(?:tbd|placeholder|here|name|photographer|author)|"
    r"credit\s*:?\s*(?:tbd|placeholder|here)|"
    r"attribution\s+(?:here|tbd|placeholder)|"
    r"photographer\s+name"
    r")\b",
    re.I,
)


def num(value, default: float = 0.0) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return default


def is_visible(node: dict) -> bool:
    if node.get("visible") is False:
        return False
    opacity = node.get("opacity")
    if isinstance(opacity, (int, float)) and opacity <= 0:
        return False
    return True


def node_label(node: dict) -> str:
    name = str(node.get("name") or node.get("type") or "node").strip()
    nid = node.get("id")
    return f"{name}[{nid}]" if nid else name


def node_text(node: dict) -> str:
    raw = node.get("characters")
    if raw is None:
        raw = node.get("text")
    return str(raw) if isinstance(raw, str) else ""


def node_corner_radius(node: dict) -> float:
    r = node.get("cornerRadius")
    if isinstance(r, (int, float)) and not isinstance(r, bool):
        return float(r)
    radii = node.get("cornerRadii")
    if isinstance(radii, list) and radii:
        vals = [num(v) for v in radii]
        return min(vals) if vals else 0.0
    if isinstance(radii, dict) and radii:
        vals = [num(v) for v in radii.values()]
        return min(vals) if vals else 0.0
    return 0.0


def resolve_bounds(node: dict, parent_origin: tuple[float, float] | None) -> tuple[float, float, float, float] | None:
    """Return absolute (x, y, width, height) for a node, or None if unsized."""
    for key in ("absoluteBounds", "absoluteBoundingBox", "bounds"):
        box = node.get(key)
        if isinstance(box, dict) and "width" in box and "height" in box:
            w, h = num(box.get("width")), num(box.get("height"))
            if w > 0 or h > 0:
                return (num(box.get("x")), num(box.get("y")), w, h)
    if "width" not in node and "height" not in node:
        return None
    w, h = num(node.get("width")), num(node.get("height"))
    if w <= 0 and h <= 0:
        return None
    lx, ly = num(node.get("x")), num(node.get("y"))
    if parent_origin is None:
        return (lx, ly, w, h)
    return (parent_origin[0] + lx, parent_origin[1] + ly, w, h)


def extract_viewport_frames(data) -> list[dict]:
    """Return top-level viewport frames from FigCraft or generic JSON schemas."""
    if not isinstance(data, dict):
        return []
    frames: list[dict] = []
    if isinstance(data.get("frames"), list):
        frames.extend(n for n in data["frames"] if isinstance(n, dict))
    elif isinstance(data.get("pages"), list):
        for page in data["pages"]:
            if isinstance(page, dict) and isinstance(page.get("children"), list):
                frames.extend(n for n in page["children"] if isinstance(n, dict))
    elif isinstance(data.get("document"), dict) and isinstance(data["document"].get("children"), list):
        for child in data["document"]["children"]:
            if isinstance(child, dict) and isinstance(child.get("children"), list) and str(child.get("type", "")).upper() in ("PAGE", "CANVAS"):
                frames.extend(n for n in child["children"] if isinstance(n, dict))
            elif isinstance(child, dict):
                frames.append(child)
    elif isinstance(data.get("children"), list):
        if "width" in data and "height" in data:
            frames.append(data)
        else:
            frames.extend(n for n in data["children"] if isinstance(n, dict))
    elif "width" in data and "height" in data:
        frames.append(data)
    return [f for f in frames if is_visible(f)]


def collect_visible_text(node: dict) -> list[str]:
    out: list[str] = []
    if not is_visible(node):
        return out
    txt = node_text(node).strip()
    if txt:
        out.append(txt)
    for child in node.get("children") or []:
        if isinstance(child, dict):
            out.extend(collect_visible_text(child))
    return out


def short_snippet(text: str, limit: int = 44) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def clean_credit_text(value: str, fallback: str = "Unknown") -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("|", "/")).strip() or fallback


def extract_image_ids(node: dict) -> list[str]:
    """Extract image hashes or file references from a node's IMAGE fills or direct fields."""
    ids: list[str] = []
    fills = node.get("fills")
    if isinstance(fills, list):
        for fill in fills:
            if not isinstance(fill, dict):
                continue
            if fill.get("visible") is False:
                continue
            if str(fill.get("type") or "").upper() != "IMAGE":
                continue
            val = fill.get("imageHash") or fill.get("imageRef") or fill.get("src") or fill.get("url")
            if isinstance(val, str) and val.strip():
                ids.append(val.strip())
    for key in ("imageHash", "imageRef", "src"):
        val = node.get(key)
        if isinstance(val, str) and val.strip() and val.strip() not in ids:
            ids.append(val.strip())
    return ids


def check_text_fit(
    loc: str,
    node: dict,
    bounds: tuple[float, float, float, float],
    parent: dict,
    parent_bounds: tuple[float, float, float, float],
    fails: list[str],
) -> bool:
    """Check whether a single-line or fixed-width TEXT label overflows its container."""
    txt = node_text(node).strip()
    if not txt or "\n" in txt:
        return False
    font_size = num(node.get("fontSize"))
    if font_size <= 0:
        return False
    _, _, nw, nh = bounds
    _, _, pw, _ = parent_bounds
    auto_resize = str(node.get("textAutoResize") or "").upper()
    parent_is_control = bool(CONTROL_NAME_RE.search(str(parent.get("name") or "")))
    is_short_box = nh <= 0 or nh <= font_size * 1.9
    single_line = (nh > 0 and nh <= font_size * 1.9) or (auto_resize == "NONE" and is_short_box) or parent_is_control
    if not single_line:
        return False
    avail_w = min(nw, pw) if nw > 0 and pw > 0 else (nw or pw)
    if avail_w <= 0:
        return False
    est_w = len(txt) * font_size * 0.52
    if est_w > avail_w + 2.0:
        fails.append(
            f"FAIL {loc} | text label '{short_snippet(txt)}' (~{round(est_w)}px) wider than container "
            f"'{parent.get('name') or 'parent'}' ({round(avail_w)}px) "
            "| FIX: widen container, shorten label, or allow multi-line wrapping"
        )
        return True
    return False


def check_pill_warning(
    loc: str,
    node: dict,
    bounds: tuple[float, float, float, float],
    had_fail: bool,
    warns: list[str],
) -> None:
    """Warn on oversized pill radii on multi-word filter tabs or secondary buttons."""
    if had_fail:
        return
    _, _, w, h = bounds
    if w <= 0 or h <= 0 or h > 80 or w > 400:
        return
    radius = node_corner_radius(node)
    if radius < (min(w, h) / 2.0) - 0.5:
        return
    texts = collect_visible_text(node)
    joined = " ".join(texts).strip()
    words = [tok for tok in re.split(r"\s+", joined) if tok]
    if len(words) < 2:
        return
    name = str(node.get("name") or "")
    if not CONTROL_NAME_RE.search(name):
        return
    warns.append(
        f"WARN {loc} | oversized pill radius ({round(radius)}px on {round(w)}x{round(h)}px) on multi-word control "
        f"'{short_snippet(joined)}' | FIX: use a standard control radius (8-12px) instead of full pill shape"
    )


def walk_frame(
    viewport_name: str,
    frame_bounds: tuple[float, float, float, float],
    node: dict,
    parent: dict | None,
    parent_bounds: tuple[float, float, float, float] | None,
    path_parts: list[str],
    ancestors: list[str],
    fails: list[str],
    warns: list[str],
    records: list[dict],
) -> bool:
    """Walk a viewport tree checking geometry, text copy rules, and collecting craft records."""
    if not is_visible(node):
        return False
    parent_origin = (parent_bounds[0], parent_bounds[1]) if parent_bounds is not None else None
    bounds = resolve_bounds(node, parent_origin)
    node_name = str(node.get("name") or "")
    if bounds is None:
        child_had_fail = False
        next_ancestors = [*ancestors, node_name]
        for child in node.get("children") or []:
            if not isinstance(child, dict):
                continue
            c_fail = walk_frame(
                viewport_name,
                frame_bounds,
                child,
                parent,
                parent_bounds,
                [*path_parts, node_label(child)],
                next_ancestors,
                fails,
                warns,
                records,
            )
            child_had_fail = child_had_fail or c_fail
        return child_had_fail

    fx, fy, fw, fh = frame_bounds
    nx, ny, nw, nh = bounds
    loc = "/".join([viewport_name, *path_parts]) if path_parts else viewport_name
    node_type = str(node.get("type") or "").upper()
    node_had_fail = False

    if parent is not None and parent_bounds is not None:
        px, py, pw, ph = parent_bounds
        if nx + nw > fx + fw + TOLERANCE_PX or nx < fx - TOLERANCE_PX:
            fails.append(
                f"FAIL {loc} | horizontal overflow (x={round(nx - fx)}..{round(nx + nw - fx)}px outside "
                f"{viewport_name} width {round(fw)}px) | FIX: constrain width or reflow element inside {round(fw)}px"
            )
            node_had_fail = True
        elif len(path_parts) > 1 and pw > 0 and ph > 0:
            if (
                nx + nw > px + pw + TOLERANCE_PX
                or nx < px - TOLERANCE_PX
                or ny + nh > py + ph + TOLERANCE_PX
                or ny < py - TOLERANCE_PX
            ):
                pname = str(parent.get("name") or "parent")
                fails.append(
                    f"FAIL {loc} | child overflows/clips parent '{pname}' "
                    f"(child {round(nw)}x{round(nh)}px at +{round(nx - px)},+{round(ny - py)} in {round(pw)}x{round(ph)}px) "
                    f"| FIX: resize child or enlarge '{pname}' container"
                )
                node_had_fail = True

        txt = node_text(node)
        if node_type == "TEXT" or txt:
            if check_text_fit(loc, node, bounds, parent, parent_bounds, fails):
                node_had_fail = True
            if EM_DASH_RE.search(txt):
                fails.append(
                    f"FAIL {loc} | em-dash '\u2014' in visible UI text '{short_snippet(txt)}' "
                    "| FIX: replace em-dash with a comma, period, or parentheses (copy-and-mock.md)"
                )
                node_had_fail = True
            if PLACEHOLDER_CREDIT_RE.search(txt):
                fails.append(
                    f"FAIL {loc} | placeholder credit text '{short_snippet(txt)}' "
                    "| FIX: replace with exact 'Photo by <creator> (<licence>)' from CREDITS.md (design-craft.md)"
                )
                node_had_fail = True

    rec = {
        "loc": loc,
        "node": node,
        "name": node_name,
        "type": node_type,
        "bounds": bounds,
        "ancestors": ancestors,
        "text": node_text(node),
        "images": extract_image_ids(node),
        "pill_warn_suppressed": False,
    }
    records.append(rec)

    next_ancestors = [*ancestors, node_name]
    child_had_fail = False
    for child in node.get("children") or []:
        if not isinstance(child, dict):
            continue
        c_fail = walk_frame(
            viewport_name,
            frame_bounds,
            child,
            node,
            bounds,
            [*path_parts, node_label(child)],
            next_ancestors,
            fails,
            warns,
            records,
        )
        child_had_fail = child_had_fail or c_fail

    rec["had_fail"] = node_had_fail or child_had_fail
    return node_had_fail or child_had_fail


def check_hero_eyebrow_pills(frame_bounds: tuple[float, float, float, float], records: list[dict], fails: list[str]) -> None:
    """Flag decorative pill/badge containers directly above a hero heading."""
    _, fy, _, fh = frame_bounds
    headings = []
    for rec in records:
        if rec["type"] != "TEXT" and not rec["text"]:
            continue
        txt = rec["text"].strip()
        if not txt:
            continue
        font_size = num(rec["node"].get("fontSize"))
        in_hero = any(HERO_NAME_RE.search(a) for a in [*rec["ancestors"], rec["name"]])
        _, ny, _, _ = rec["bounds"]
        near_top = (ny - fy) < max(fh * 0.5, 420.0)
        is_heading = (in_hero and (HEADING_NAME_RE.search(rec["name"]) or font_size >= 24)) or (near_top and font_size >= 30)
        if is_heading:
            headings.append(rec)

    flagged: set[str] = set()
    for heading in headings:
        hx, hy, hw, _ = heading["bounds"]
        for cand in records:
            if cand is heading or cand["loc"] in flagged:
                continue
            cx, cy, cw, ch = cand["bounds"]
            if cw <= 0 or ch <= 0 or ch > 48:
                continue
            # Must sit directly above the heading and overlap horizontally
            gap = hy - (cy + ch)
            if gap < -4.0 or gap > 56.0:
                continue
            if cx + cw <= hx or cx >= hx + hw:
                continue
            radius = node_corner_radius(cand["node"])
            is_pill_shape = radius >= (min(cw, ch) / 2.0) - 0.5
            is_named_pill = bool(EYEBROW_NAME_RE.search(cand["name"])) and radius >= 6.0
            if not (is_pill_shape or is_named_pill):
                continue
            if not collect_visible_text(cand["node"]):
                continue
            flagged.add(cand["loc"])
            cand["pill_warn_suppressed"] = True
            fails.append(
                f"FAIL {cand['loc']} | decorative hero eyebrow pill above hero heading '{short_snippet(heading['text'])}' "
                "| FIX: remove decorative hero eyebrow pill above heading; lead directly with the heading or plain text (design-craft.md)"
            )


def check_duplicate_hero_photos(records: list[dict], fails: list[str]) -> None:
    """Flag reuse of a hero image hash/src on a secondary card within the same viewport."""
    hero_images: dict[str, str] = {}
    for rec in records:
        if not rec["images"]:
            continue
        chain = " ".join([*rec["ancestors"], rec["name"]])
        if HERO_NAME_RE.search(chain) and not CARD_NAME_RE.search(rec["name"]):
            for img_id in rec["images"]:
                hero_images.setdefault(img_id, rec["loc"])

    if not hero_images:
        return

    for rec in records:
        if not rec["images"]:
            continue
        chain = " ".join([*rec["ancestors"], rec["name"]])
        if not CARD_NAME_RE.search(chain):
            continue
        for img_id in rec["images"]:
            if img_id in hero_images and hero_images[img_id] != rec["loc"]:
                fails.append(
                    f"FAIL {rec['loc']} | duplicate hero photo '{img_id}' reused on card '{rec['name']}' "
                    "| FIX: assign a distinct photo to each card slot instead of repeating the hero photo (design-craft.md)"
                )


def discover_credits_path(design_path: Path, explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit
    for candidate in (design_path.parent / "CREDITS.md", design_path.parent / "assets" / "images" / "CREDITS.md"):
        if candidate.is_file():
            return candidate
    return None


def parse_credits_md(credits_path: Path, fails: list[str]) -> list[dict]:
    """Parse CREDITS.md pipe-table rows requiring CC BY or CC BY-SA UI attribution."""
    if not credits_path.is_file():
        fails.append(f"FAIL {credits_path} | credits manifest not found | FIX: pass a valid CREDITS.md path")
        return []
    sz = credits_path.stat().st_size
    if sz > MAX_BYTES:
        fails.append(f"FAIL {credits_path}:1 | CREDITS.md is {sz} bytes, too large to scan | FIX: split or trim CREDITS.md")
        return []
    entries: list[dict] = []
    for raw in credits_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line.startswith("|") or re.match(r"^\|\s*:?-{2,}", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4 or (cells[0].lower() == "file" and cells[2].lower() == "creator"):
            continue
        file_name, creator, licence = cells[0], cells[2], cells[3]
        up = licence.upper()
        if not file_name or up.startswith(("CC0", "PDM")) or "PUBLIC DOMAIN" in up:
            continue
        if not re.search(r"\bBY(?:-SA)?\b", up):
            continue
        entries.append(
            {
                "file": file_name,
                "creator": clean_credit_text(creator),
                "licence": clean_credit_text(licence),
            }
        )
    return entries


def check_credits_attribution(design_path: Path, credits_path: Path | None, all_texts: list[str], fails: list[str]) -> None:
    resolved = discover_credits_path(design_path, credits_path)
    if resolved is None:
        return
    entries = parse_credits_md(resolved, fails)
    if not entries:
        return
    norm_canvas = re.sub(r"\s+", " ", " ".join(all_texts)).strip().lower()
    for entry in entries:
        expected = f"Photo by {entry['creator']} ({entry['licence']})"
        if expected.lower() not in norm_canvas:
            fails.append(
                f"FAIL {design_path.name} | missing canvas credit for '{entry['file']}' ({entry['creator']}, {entry['licence']}) "
                f"| FIX: add '{expected}' visibly on the design canvas (from {resolved.name})"
            )


def check_document(design_path: Path, credits_path: Path | None = None) -> tuple[list[str], list[str]]:
    fails: list[str] = []
    warns: list[str] = []

    if not design_path.is_file():
        fails.append(f"FAIL {design_path} | design document not found | FIX: pass a valid exported design JSON file")
        return fails, warns
    sz = design_path.stat().st_size
    if sz > MAX_BYTES:
        fails.append(f"FAIL {design_path} | file is {sz} bytes, too large to scan | FIX: export the relevant page or frames")
        return fails, warns

    try:
        data = json.loads(design_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fails.append(f"FAIL {design_path} | invalid JSON ({exc}) | FIX: export a valid JSON design document")
        return fails, warns

    frames = extract_viewport_frames(data)
    if not frames:
        fails.append(f"FAIL {design_path} | no viewport frames found | FIX: include top-level frames under pages[].children or frames[]")
        return fails, warns

    all_texts: list[str] = []
    checked_frames = 0
    for frame in frames:
        fbounds = resolve_bounds(frame, None)
        if fbounds is None:
            continue
        checked_frames += 1
        vname = str(frame.get("name") or frame.get("id") or "Frame").strip()
        records: list[dict] = []
        walk_frame(vname, fbounds, frame, None, None, [], [], fails, warns, records)
        check_hero_eyebrow_pills(fbounds, records, fails)
        check_duplicate_hero_photos(records, fails)
        for rec in records[1:]:
            if rec["text"]:
                all_texts.append(rec["text"])
            if not rec["pill_warn_suppressed"]:
                check_pill_warning(rec["loc"], rec["node"], rec["bounds"], rec["had_fail"], warns)

    if checked_frames == 0:
        fails.append(
            f"FAIL {design_path} | no sized viewport frames found "
            "| FIX: include width/height or absoluteBounds on top-level frames"
        )
        return fails, warns

    check_credits_attribution(design_path, credits_path, all_texts, fails)
    return fails, warns


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check exported JSON design documents for layout and craft defects.")
    parser.add_argument("design", help="Path to exported design JSON (.figcraft / inspect_document / frames)")
    parser.add_argument("--credits", help="Optional path to CREDITS.md manifest")
    args = parser.parse_args(argv)

    design_path = Path(args.design)
    credits_path = Path(args.credits) if args.credits else None
    fails, warns = check_document(design_path, credits_path)

    for line in warns:
        print(line)
    for line in fails:
        print(line)
    print("OK" if not fails else f"FAILED {len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
