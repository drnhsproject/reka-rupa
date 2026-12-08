#!/usr/bin/env python3
"""Fetch free public-domain (CC0/PDM) reference photos from photos.json and Openverse without an API key.

Usage:
  fetch-images.py <query> --out <dir> [--count 3] [--min-width 800] [--orientation any|landscape|portrait|square] [--allow-attribution] [--dry-run]
  fetch-images.py --validate-catalog [--check-urls]
Checks curated photos.json first then Openverse (default license=cc0,pdm), excludes
non-CC0/PDM licences unless --allow-attribution enables commercial non-ND CC BY/SA,
checks magic bytes and a 5 MB limit, skips existing files without overwriting,
prints UI-CREDIT guidance, and writes CREDITS.md in <dir>.
Failure lines: FAIL <what> | FIX: <what to do>. Last line: OK or FAILED n.
"""
import argparse
import functools
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://api.openverse.org/v1/images/"
CATALOG_PATH = Path(__file__).resolve().parent / "photos.json"
TIMEOUT_SEC = 15
MAX_BYTES = 5 * 1024 * 1024
USER_AGENT = "reka-rupa-fetch-images/1.0 (https://github.com/drnhsproject/reka-rupa)"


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
    lic = clean_credit_text(item.get("license") or item.get("licence") or "unknown", fallback="unknown").upper()
    ver = clean_credit_text(item.get("license_version") or "", fallback="")
    if is_public_domain_licence(lic) or lic.startswith("CC "):
        return lic
    return f"CC {lic} {ver}".strip()


def is_nd_licence(licence: str) -> bool:
    """True when the licence forbids derivatives (e.g. CC BY-ND, CC BY-NC-ND)."""
    return bool(re.search(r"(?:^|[\s-])ND(?:\b|$)", str(licence).upper()))


def is_nc_licence(licence: str) -> bool:
    """True when the licence forbids commercial use (e.g. CC BY-NC, CC BY-NC-SA)."""
    return bool(re.search(r"(?:^|[\s-])NC(?:\b|$)", str(licence).upper()))


def is_public_domain_licence(licence: str) -> bool:
    """True only for non-restricted CC0 or Public Domain Mark (PDM) licences."""
    up = clean_credit_text(licence, fallback="").upper()
    if not up or is_nd_licence(up) or is_nc_licence(up):
        return False
    return bool(re.match(r"^(?:CC0|PDM|PUBLIC\s+DOMAIN(?:\s+MARK)?)(?:\s|$)", up))


def is_allowed_licence(licence: str, allow_attribution: bool = False) -> bool:
    """True when a licence satisfies the active CC0/PDM or commercial CC BY/SA opt-in policy."""
    if is_public_domain_licence(licence):
        return True
    if not allow_attribution:
        return False
    up = clean_credit_text(licence, fallback="").upper()
    if not up or is_nd_licence(up) or is_nc_licence(up):
        return False
    return bool(re.match(r"^(?:CC\s+)?BY(?:-SA)?(?:\s+\d+(?:\.\d+)*)?$", up))


def clean_credit_text(value: str, fallback: str = "Unknown") -> str:
    """Normalize pipe characters and whitespace so UI-CREDIT and CREDITS.md match verbatim."""
    return re.sub(r"\s+", " ", str(value or "").replace("|", "/")).strip() or fallback


def ui_credit_for(creator: str, licence: str) -> str:
    """Return a concise UI credit string for CC BY/SA licences, or 'none' for CC0/PDM."""
    lic = clean_credit_text(licence, fallback="unknown")
    if is_public_domain_licence(lic):
        return "none"
    who = clean_credit_text(creator, fallback="Unknown")
    return f"Photo by {who} ({lic})"


def orientation_of(width: int, height: int) -> str:
    """Classify image dimensions as landscape, portrait, or square."""
    if width <= 0 or height <= 0:
        return "unknown"
    if abs(width - height) <= max(width, height) * 0.1:
        return "square"
    return "landscape" if width > height else "portrait"


def load_curated(query: str, min_width: int, orientation: str, allow_attribution: bool = False) -> list:
    """Return matching entries from photos.json sorted by keyword relevance."""
    if not CATALOG_PATH.is_file():
        return []
    try:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    tokens = {t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2}
    if not tokens:
        return []
    scored = []
    for cat, items in catalog.items():
        if not isinstance(items, list):
            continue
        cat_tokens = set(re.split(r"[^a-z0-9]+", cat.lower()))
        for item in items:
            if not isinstance(item, dict) or not is_http_url(str(item.get("url") or "")):
                continue
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            ori = item.get("orientation") or orientation_of(w, h)
            if w < min_width or (orientation != "any" and ori != orientation):
                continue
            if not is_allowed_licence(format_licence(item), allow_attribution):
                continue
            hay = cat_tokens | {str(t).lower() for t in (item.get("tags") or [])}
            hay |= set(re.split(r"[^a-z0-9]+", str(item.get("title") or "").lower()))
            hits = len(tokens & hay)
            if hits > 0:
                scored.append((hits, {**item, "orientation": ori, "_origin": "curated"}))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored]


