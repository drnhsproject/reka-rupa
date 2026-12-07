#!/usr/bin/env python3
"""Fetch free, commercial-licence reference photos from Openverse without an API key.

Usage: fetch-images.py <query> --out <dir> [--count 3] [--min-width 800] [--dry-run]
Queries Openverse (license_type=commercial), checks magic bytes and a 5 MB limit,
skips existing files without overwriting, and writes CREDITS.md in <dir>.
Failure lines: FAIL <what> | FIX: <what to do>. Last line: OK or FAILED n.
"""
import argparse
import functools
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://api.openverse.org/v1/images/"
TIMEOUT_SEC = 15
MAX_BYTES = 5 * 1024 * 1024
USER_AGENT = "reka-rupa-fetch-images/1.0"


def fail_exit(what: str, fix: str) -> int:
    print(f"FAIL {what} | FIX: {fix}")
    print("FAILED 1")
    return 1


def detect_ext(data: bytes) -> str:
    """Return image extension from magic bytes, or empty string if unknown."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ""


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "photo"


@functools.lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not ssl.get_default_verify_paths().cafile and Path("/etc/ssl/cert.pem").is_file():
        ctx.load_verify_locations(cafile="/etc/ssl/cert.pem")
    return ctx


def is_http_url(url: str) -> bool:
    return urllib.parse.urlsplit(url).scheme.lower() in ("http", "https")


def fetch_json(url: str) -> dict:
    if not is_http_url(url):
        raise ValueError("unsupported URL scheme")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC, context=ssl_context()) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def download_image(url: str) -> bytes:
    if not is_http_url(url):
        raise ValueError("unsupported URL scheme")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC, context=ssl_context()) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("file exceeds 5 MB limit")
    return data


def format_licence(item: dict) -> str:
    lic = str(item.get("license") or "unknown").upper()
    ver = str(item.get("license_version") or "").strip()
    return f"CC {lic} {ver}".strip() if lic not in ("CC0", "PDM") else lic


def write_credits(out_dir: Path, entries: list) -> None:
    credits_path = out_dir / "CREDITS.md"
    header = "# Image Credits\n\nPlaceholder reference photos. Confirm licences before launch.\n\n"
    if credits_path.is_file():
        existing = credits_path.read_text(encoding="utf-8", errors="replace").rstrip() + "\n"
    else:
        existing = header + "| File | Title | Creator | Licence | Source |\n|---|---|---|---|---|\n"
    rows = []
    for file_name, title, creator, licence, source in entries:
        safe = lambda s: str(s).replace("|", "/").replace("\n", " ").strip() or "Unknown"
        rows.append(f"| {safe(file_name)} | {safe(title)} | {safe(creator)} | {safe(licence)} | {safe(source)} |")
    credits_path.write_text(existing + "\n".join(rows) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch commercial-licence reference photos from Openverse.")
    parser.add_argument("query", help="Search keywords")
    parser.add_argument("--out", required=True, help="Output directory for images and CREDITS.md")
    parser.add_argument("--count", type=int, default=3, help="Number of photos to fetch (default: 3)")
    parser.add_argument("--min-width", type=int, default=800, help="Minimum image width in pixels (default: 800)")
    parser.add_argument("--dry-run", action="store_true", help="List chosen photo URLs without writing files")
    args = parser.parse_args()

    if args.count < 1:
        return fail_exit("count must be at least 1", "pass --count 1 or higher")
    if not args.query.strip():
        return fail_exit("empty query", "pass search keywords such as \"coffee shop\"")

    params = urllib.parse.urlencode({
        "q": args.query.strip(),
        "license_type": "commercial",
        "page_size": max(args.count * 4, 20),
    })
    search_url = f"{API_URL}?{params}"
    try:
        payload = fetch_json(search_url)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return fail_exit("Openverse rate limit reached (HTTP 429)", "wait briefly and retry, or keep neutral placeholder boxes")
        return fail_exit(f"Openverse returned HTTP {exc.code}", "retry later or keep neutral placeholder boxes")
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return fail_exit(f"network or source error ({exc})", "check network connection or keep neutral placeholder boxes")

    results = payload.get("results") or []
    candidates = [
        r for r in results
        if isinstance(r, dict) and r.get("url") and is_http_url(r["url"]) and (r.get("width") or 0) >= args.min_width
    ]
    if not candidates:
        return fail_exit(
            f"no commercial-licence photos found for '{args.query}' (min-width {args.min_width})",
            "try broader keywords or lower --min-width, or keep neutral placeholder boxes",
        )

    if args.dry_run:
        for item in candidates[: args.count]:
            title = str(item.get("title") or "Untitled").strip()
            licence = format_licence(item)
            print(f"DRY-RUN {item['url']} ({title} | {licence})")
        print("OK")
        return 0

    out_dir = Path(args.out)
    slug = slugify(args.query)
    saved_entries = []
    idx = 0
    for item in candidates:
        if idx >= args.count:
            break
        existing = next(
            (out_dir / f"{slug}-{idx + 1}{e}" for e in (".jpg", ".png", ".webp") if (out_dir / f"{slug}-{idx + 1}{e}").exists()),
            None,
        )
        if existing is not None:
            idx += 1
            print(f"SKIP {existing} (already exists)")
            continue
        try:
            data = download_image(item["url"])
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
            continue
        ext = detect_ext(data)
        if not ext:
            continue
        idx += 1
        filename = f"{slug}-{idx}{ext}"
        dest = out_dir / filename
        out_dir.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        title = item.get("title") or "Untitled"
        creator = item.get("creator") or "Unknown"
        licence = format_licence(item)
        source = item.get("foreign_landing_url") or item["url"]
        saved_entries.append((filename, title, creator, licence, source))
        print(f"SAVED {dest} ({title} | {creator} | {licence})")

    if idx == 0:
        return fail_exit(
            f"no valid images downloaded for '{args.query}'",
            "try broader keywords or keep neutral placeholder boxes",
        )
    if saved_entries:
        write_credits(out_dir, saved_entries)
        print(f"CREDITS {out_dir / 'CREDITS.md'}")
    if idx < args.count:
        print(f"WARN saved {idx} of {args.count} requested photos")
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
