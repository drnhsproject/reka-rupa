#!/usr/bin/env python3
"""Check a built web folder for the mechanical rules of references/web-standards.md and anti-AI-slop rules.

Usage: check-web.py <folder> [--tokens <file>]...
Scans *.html and *.css (not node_modules, .git, dist, build). Checks: inline style="...", px in layout
properties (css and <style> blocks) and in Tailwind arbitrary values, <img> without
alt/width/height, missing local image files, remote images, generic/filename alt text,
loading="lazy" on the first image, placeholder copy (Lorem ipsum, John Doe, Test 123,
example@email.com), decorative emoji in visible UI text, em-dashes in visible UI text,
objective badge slop (pulsing dots in badges/pills, decorative hero eyebrow pills before <h1>),
bilingual high-confidence AI copy clichés, purple-to-blue gradient washes, excessive glassmorphism
blur (>2 blurred surfaces per page), href="#", not exactly one <h1>, a missing <title>,
CREDITS.md UI attribution for CC BY/CC BY-SA images, and motion:
`transition: all` / `transition-all`, a transition or animation on a layout property, and
animation (@keyframes, animation:) with no prefers-reduced-motion in the folder, and an
animate-* class without motion-safe:/motion-reduce:. Media-query widths must be rem or em (px is flagged, as in
web-standards.md), also Tailwind min-[..px]: and max-[..px]: variants. Hairlines
(borders, outlines), shadows, 0px and 1px are allowed. A raw colour (#hex, rgb(), hsl()) in
a declaration, or in a Tailwind class such as bg-[#fff], is flagged unless the line defines a
custom property (--name: value); --tokens <file> skips that file's colours (your token file).
A file over 2 MB is not scanned (FAIL line). Failure lines: FAIL <file>:<line> | <what is wrong> | FIX: <what to do>. Last line: OK or FAILED n.
A FAIL that the design source or the project forces is reported in the differences table, not fixed.
"""
import bisect
import html
import os
import re
import sys
from pathlib import Path