def fetch_openverse(query: str, count: int, min_width: int, orientation: str, allow_attribution: bool = False) -> list:
    """Query Openverse for CC0/PDM photos by default, or commercial non-ND with allow_attribution."""
    query_params = {
        "q": query.strip(),
        "page_size": max(count * 4, 20),
    }
    if allow_attribution:
        query_params["license_type"] = "commercial"
    else:
        query_params["license"] = "cc0,pdm"
    params = urllib.parse.urlencode(query_params)
    payload = fetch_json(f"{API_URL}?{params}")
    out = []
    for r in payload.get("results") or []:
        if not isinstance(r, dict) or not r.get("url") or not is_http_url(r["url"]):
            continue
        w, h = int(r.get("width") or 0), int(r.get("height") or 0)
        if w < min_width:
            continue
        ori = orientation_of(w, h)
        if orientation != "any" and ori != orientation:
            continue
        licence = format_licence(r)
        if not is_allowed_licence(licence, allow_attribution):
            continue
        out.append({
            "title": str(r.get("title") or "Untitled").strip(),
            "url": r["url"],
            "width": w,
            "height": h,
            "orientation": ori,
            "creator": str(r.get("creator") or "Unknown").strip(),
            "licence": licence,
            "source": r.get("foreign_landing_url") or r["url"],
            "_origin": "openverse",
        })
    return out


def write_credits(out_dir: Path, entries: list) -> None:
    credits_path = out_dir / "CREDITS.md"
    header = "# Image Credits\n\nPlaceholder reference photos. Confirm licences before launch.\n\n"
    if credits_path.is_file():
        existing = credits_path.read_text(encoding="utf-8", errors="replace").rstrip() + "\n"
    else:
        existing = header + "| File | Title | Creator | Licence | Source |\n|---|---|---|---|---|\n"
    rows = []
    for file_name, title, creator, licence, source in entries:
        rows.append(
            f"| {clean_credit_text(file_name)} | {clean_credit_text(title)} | {clean_credit_text(creator)} "
            f"| {clean_credit_text(licence)} | {clean_credit_text(source)} |"
        )
    credits_path.write_text(existing + "\n".join(rows) + "\n", encoding="utf-8")


def check_url_ok(url: str) -> tuple:
    """Verify HTTP(S) image URL is reachable and within MAX_BYTES using HEAD (fallback GET Range)."""
    for attempt in range(3):
        for method, extra in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"})):
            req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, **extra})
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT_SEC, context=ssl_context()) as resp:
                    status = getattr(resp, "status", 200)
                    if not (200 <= status < 300):
                        return False, f"HTTP {status}"
                    ct = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                    if ct and not ct.startswith("image/"):
                        return False, f"non-image Content-Type '{ct}'"
                    cl = resp.headers.get("Content-Length")
                    cr = resp.headers.get("Content-Range") or ""
                    total = None
                    if "/" in cr and cr.rsplit("/", 1)[-1].isdigit():
                        total = int(cr.rsplit("/", 1)[-1])
                    elif cl and cl.isdigit() and (method == "HEAD" or status == 200):
                        total = int(cl)
                    if total is not None and total > MAX_BYTES:
                        return False, f"file size {total} exceeds 5 MB limit"
                    return True, ""
            except urllib.error.HTTPError as exc:
                if exc.code in (405, 501) and method == "HEAD":
                    continue
                if exc.code == 429 and attempt < 2:
                    ra = exc.headers.get("Retry-After") if exc.headers else None
                    wait = int(ra) if (ra and ra.isdigit()) else (3 * (attempt + 1))
                    time.sleep(min(wait, 10))
                    break
                return False, f"HTTP {exc.code}"
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                return False, str(exc)
    return False, "HTTP 429 rate limited"


def validate_catalog(catalog_path: Path = CATALOG_PATH, check_urls: bool = False) -> int:
    """Validate photos.json schema, licences, orientation consistency, and optional live URLs."""
    if not catalog_path.is_file():
        return fail_exit(f"catalog not found at {catalog_path}", "restore skills/reka-rupa/scripts/photos.json")
    if catalog_path.stat().st_size > MAX_BYTES:
        return fail_exit("catalog exceeds 5 MB limit", "keep photos.json metadata-only without binary payloads")
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return fail_exit(f"invalid catalog JSON ({exc})", "fix JSON syntax in photos.json")
    if not isinstance(catalog, dict) or not catalog:
        return fail_exit("catalog root must be a non-empty JSON object", "populate category arrays in photos.json")

    required = ("title", "url", "width", "height", "orientation", "creator", "licence", "source", "tags")
    fails = []
    total_entries = 0
    for cat, items in catalog.items():
        if not isinstance(items, list) or not items:
            fails.append(f"FAIL {cat} | category must be a non-empty array | FIX: add photo entries for '{cat}'")
            continue
        for i, item in enumerate(items):
            total_entries += 1
            where = f"{cat}[{i}]"
            if not isinstance(item, dict):
                fails.append(f"FAIL {where} | entry must be a JSON object | FIX: replace with a valid photo object")
                continue
            missing = [k for k in required if k not in item]
            if missing:
                fails.append(f"FAIL {where} | missing field(s) {', '.join(missing)} | FIX: populate all required metadata fields")
                continue
            url = str(item.get("url") or "").strip()
            source = str(item.get("source") or "").strip()
            if not is_http_url(url) or not is_http_url(source):
                fails.append(f"FAIL {where} | url and source must be http(s) URLs | FIX: remove binary/data URI and use Wikimedia/Openverse URLs")
            w, h = item.get("width"), item.get("height")
            if not isinstance(w, int) or isinstance(w, bool) or not isinstance(h, int) or isinstance(h, bool) or w < 800 or h <= 0:
                fails.append(f"FAIL {where} | invalid dimensions {w}x{h} (need int width >= 800, height > 0) | FIX: set real pixel dimensions")
            elif item.get("orientation") != orientation_of(w, h):
                fails.append(f"FAIL {where} | orientation '{item.get('orientation')}' mismatches {w}x{h} ({orientation_of(w, h)}) | FIX: set orientation to '{orientation_of(w, h)}'")
            tags = item.get("tags")
            if not isinstance(tags, list) or not tags or not all(isinstance(t, str) and t.strip() for t in tags):
                fails.append(f"FAIL {where} | tags must be a non-empty list of strings | FIX: add descriptive tags")
            for text_key in ("title", "creator", "licence"):
                if not isinstance(item.get(text_key), str) or not item[text_key].strip():
                    fails.append(f"FAIL {where} | empty {text_key} | FIX: set non-empty {text_key}")
            lic = str(item.get("licence") or "")
            if not is_public_domain_licence(lic):
                fails.append(f"FAIL {where} | non-public-domain licence '{lic}' | FIX: replace with a CC0 or PDM entry")
            if check_urls and is_http_url(url):
                ok, reason = check_url_ok(url)
                if not ok:
                    fails.append(f"FAIL {where} | URL check failed ({reason}) | FIX: replace with a working <= 5 MB image URL")
                time.sleep(0.5)

    print(f"CATALOG {len(catalog)} categories, {total_entries} entries")
    for line in fails:
        print(line)
    print("OK" if not fails else f"FAILED {len(fails)}")
    return 1 if fails else 0