PX_PROP = re.compile(
    r"(?<![\w-])(margin|padding|gap|row-gap|column-gap|font-size|line-height|width|height|"
    r"min-width|max-width|min-height|max-height|border-radius|top|left|right|bottom)[\w-]*"
    r"\s*:\s*([^;{}]*)"
)
PX_VALUE = re.compile(r"(-?\d*\.?\d+)px")
MEDIA = re.compile(r"@media[^{]*")
TW_VARIANT = re.compile(r"(?<![\w-])((?:min|max)-\[(-?\d*\.?\d+)px\]):")
TW_ARB = re.compile(r"\[(-?\d*\.?\d+)px\]")
TW_PREFIX = re.compile(r"(?:[\w-]+:)*-?(?:m|p|gap|w|h|text|min-w|max-w|min-h|max-h|top|left|right|bottom|[mp][xytblr])-")
TOKEN = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_:-")
IMG_START = re.compile(r"<img\b", re.I)
MAX_BYTES = 2_000_000
COMMENT_LEAD = re.compile(r"^(?:/\*.*?\*/\s*)+")
DECL = re.compile(r"([\w-]+)\s*:\s*([^;{}]*)")
RAW = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(")
TW_COLOUR = re.compile(r"(?:bg|text|border|fill|stroke|from|to|via|ring|shadow|outline|decoration|accent|caret)-\[[^\]]{0,80}\]")
NOT_COLOUR = re.compile(r"url\([^)]*\)|\"[^\"]*\"|'[^']*'")
_LAYOUT = r"(?:(?:min-|max-)?(?:width|height)|top|left|right|bottom|margin(?:-[a-z]+)*|padding(?:-[a-z]+)*)"
MOTION_ALL = re.compile(r"(?<![\w-])transition(?:-property)?\s*:[^;{}]*(?<![\w-])all(?![\w-])", re.I)
MOTION_LAYOUT = re.compile(
    rf"(?<![\w-])transition(?:-property)?\s*:[^;{{}}]*(?<![\w-])({_LAYOUT})(?![\w-])", re.I
)
TW_TRANSITION_ALL = re.compile(r"(?<![\w-])(?:[\w-]+:)*transition-all(?![\w-])")
TW_TRANSITION_LAYOUT = re.compile(rf"(?<![\w-])(?:[\w-]+:)*transition-\[[^\]]*(?<![\w-])({_LAYOUT})(?![\w-])[^\]]*\]")
CSS_ANIM = re.compile(r"@keyframes\b|(?<![\w-])animation\s*:", re.I)
TW_ANIM = re.compile(r"(?<![\w-])((?:[\w\[\]-]+:)*)animate-([\w\[\]-]+)")
MOTION_GUARD = re.compile(r"prefers-reduced-motion", re.I)
FIX_COLOUR = "use a token (var(--...)) or propose a new token"
IMG_REMOTE_SRC = re.compile(r"\ssrc\s*=\s*[\"'](https?://[^\"']+)[\"']", re.I)
IMG_SRC = re.compile(r"\ssrc\s*=\s*[\"']([^\"']+)[\"']", re.I)
IMG_REMOTE_SRCSET = re.compile(r"\ssrcset\s*=\s*[\"'][^\"']*(https?://[^\s,\"']+)", re.I)
CSS_REMOTE_URL = re.compile(
    r"(?<![\w-])(?:background(?:-image)?|list-style(?:-image)?|border-image(?:-source)?|"
    r"(?:-webkit-)?mask(?:-image)?|content|cursor)\s*:[^;{}]*url\(\s*[\"']?(https?://[^)\"'\s]+)[\"']?\s*\)",
    re.I,
)
FIX_REMOTE_IMG = "fetch the image with scripts/fetch-images.py and use the local path"
PLACEHOLDER_TEXT = re.compile(r"\b(?:lorem\s+ipsum|john\s+doe|test\s+123)\b|example@email\.com", re.I)
IMG_ALT = re.compile(r"""\salt\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
GENERIC_ALT = re.compile(r"^(?:image|img|logo|photo|picture|icon|placeholder|banner|avatar)$", re.I)
FILENAME_ALT = re.compile(r"\.(?:jpe?g|png|webp|gif|svg|avif)$", re.I)
DECORATIVE_EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2728]")
EM_DASH = re.compile(r"\u2014|&mdash;|&#0*8212;|&#x0*2014;", re.I)
CLASS_ATTR = re.compile(r"""(?:^|\s)class\s*=\s*(?:"([^"]{0,4000})"|'([^']{0,4000})')""", re.I)
BADGE_TOKEN = re.compile(r"(?:^|[-_])(?:badge|pill)(?:$|[-_])")
PULSE_DOT_SIZES = {"w-1", "w-1.5", "w-2", "w-2.5", "w-3", "h-1", "h-1.5", "h-2", "h-2.5", "h-3", "size-1", "size-1.5", "size-2", "size-2.5", "size-3", "dot"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BOUNDARY_CLOSE_TAGS = {"nav", "header", "aside", "footer", "section", "article", "form", "button"}
BADGE_ANCESTOR_TAGS = {"span", "div", "p", "a", "label"}
AI_COPY_CLICHE = re.compile(
    r"\bnot\s+(?:just|only|merely)\b[^.!?\n]{1,80}\b(?:it['’]s|it\s+is|but\s+also|but\s+a)\b"
    r"|\bbukan\s+(?:sekadar|sekedar|hanya|cuma)\b[^.!?\n]{1,80}\b(?:melainkan|tetapi|tapi)\b"
    r"|\b(?:delv(?:e|es|ed|ing)|supercharg(?:e|es|ed|ing)|revolutioniz(?:e|es|ed|ing)|game[\s-]changer)\b"
    r"|\b(?:revolusioner|mengubah\s+segalanya)\b",
    re.I,
)
TW_PURPLE_STOP = re.compile(r"^(?:from|via|to)-(?:purple|violet|fuchsia)(?:-\d+(?:/\d+)?)?$")
TW_BLUE_STOP = re.compile(r"^(?:from|via|to)-(?:blue|indigo|sky|cyan)(?:-\d+(?:/\d+)?)?$")
TW_BACKDROP_BLUR = re.compile(r"^backdrop-blur(?:-(?!none$|\[0(?:\.0+)?(?:px|rem|em)?\]$)[\w\[\].-]+)?$")
CSS_GRAD_START = re.compile(r"\b(?:linear|radial|conic)-gradient\(", re.I)
CSS_PURPLE_STOP = re.compile(
    r"\b(?:purple|violet|rebeccapurple|blueviolet|fuchsia|magenta)\b"
    r"|(?<![0-9a-f])#(?:7c3aed|6d28d9|8b5cf6|a855f7|9333ea|7e22ce|c084fc|a78bfa|d946ef|c026d3)\b"
    r"|\bhsla?\(\s*2[6-9]\d\b",
    re.I,
)
CSS_BLUE_STOP = re.compile(
    r"\b(?:blue|royalblue|dodgerblue|cornflowerblue|deepskyblue|cyan|indigo)\b"
    r"|(?<![0-9a-f])#(?:3b82f6|2563eb|1d4ed8|60a5fa|0ea5e9|0284c7|06b6d4|38bdf8|6366f1|4f46e5|4338ca|818cf8)\b"
    r"|\bhsla?\(\s*(?:19\d|2[0-4]\d|25[0-5])\b",
    re.I,
)
CSS_RULE_BLOCK = re.compile(r"\{([^{}]*)\}")
CSS_BACKDROP_BLUR = re.compile(
    r"(?<![\w-])(?:-webkit-)?backdrop-filter\s*:\s*[^;{}]*blur\(\s*(?!0(?:\.0+)?(?:px|rem|em)?\s*\))[^)]+\)",
    re.I,
)


_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def _blank_keep_newlines(s: str) -> str:
    return re.sub(r"[^\n]", " ", s)


def _scan_html(text: str, blank_tags: bool) -> str:
    """Blank comments, scripts, styles (and optionally tags) in one O(n) pass keeping newlines."""
    low, n, pos, out, has_gt = text.translate(_ASCII_LOWER), len(text), 0, [], True
    while pos < n:
        i = low.find("<", pos)
        if i < 0:
            out.append(text[pos:])
            break
        if i > pos:
            out.append(text[pos:i])
        if low.startswith("<!--", i):
            end = low.find("-->", i + 4)
            stop = (end + 3) if end >= 0 else n
            out.append(_blank_keep_newlines(text[i:stop]))
            pos = stop
            continue
        matched_block = False
        for tag in ("script", "style"):
            k = len(tag) + 1
            if low.startswith(f"<{tag}", i) and (i + k == n or low[i + k] in " \t\r\n/>"):
                gt = low.find(">", i + k) if has_gt else -1
                end = low.find(f"</{tag}", gt + 1) if gt >= 0 else -1
                gt2 = low.find(">", end + len(tag) + 2) if end >= 0 else -1
                stop = (gt2 + 1) if gt2 >= 0 else n
                out.append(_blank_keep_newlines(text[i:stop]))
                pos = stop
                matched_block = True
                break
        if matched_block:
            continue
        gt = low.find(">", i + 1) if has_gt else -1
        if gt >= 0:
            out.append(_blank_keep_newlines(text[i:gt + 1]) if blank_tags else text[i:gt + 1])
            pos = gt + 1
        else:
            has_gt = False
            nxt = [p for p in (low.find("<!--", i + 1), low.find("<script", i + 1), low.find("<style", i + 1)) if p >= 0]
            stop = min(nxt) if nxt else n
            out.append(text[i:stop])
            pos = stop
    return "".join(out)


def visible_html_text(text: str) -> str:
    """Blank scripts, styles, comments, and tags in one O(n) pass while preserving newlines."""
    return _scan_html(text, blank_tags=True)


def strip_non_html_blocks(text: str) -> str:
    """Blank comments, scripts, and styles in one O(n) pass while keeping HTML tags and newlines."""
    return _scan_html(text, blank_tags=False)


def iter_html_tags(markup: str):
    """Yield (start, end, is_close, is_self_close, tag_name, raw_tag) in linear time."""
    n, pos = len(markup), 0
    while pos < n:
        i = markup.find("<", pos)
        if i < 0:
            break
        j, quote, aborted = i + 1, None, False
        while j < n:
            if j - i > 16384:
                aborted = True
                break
            c = markup[j]
            if quote:
                if c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif c == ">":
                break
            elif c == "<":
                aborted = True
                break
            j += 1
        if j >= n and quote is None:
            break
        if aborted or j >= n or markup[j] != ">":
            pos = i + 1
            continue
        end = j + 1
        raw_tag = markup[i:end]
        k = i + 1
        is_close = k < j and markup[k] == "/"
        if is_close:
            k += 1
        while k < j and markup[k] in " \t\r\n":
            k += 1
        name_start = k
        while k < j and (markup[k].isalnum() or markup[k] in "_-"):
            k += 1
        tag_name = markup[name_start:k].translate(_ASCII_LOWER)
        if tag_name:
            is_self_close = (not is_close and markup[j - 1] == "/") or tag_name in VOID_TAGS
            yield i, end, is_close, is_self_close, tag_name, raw_tag
        pos = end


def extract_class_tokens(raw_tag: str) -> list:
    m = CLASS_ATTR.search(raw_tag)
    if not m:
        return []
    val = m.group(1) if m.group(1) is not None else m.group(2)
    return val.translate(_ASCII_LOWER).split()


def is_pill_or_badge_tokens(tokens: list) -> bool:
    for tok in tokens:
        base = tok.rsplit(":", 1)[-1]
        if base == "rounded-full" or BADGE_TOKEN.search(base):
            return True
    return False


def check_badge_and_tw_slop(rel: str, markup: str, line_of, fails: list) -> list:
    """Flag badge slop, purple-to-blue Tailwind gradients, and collect blurred surface line numbers."""
    badge_stack: list = []
    badge_counts: dict = {}
    badge_ancestor_depth = 0
    cand_stack: list = []
    cand_counts: dict = {}
    blur_lines: list = []
    prev_badge = None
    last_pos = 0
    for start, end, is_close, is_self_close, tag_name, raw_tag in iter_html_tags(markup):
        if prev_badge is not None and markup[last_pos:start].strip():
            prev_badge = None
        last_pos = end
        if is_close:
            if badge_counts.get(tag_name, 0) > 0:
                while badge_stack:
                    pop_tag, pop_ba = badge_stack.pop()
                    badge_counts[pop_tag] -= 1
                    badge_ancestor_depth -= int(pop_ba)
                    if pop_tag == tag_name:
                        break
            if cand_counts.get(tag_name, 0) > 0:
                prop_media = False
                while cand_stack:
                    pop_tag, cand_start, is_bp, has_media = cand_stack.pop()
                    cand_counts[pop_tag] -= 1
                    prop_media = prop_media or has_media
                    if pop_tag == tag_name:
                        if cand_stack and prop_media:
                            cand_stack[-1][3] = True
                        if is_bp and not prop_media:
                            prev_badge = cand_start
                        break
            if tag_name in BOUNDARY_CLOSE_TAGS:
                prev_badge = None
            continue
        tokens = extract_class_tokens(raw_tag)
        bases = [t.rsplit(":", 1)[-1] for t in tokens]
        base_set = set(bases)
        if any(b.startswith(("bg-gradient-to-", "bg-linear-to-")) for b in bases):
            if any(TW_PURPLE_STOP.match(b) for b in bases) and any(TW_BLUE_STOP.match(b) for b in bases):
                fails.append(
                    f"FAIL {rel}:{line_of(start)} | default purple-to-blue gradient wash "
                    "| FIX: use project surface tokens or a purposeful brand gradient (design-craft.md)"
                )
        if any(TW_BACKDROP_BLUR.match(b) for b in bases):
            blur_lines.append(line_of(start))
        is_bp = is_pill_or_badge_tokens(tokens)
        if tag_name in ("img", "button", "input"):
            prev_badge = None
            if cand_stack:
                cand_stack[-1][3] = True
        if tag_name == "h1" and prev_badge is not None:
            fails.append(
                f"FAIL {rel}:{line_of(prev_badge)} | decorative hero eyebrow pill before <h1> "
                "| FIX: remove decorative hero eyebrow pill above <h1>; lead directly with the heading or plain text (design-craft.md)"
            )
            prev_badge = None
        if tag_name in ("span", "i", "div", "em", "b", "svg"):
            if "animate-pulse" in base_set or "animate-ping" in base_set:
                self_dot = is_bp and bool(base_set & PULSE_DOT_SIZES)
                if badge_ancestor_depth > 0 or self_dot:
                    fails.append(
                        f"FAIL {rel}:{line_of(start)} | decorative pulsing dot in badge/pill "
                        "| FIX: remove animate-pulse/animate-ping from status dot (design-craft.md)"
                    )
        if not is_self_close:
            is_ba = is_bp and tag_name in BADGE_ANCESTOR_TAGS
            badge_stack.append((tag_name, is_ba))
            badge_counts[tag_name] = badge_counts.get(tag_name, 0) + 1
            badge_ancestor_depth += int(is_ba)
            if tag_name in ("span", "p", "div", "a"):
                cand_stack.append([tag_name, start, is_bp, False])
                cand_counts[tag_name] = cand_counts.get(tag_name, 0) + 1
    return blur_lines


def iter_css_gradients(bare: str):
    """Yield (start, gradient_text) in O(n) via balanced parenthesis scanning."""
    n, pos = len(bare), 0
    while pos < n:
        m = CSS_GRAD_START.search(bare, pos)
        if not m:
            break
        i, depth, quote = m.end(), 1, None
        while i < n and depth > 0:
            c = bare[i]
            if quote:
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif c in ";{}":
                break
            i += 1
        if depth == 0:
            yield m.start(), bare[m.start():i]
        pos = i


def check_blur_cap(rel: str, blur_lines: list, fails: list) -> None:
    if len(blur_lines) > 2:
        blur_lines.sort()
        fails.append(
            f"FAIL {rel}:{blur_lines[2]} | excessive glassmorphism ({len(blur_lines)} blurred surfaces; max 2) "
            "| FIX: keep backdrop blur to at most two accent surfaces per page (design-craft.md)"
        )


def parse_credits_md(credits_path: Path, root: Path, root_real: Path, fails: list) -> list:
    """Parse CREDITS.md pipe-table rows requiring CC BY or CC BY-SA UI attribution."""
    if not credits_path.resolve().is_relative_to(root_real) or not credits_path.is_file():
        return []
    credits_rel = credits_path.relative_to(root).as_posix()
    sz = credits_path.stat().st_size
    if sz > MAX_BYTES:
        fails.append(f"FAIL {credits_rel}:1 | CREDITS.md is {sz} bytes, too large to scan | FIX: split or trim CREDITS.md")
        return []
    entries = []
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
        resolved = (credits_path.parent / file_name).resolve()
        if not resolved.is_relative_to(root_real):
            continue
        entries.append({
            "file": file_name,
            "creator": creator,
            "licence": licence,
            "resolved": resolved,
            "credits_rel": credits_rel,
        })
    return entries


def raw_colours(value: str) -> list:
    """Raw colours in a value. rgb()/hsl() whose arguments start with var() are token colours."""
    value = NOT_COLOUR.sub("", value)
    found = []
    for c in RAW.finditer(value):
        if not c.group(0).startswith("#") and value[c.end():].lstrip().startswith("var("):
            continue  # hsl(var(--x)), rgb(var(--x) / .5): the colour comes from a token
        found.append(value[c.start():c.start() + 9].strip())
    return found


def line_finder(text: str):
    breaks = [i for i, c in enumerate(text) if c == "\n"]
    return lambda pos: bisect.bisect_left(breaks, pos) + 1


def tw_px(text: str):
    """Yield (position, token, px) for classes such as md:w-[350px], found without backtracking."""
    for m in TW_ARB.finditer(text):
        i = j = m.start()
        while j > 0 and text[j - 1] in TOKEN and i - j < 200:
            j -= 1
        if i - j < 200 and TW_PREFIX.fullmatch(text[j:i]):
            yield j, text[j:m.end()], m.group(1)


def style_blocks(text: str):
    """Yield (offset, css) for each <style> block; an unclosed block ends the search."""
    low, pos = text.translate(_ASCII_LOWER), 0
    while True:
        a = low.find("<style", pos)
        gt = low.find(">", a) if a >= 0 else -1
        end = low.find("</style", gt) if gt >= 0 else -1
        if end < 0:
            return
        yield gt + 1, text[gt + 1:end]
        pos = end


def find_imgs(text: str):
    """Yield (position, tag) for each <img> tag in one pass over the text."""
    pos = 0
    while True:
        m = IMG_START.search(text, pos)
        if not m:
            return
        i, quote = m.end(), None
        while i < len(text):
            c = text[i]
            if quote:
                if c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif c in "<>":
                break
            i += 1
        end = i + 1 if i < len(text) and text[i] == ">" else i
        yield m.start(), text[m.start():end]
        pos = max(end, m.end())


def rem(px: str) -> str:
    v = float(px) / 16
    return f"{v:g}rem"


def check_css(rel: str, text: str, base: int, fails: list, colour: bool = True, blur_lines: list = None) -> None:
    lines = text.splitlines()
    brace_next, cur = [False] * len(lines), False  # does the next non-blank line start with "{"?
    for i in range(len(lines) - 1, -1, -1):
        brace_next[i] = cur
        code = COMMENT_LEAD.sub("", lines[i].strip())  # blank and comment-only lines are skipped
        if code:
            cur = code.startswith("{")
    bare = re.sub(r"/\*.*?\*/", lambda c: re.sub(r"[^\n]", " ", c.group(0)), text, flags=re.S)  # comments blanked, lines kept
    for rx, what in ((MOTION_ALL, None), (MOTION_LAYOUT, "layout")):
        for m in rx.finditer(bare):  # whole text, so a declaration may span lines
            n = base + bare.count("\n", 0, m.start())
            if what is None:
                fails.append(f"FAIL {rel}:{n} | 'transition: all' | FIX: list the properties, transform and opacity only (micro-interactions.md)")
            else:
                fails.append(f"FAIL {rel}:{n} | '{m.group(1)}' is animated | FIX: animate transform or opacity instead (micro-interactions.md)")
    for m in CSS_REMOTE_URL.finditer(bare):
        n = base + bare.count("\n", 0, m.start())
        fails.append(f"FAIL {rel}:{n} | remote url({m.group(1)}) in CSS | FIX: {FIX_REMOTE_IMG}")
    css_line_of = line_finder(bare)
    for start, grad in iter_css_gradients(bare):
        if CSS_PURPLE_STOP.search(grad) and CSS_BLUE_STOP.search(grad):
            n = base + css_line_of(start) - 1
            fails.append(
                f"FAIL {rel}:{n} | default purple-to-blue gradient wash in CSS "
                "| FIX: use project surface tokens or a purposeful brand gradient (design-craft.md)"
            )
    if blur_lines is not None:
        for bm in CSS_RULE_BLOCK.finditer(bare):
            inner = bm.group(1)
            m_blur = CSS_BACKDROP_BLUR.search(inner)
            if m_blur:
                blur_lines.append(base + css_line_of(bm.start(1) + m_blur.start()) - 1)
    for n, ln in enumerate(lines, base):
        for q in MEDIA.finditer(ln):
            for v in PX_VALUE.finditer(q.group(0)):
                if abs(float(v.group(1))) > 1:
                    fails.append(f"FAIL {rel}:{n} | media query uses {v.group(0)} | FIX: write {rem(v.group(1))} (px / 16)")
        ln = MEDIA.sub("", ln)
        if colour:
            for d in DECL.finditer(ln):
                if d.group(1).startswith("--") or ln[d.end():d.end() + 1] == "{" or (
                    not ln[d.end():].strip() and brace_next[n - base]
                ):
                    continue  # a custom property, or a selector such as a:not(#id)
                for shown in raw_colours(d.group(2)):
                    fails.append(f"FAIL {rel}:{n} | raw colour {shown} in '{d.group(1)}' | FIX: {FIX_COLOUR}")
        for m in PX_PROP.finditer(ln):
            for v in PX_VALUE.finditer(m.group(2)):
                if abs(float(v.group(1))) <= 1:
                    continue
                fails.append(f"FAIL {rel}:{n} | '{m.group(1)}' uses {v.group(0)} | FIX: write {rem(v.group(1))} (px / 16)")


def main() -> int:
    args, folder, tokens, i = sys.argv[1:], None, set(), 0
    while i < len(args):
        if args[i] == "--tokens" and i + 1 < len(args):
            tokens.add(Path(args[i + 1]).resolve())
            i += 2
        elif args[i].startswith("--") or folder is not None:
            folder = None
            break
        else:
            folder, i = args[i], i + 1
    if folder is None:
        print("FAIL usage | need one folder, and --tokens needs a file | FIX: check-web.py <folder> [--tokens <file>]")
        return 1
    root = Path(folder)
    if not root.is_dir():
        print(f"FAIL {root} | not a folder | FIX: pass the folder that holds index.html")
        return 1
    root_real = root.resolve()
    skip = {"node_modules", ".git", "dist", "build"}
    files = []
    credits_files = []
    for cur, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip]
        files += [Path(cur) / n for n in names if n.endswith((".html", ".css"))]
        credits_files += [Path(cur) / n for n in names if n == "CREDITS.md"]
    files.sort()
    credits_files.sort()
    fails: list = []
    n_html = n_css = n_img = 0
    anims, guarded = [], False
    html_pages = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        if f.stat().st_size > MAX_BYTES:
            n_html += f.suffix == ".html"
            fails.append(f"FAIL {rel}:1 | file is {f.stat().st_size} bytes, too large to scan | FIX: check it by hand or split it")
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        line_of = line_finder(text)
        guarded = guarded or bool(MOTION_GUARD.search(text))
        anims += [(rel, line_of(m.start())) for m in CSS_ANIM.finditer(text)]
        if f.suffix == ".css":
            n_css += 1
            css_blur_lines: list = []
            check_css(rel, text, 1, fails, f.resolve() not in tokens, css_blur_lines)
            check_blur_cap(rel, css_blur_lines, fails)
            continue
        n_html += 1
        colour = f.resolve() not in tokens
        visible = visible_html_text(text)
        markup = strip_non_html_blocks(text)
        page_blur_lines = check_badge_and_tw_slop(rel, markup, line_of, fails)
        for m in PLACEHOLDER_TEXT.finditer(visible):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | placeholder text '{m.group(0)}' | FIX: replace with realistic mock data (copy-and-mock.md)")
        for m in DECORATIVE_EMOJI.finditer(visible):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | decorative emoji '{m.group(0)}' in UI text | FIX: remove decorative emoji from UI text (copy-and-mock.md, design-craft.md)")
        for m in EM_DASH.finditer(visible):
            fails.append(
                f"FAIL {rel}:{line_of(m.start())} | em-dash '{m.group(0)}' in UI text "
                "| FIX: replace em-dash with a comma, period, or parentheses (copy-and-mock.md)"
            )
        for m in AI_COPY_CLICHE.finditer(visible):
            snippet = re.sub(r"\s+", " ", m.group(0)).strip()
            if len(snippet) > 60:
                snippet = snippet[:57] + "..."
            fails.append(
                f"FAIL {rel}:{line_of(m.start())} | AI cliche copy '{snippet}' "
                "| FIX: rewrite with concrete, specific UI copy (copy-and-mock.md)"
            )
        for m in re.finditer(r"\sstyle\s*=\s*[\"']", text):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | inline style attribute | FIX: move the value to a class; only a value set at run time may use element.style.setProperty")
        for m in TW_TRANSITION_ALL.finditer(text):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | class '{m.group(0)}' | FIX: name the properties, e.g. transition-[transform,opacity] (micro-interactions.md)")
        for m in TW_TRANSITION_LAYOUT.finditer(text):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | class '{m.group(0)}' animates '{m.group(1)}' | FIX: animate transform or opacity instead (micro-interactions.md)")
        for m in TW_ANIM.finditer(text):
            if m.group(2) != "none" and not re.search(r"motion-(?:safe|reduce):", m.group(1)):
                fails.append(f"FAIL {rel}:{line_of(m.start())} | class '{m.group(0)}' has no motion-safe: or motion-reduce: | FIX: write motion-safe:{m.group(0)}")
        for off, css in style_blocks(text):
            check_css(rel, css, line_of(off), fails, colour, page_blur_lines)
        check_blur_cap(rel, page_blur_lines, fails)
        if colour:
            for m in TW_COLOUR.finditer(text):
                if not raw_colours(m.group(0)):
                    continue
                fails.append(f"FAIL {rel}:{line_of(m.start())} | raw colour in class '{m.group(0)}' | FIX: {FIX_COLOUR}")
        for pos, token, px in tw_px(text):
            if abs(float(px)) > 1:
                fails.append(f"FAIL {rel}:{line_of(pos)} | '{token}' uses px | FIX: use [{rem(px)}] or a Tailwind scale class")
        for m in TW_VARIANT.finditer(text):
            if abs(float(m.group(2))) > 1:
                fails.append(f"FAIL {rel}:{line_of(m.start())} | '{m.group(1)}:' variant uses px | FIX: use [{rem(m.group(2))}] or a Tailwind breakpoint such as md:")
        imgs = list(find_imgs(text))
        n_img += len(imgs)
        local_imgs = []
        for i, (pos, tag) in enumerate(imgs):
            ln = line_of(pos)
            for attr in ("alt", "width", "height"):
                if not re.search(rf"\s{attr}\s*=", tag, re.I):
                    fails.append(f"FAIL {rel}:{ln} | <img> has no {attr} | FIX: add {attr}" + (" that describes the image" if attr == "alt" else " with the real size"))
            m_alt = IMG_ALT.search(tag)
            if m_alt:
                alt_val = (m_alt.group(1) if m_alt.group(1) is not None else m_alt.group(2)).strip()
                if alt_val and (GENERIC_ALT.fullmatch(alt_val) or FILENAME_ALT.search(alt_val)):
                    fails.append(f"FAIL {rel}:{ln} | generic or filename alt='{alt_val}' | FIX: describe what the image shows, or use alt=\"\" if decorative (web-standards.md)")
            if i == 0 and re.search(r"loading\s*=\s*[\"']lazy", tag, re.I):
                fails.append(f"FAIL {rel}:{ln} | the first image is lazy | FIX: remove loading=\"lazy\" from the image above the fold")
            remote = IMG_REMOTE_SRC.search(tag) or IMG_REMOTE_SRCSET.search(tag)
            if remote:
                fails.append(f"FAIL {rel}:{ln} | remote image '{remote.group(1)}' | FIX: {FIX_REMOTE_IMG}")
            else:
                m_src = IMG_SRC.search(tag)
                if m_src:
                    src = m_src.group(1).strip()
                    clean_src = src.split("?", 1)[0].split("#", 1)[0]
                    if clean_src and not clean_src.startswith(("data:", "blob:", "//")) and "{{" not in clean_src and "${" not in clean_src:
                        target = (root / clean_src.lstrip("/")) if clean_src.startswith("/") else (f.parent / clean_src)
                        target_real = target.resolve()
                        if not target_real.is_relative_to(root_real):
                            fails.append(f"FAIL {rel}:{ln} | local image '{src}' escapes folder root | FIX: keep image paths inside the web folder")
                        elif not target.is_file():
                            fails.append(f"FAIL {rel}:{ln} | missing local image '{src}' | FIX: save the image at '{src}' or fix the src path")
                        else:
                            local_imgs.append((target_real, ln))
        html_pages.append((rel, re.sub(r"\s+", " ", html.unescape(visible)).lower(), local_imgs))
        for m in re.finditer(r"href\s*=\s*[\"']#[\"']", text):
            fails.append(f"FAIL {rel}:{line_of(m.start())} | placeholder link href=\"#\" | FIX: point it to a real page or list it under Questions")
        h1 = len(re.findall(r"<h1\b", text, re.I))
        if h1 != 1:
            fails.append(f"FAIL {rel}:1 | {h1} <h1> found | FIX: keep exactly one <h1>")
        if not re.search(r"<title>\s*\S", text, re.I):
            fails.append(f"FAIL {rel}:1 | no <title> | FIX: add a <title> in <head>")
    if credits_files:
        credit_map = {}
        for cf in credits_files:
            for entry in parse_credits_md(cf, root, root_real, fails):
                credit_map[entry["resolved"]] = entry
        for rel, norm_visible, local_imgs in html_pages:
            for resolved_img, ln in local_imgs:
                entry = credit_map.get(resolved_img)
                if not entry:
                    continue
                creator_norm = re.sub(r"\s+", " ", entry["creator"]).strip().lower()
                licence_norm = re.sub(r"\s+", " ", entry["licence"]).strip().lower()
                if not creator_norm or creator_norm not in norm_visible or licence_norm not in norm_visible:
                    fails.append(
                        f"FAIL {rel}:{ln} | missing UI credit for '{entry['file']}' ({entry['creator']}, {entry['licence']}) "
                        f"| FIX: render 'Photo by {entry['creator']} ({entry['licence']})' visibly in HTML (from {entry['credits_rel']})"
                    )
    if not guarded:
        for rel, ln in anims:
            fails.append(f"FAIL {rel}:{ln} | animation with no reduced-motion guard in the folder | FIX: add a prefers-reduced-motion block (micro-interactions.md)")
    if n_html == 0:
        fails.append(f"FAIL {root} | no .html file found, nothing was checked | FIX: pass the folder that holds index.html")
    print(f"FILES {n_html} html, {n_css} css, {n_img} img")
    for line in fails:
        print(line)
    print("OK" if not fails else f"FAILED {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