def print_shortfall_warn(verb: str, got: int, wanted: int, allow_attribution: bool) -> None:
    """Print a shortfall warning without silent fallback to attribution-required licences."""
    if allow_attribution:
        print(f"WARN {verb} {got} of {wanted} requested photos")
    else:
        print(
            f"WARN {verb} {got} of {wanted} requested CC0/PDM photos "
            "(use neutral placeholder boxes or --allow-attribution for more)"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch CC0/PDM reference photos from photos.json and Openverse.")
    parser.add_argument("query", nargs="?", default="", help="Search keywords")
    parser.add_argument("--out", default=None, help="Output directory for images and CREDITS.md")
    parser.add_argument("--count", type=int, default=3, help="Number of photos to fetch (default: 3)")
    parser.add_argument("--min-width", type=int, default=800, help="Minimum image width in pixels (default: 800)")
    parser.add_argument("--orientation", choices=("any", "landscape", "portrait", "square"), default="any", help="Required orientation (default: any)")
    parser.add_argument("--allow-attribution", action="store_true", help="Include commercial non-ND attribution licences (CC BY, CC BY-SA) via Openverse")
    parser.add_argument("--dry-run", action="store_true", help="List chosen photo URLs without writing files")
    parser.add_argument("--validate-catalog", action="store_true", help="Validate curated photos.json schema and licences")
    parser.add_argument("--check-urls", action="store_true", help="With --validate-catalog, verify image URLs are reachable and <= 5 MB")
    args = parser.parse_args()

    if args.validate_catalog:
        return validate_catalog(CATALOG_PATH, check_urls=args.check_urls)
    if args.count < 1:
        return fail_exit("count must be at least 1", "pass --count 1 or higher")
    if not args.query.strip():
        return fail_exit("empty query", "pass search keywords such as \"coffee shop\"")
    if not args.out:
        return fail_exit("missing output folder", "pass --out <dir>")

    candidates = load_curated(args.query, args.min_width, args.orientation, allow_attribution=args.allow_attribution)
    queried_openverse = False
    openverse_error = None
    if len(candidates) < args.count:
        queried_openverse = True
        try:
            extra = fetch_openverse(args.query, args.count, args.min_width, args.orientation, allow_attribution=args.allow_attribution)
            seen = {c["url"] for c in candidates}
            candidates.extend(item for item in extra if item["url"] not in seen)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                openverse_error = ("Openverse rate limit reached (HTTP 429)", "wait briefly and retry, or keep neutral placeholder boxes")
            else:
                openverse_error = (f"Openverse returned HTTP {exc.code}", "retry later or keep neutral placeholder boxes")
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            openverse_error = (f"network or source error ({exc})", "check network connection or keep neutral placeholder boxes")

    if not candidates:
        if openverse_error:
            return fail_exit(*openverse_error)
        if args.allow_attribution:
            return fail_exit(
                f"no commercial-licence photos found for '{args.query}' (min-width {args.min_width}, orientation {args.orientation})",
                "try broader keywords, --orientation any, or lower --min-width",
            )
        return fail_exit(
            f"no CC0/PDM photos found for '{args.query}' (min-width {args.min_width}, orientation {args.orientation})",
            "try broader keywords, --orientation any, neutral placeholder boxes, or --allow-attribution",
        )

    if args.dry_run:
        shown = candidates[: args.count]
        for item in shown:
            title = clean_credit_text(item.get("title"), fallback="Untitled")
            creator = clean_credit_text(item.get("creator"), fallback="Unknown")
            licence = format_licence(item)
            ori = item.get("orientation") or "unknown"
            dims = f"{item.get('width') or '?'}x{item.get('height') or '?'}"
            origin = item.get("_origin") or "openverse"
            credit = ui_credit_for(creator, licence)
            print(f"DRY-RUN {item['url']} ({title} | {ori} {dims} | {licence} | {origin} | UI-CREDIT: {credit})")
        if len(shown) < args.count:
            print_shortfall_warn("found", len(shown), args.count, args.allow_attribution)
        print("OK")
        return 0

    out_dir = Path(args.out)
    slug = slugify(args.query)
    saved_entries = []
    idx = 0
    tried_urls = set()

    def process_batch(batch: list) -> None:
        nonlocal idx
        for item in batch:
            if idx >= args.count:
                break
            if item["url"] in tried_urls:
                continue
            tried_urls.add(item["url"])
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
            title = clean_credit_text(item.get("title"), fallback="Untitled")
            creator = clean_credit_text(item.get("creator"), fallback="Unknown")
            licence = format_licence(item)
            source = item.get("source") or item["url"]
            ori = item.get("orientation") or "unknown"
            credit = ui_credit_for(creator, licence)
            saved_entries.append((filename, title, creator, licence, source))
            print(f"SAVED {dest} ({title} | {ori} | {creator} | {licence} | UI-CREDIT: {credit})")

    process_batch(candidates)
    if idx < args.count and not queried_openverse:
        try:
            extra = fetch_openverse(args.query, args.count, args.min_width, args.orientation, allow_attribution=args.allow_attribution)
            process_batch(extra)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, json.JSONDecodeError):
            pass

    if idx == 0:
        if args.allow_attribution:
            return fail_exit(
                f"no valid images downloaded for '{args.query}'",
                "try broader keywords or keep neutral placeholder boxes",
            )
        return fail_exit(
            f"no valid CC0/PDM images downloaded for '{args.query}'",
            "try broader keywords, keep neutral placeholder boxes, or pass --allow-attribution",
        )
    if saved_entries:
        write_credits(out_dir, saved_entries)
        print(f"CREDITS {out_dir / 'CREDITS.md'}")
    if idx < args.count:
        print_shortfall_warn("saved", idx, args.count, args.allow_attribution)
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
