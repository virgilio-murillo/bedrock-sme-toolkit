#!/usr/bin/env python3
"""
Bedrock Documentation Crawler

Recursively crawls all AWS Bedrock documentation pages and saves as markdown.
Supports incremental refresh via content hashing.

Usage:
    python3 crawl_all.py              # Full crawl (discover + download all)
    python3 crawl_all.py --resume     # Resume an interrupted crawl
    python3 crawl_all.py --refresh    # Re-download changed pages + discover new ones

Requirements:
    pip install html2text
"""

import os
import sys
import time
import re
import json
import hashlib
import tempfile
import urllib.request
import urllib.parse
from pathlib import Path
from collections import deque

try:
    import html2text
except ImportError:
    print("❌ Missing dependency. Install with: pip install html2text")
    sys.exit(1)

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "docs"
STATE_FILE = BASE_DIR / "crawl_state.json"
MANIFEST_FILE = BASE_DIR / "manifest.json"

# Parse CLI flags
RESUME = "--resume" in sys.argv
REFRESH = "--refresh" in sys.argv

# html2text config
h2t = html2text.HTML2Text()
h2t.ignore_links = False
h2t.ignore_images = True
h2t.body_width = 0
h2t.protect_links = True
h2t.unicode_snob = True

# Starting URLs for recursive discovery
SEED_URLS = [
    "https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/custom-models.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/flows.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/evaluation.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/inference.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/models.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/security-iam.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/bedrock-mantle.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html",
    "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html",
    # API References
    "https://docs.aws.amazon.com/bedrock/latest/APIReference/API_Operations_Amazon_Bedrock.html",
    "https://docs.aws.amazon.com/bedrock/latest/APIReference/API_Operations_Amazon_Bedrock_Runtime.html",
    "https://docs.aws.amazon.com/bedrock/latest/APIReference/API_Operations_Agents_for_Amazon_Bedrock.html",
    "https://docs.aws.amazon.com/bedrock/latest/APIReference/API_Operations_Agents_for_Amazon_Bedrock_Runtime.html",
    # Claude Platform
    "https://docs.aws.amazon.com/claude-platform/latest/userguide/cpa-vs-bedrock.html",
    "https://docs.aws.amazon.com/claude-platform/latest/userguide/making-requests.html",
    # Nova
    "https://docs.aws.amazon.com/nova/latest/userguide/what-is-nova.html",
]

# URL patterns to INCLUDE
INCLUDE_PATTERNS = [
    r"docs\.aws\.amazon\.com/bedrock/latest/",
    r"docs\.aws\.amazon\.com/nova/latest/",
    r"docs\.aws\.amazon\.com/claude-platform/latest/",
]

# URL patterns to EXCLUDE
EXCLUDE_PATTERNS = [
    r"/zh_cn/", r"/zh_tw/", r"/ja_jp/", r"/ko_kr/", r"/pt_br/", r"/fr_fr/",
    r"/de_de/", r"/es_es/", r"/it_it/", r"/id_id/", r"/vi_vi/", r"/en_us/",
    r"#", r"\?", r"\.pdf$", r"\.zip$", r"\.png$", r"\.jpg$",
    r"/previous-versions/",
]


def should_crawl(url: str) -> bool:
    """Check if a URL should be crawled."""
    if not any(re.search(p, url) for p in INCLUDE_PATTERNS):
        return False
    if any(re.search(p, url) for p in EXCLUDE_PATTERNS):
        return False
    if not (url.endswith('.html') or url.endswith('/')):
        return False
    return True


def url_to_filepath(url: str) -> Path:
    """Convert a URL to a local file path. Handles collisions and trailing slashes."""
    parsed = urllib.parse.urlparse(url)
    # Keep the original path WITH trailing slash for marker matching
    raw_path = parsed.path

    # Determine category and extract relative path after the category marker
    category = "other"
    relative = ""
    markers = {
        '/APIReference/': 'api-reference',
        '/nova/latest/userguide/': 'nova',
        '/claude-platform/latest/userguide/': 'claude-platform',
        '/bedrock/latest/userguide/': 'userguide',
    }

    for marker, cat in markers.items():
        if marker in raw_path:
            idx = raw_path.find(marker)
            relative = raw_path[idx + len(marker):]
            category = cat
            break
    else:
        # No marker matched — fallback to last path segment
        relative = raw_path.strip('/').split('/')[-1]

    # Clean up
    relative = relative.strip('/')

    # Handle empty relative (directory index pages like /userguide/)
    if not relative:
        relative = "index"

    # Ensure .md extension
    if relative.endswith('.html'):
        relative = relative[:-5] + '.md'
    elif not relative.endswith('.md'):
        relative = relative + '.md'

    return OUTPUT_DIR / category / relative


def extract_links(html: str, base_url: str) -> list:
    """Extract all crawlable links from HTML content."""
    links = []
    for match in re.finditer(r'href=["\']([^"\']+)["\']', html):
        href = match.group(1)
        full_url = urllib.parse.urljoin(base_url, href).split('#')[0].split('?')[0]
        if should_crawl(full_url):
            links.append(full_url)
    return list(set(links))


def download_page(url: str) -> tuple:
    """Download a page, return (html_raw, markdown, links_found)."""
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            html = resp.read().decode('utf-8', errors='replace')

        links = extract_links(html, url)

        # Extract main content area to avoid nav/sidebar/footer noise
        main_match = re.search(r'<main[^>]*>(.*?)</main>', html, re.DOTALL)
        if main_match:
            content_html = main_match.group(1)
        else:
            # Fallback: try AWS-specific content div
            content_match = re.search(r'<div\s+id="main-col-body"[^>]*>(.*?)</div>\s*</div>', html, re.DOTALL)
            content_html = content_match.group(1) if content_match else html

        markdown = h2t.handle(content_html)
        markdown = re.sub(r'\n{4,}', '\n\n\n', markdown)

        return html, markdown, links

    except urllib.error.HTTPError as e:
        return None, f"ERROR: HTTP {e.code}", []
    except Exception as e:
        return None, f"ERROR: {str(e)}", []


def content_hash(text: str) -> str:
    """SHA256 hash of content for change detection."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


def atomic_json_write(filepath: Path, data):
    """Write JSON atomically using temp file + rename."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=filepath.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, filepath)
    except Exception:
        # Clean up temp file on failure
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def load_json_safe(filepath: Path, default=None):
    """Load JSON with error recovery."""
    if not filepath.exists():
        return default if default is not None else {}
    try:
        with open(filepath) as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"  ⚠️  Corrupt {filepath.name}, starting fresh: {e}", flush=True)
        # Backup the corrupt file
        backup = filepath.with_suffix('.corrupt')
        filepath.rename(backup)
        return default if default is not None else {}


def load_manifest() -> dict:
    return load_json_safe(MANIFEST_FILE, {})


def save_manifest(manifest: dict):
    atomic_json_write(MANIFEST_FILE, manifest)


def save_state(visited: set, queue_set: set, errors: list):
    """Save crawl state atomically."""
    state = {
        'visited': list(visited),
        'queue': list(queue_set),
        'errors': errors,
    }
    atomic_json_write(STATE_FILE, state)


def load_state() -> tuple:
    state = load_json_safe(STATE_FILE, {'visited': [], 'queue': [], 'errors': []})
    return set(state.get('visited', [])), set(state.get('queue', [])), state.get('errors', [])


def run_refresh():
    """Refresh mode: re-download known pages, detect changes, discover new pages."""
    manifest = load_manifest()
    if not manifest:
        print("❌ No manifest found. Run a full crawl first: python3 crawl_all.py")
        sys.exit(1)

    urls = list(manifest.keys())
    total = len(urls)
    updated = 0
    unchanged = 0
    errors = 0
    new_discovered = set()

    print(f"🔄 Refreshing {total} known pages...", flush=True)
    print(f"{'='*60}", flush=True)

    for i, url in enumerate(urls, 1):
        filepath = url_to_filepath(url)
        old_hash = manifest[url].get('hash', '')

        print(f"  [{i}/{total}] {filepath.name}...", end=" ", flush=True)

        _, markdown, new_links = download_page(url)

        if markdown.startswith("ERROR:"):
            print(f"❌ {markdown[:50]}", flush=True)
            errors += 1
        else:
            new_hash = content_hash(markdown)
            if new_hash != old_hash:
                filepath.parent.mkdir(parents=True, exist_ok=True)
                header = f"---\nsource_url: {url}\n---\n\n"
                filepath.write_text(header + markdown, encoding='utf-8')
                manifest[url] = {
                    'hash': new_hash,
                    'last_downloaded': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'filepath': str(filepath.relative_to(BASE_DIR)),
                }
                updated += 1
                print(f"📝 UPDATED ({len(markdown):,} chars)", flush=True)
            else:
                unchanged += 1
                print(f"✓ unchanged", flush=True)

            # FIX: Discover new pages from updated/existing content
            for link in new_links:
                if link not in manifest:
                    new_discovered.add(link)

        if i % 100 == 0:
            save_manifest(manifest)

        time.sleep(0.5)

    # Download newly discovered pages (with recursive link discovery)
    if new_discovered:
        print(f"\n🆕 Discovered {len(new_discovered)} new pages. Downloading...", flush=True)
        download_queue = list(new_discovered)
        downloaded_new = 0
        while download_queue:
            url = download_queue.pop(0)
            if url in manifest:
                continue
            downloaded_new += 1
            filepath = url_to_filepath(url)
            print(f"  [NEW {downloaded_new}] {filepath.name}...", end=" ", flush=True)

            _, markdown, page_links = download_page(url)
            if markdown.startswith("ERROR:"):
                print(f"❌ {markdown[:50]}", flush=True)
            else:
                filepath.parent.mkdir(parents=True, exist_ok=True)
                header = f"---\nsource_url: {url}\n---\n\n"
                filepath.write_text(header + markdown, encoding='utf-8')
                manifest[url] = {
                    'hash': content_hash(markdown),
                    'last_downloaded': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'filepath': str(filepath.relative_to(BASE_DIR)),
                }
                print(f"✅ ({len(markdown):,} chars)", flush=True)
                # Discover deeper links from new pages
                for link in page_links:
                    if link not in manifest and link not in download_queue:
                        download_queue.append(link)
            time.sleep(0.6)

            # Periodic save
            if downloaded_new % 50 == 0:
                save_manifest(manifest)

    save_manifest(manifest)

    print(f"\n{'='*60}", flush=True)
    print(f"📝 Updated: {updated}", flush=True)
    print(f"✓  Unchanged: {unchanged}", flush=True)
    print(f"🆕 New pages: {len(new_discovered)}", flush=True)
    print(f"❌ Errors: {errors}", flush=True)
    print(f"\n💡 Run 'python3 build_index.py' to rebuild the search index.", flush=True)


def run_crawl():
    """Full crawl mode: discover and download all pages."""
    if RESUME and STATE_FILE.exists():
        visited, queue_set, errors = load_state()
        queue = deque(queue_set)
        print(f"📂 Resuming: {len(visited)} visited, {len(queue)} in queue", flush=True)
    else:
        visited = set()
        queue = deque(SEED_URLS)
        errors = []
        print(f"🆕 Starting fresh crawl with {len(SEED_URLS)} seed URLs", flush=True)

    # FIX: Use a set for O(1) queue membership checks
    queued = set(queue)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for subdir in ["userguide", "api-reference", "nova", "claude-platform", "other"]:
        (OUTPUT_DIR / subdir).mkdir(exist_ok=True)

    manifest = load_manifest()
    total_downloaded = len(visited)
    discovered_total = len(visited) + len(queue)

    print(f"{'='*60}", flush=True)

    while queue:
        url = queue.popleft()
        queued.discard(url)

        if url in visited:
            continue

        visited.add(url)
        total_downloaded += 1

        filepath = url_to_filepath(url)

        # Resume: skip existing files with content
        if RESUME and filepath.exists() and filepath.stat().st_size > 200:
            print(f"  [{total_downloaded}/{discovered_total}] ⏭️  {filepath.name}", flush=True)
            continue

        print(f"  [{total_downloaded}/{discovered_total}] {filepath.name}...", end=" ", flush=True)

        html, markdown, links = download_page(url)

        if markdown.startswith("ERROR:"):
            print(f"❌ {markdown[:60]}", flush=True)
            errors.append({'url': url, 'error': markdown})
        else:
            filepath.parent.mkdir(parents=True, exist_ok=True)
            header = f"---\nsource_url: {url}\n---\n\n"
            filepath.write_text(header + markdown, encoding='utf-8')

            manifest[url] = {
                'hash': content_hash(markdown),
                'last_downloaded': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'filepath': str(filepath.relative_to(BASE_DIR)),
            }

            # FIX: O(1) membership check with set
            new_links = [l for l in links if l not in visited and l not in queued]
            for link in new_links:
                queue.append(link)
                queued.add(link)
            discovered_total += len(new_links)

            chars = len(markdown)
            print(f"✅ ({chars:,} chars, +{len(new_links)} links)", flush=True)

        # Save state periodically (atomic)
        if total_downloaded % 50 == 0:
            save_state(visited, queued, errors)
            save_manifest(manifest)
            print(f"  💾 State saved ({len(visited)} visited, {len(queue)} remaining)", flush=True)

        time.sleep(0.6)

    # Final save
    save_state(visited, queued, errors)
    save_manifest(manifest)

    print(f"\n{'='*60}", flush=True)
    print(f"✅ Complete! Crawled {total_downloaded} pages", flush=True)
    print(f"❌ Errors: {len(errors)}", flush=True)

    total_files = sum(1 for _ in OUTPUT_DIR.rglob('*.md'))
    total_size = sum(f.stat().st_size for f in OUTPUT_DIR.rglob('*.md'))
    print(f"📁 {total_files} files, {total_size/1024/1024:.1f} MB total", flush=True)
    print(f"\n💡 Next: run 'python3 build_index.py' to build the search index.", flush=True)

    if errors:
        print(f"\nFailed URLs ({len(errors)}):", flush=True)
        for e in errors[:20]:
            print(f"  {e['url']}: {e['error'][:60]}", flush=True)


def main():
    if REFRESH:
        run_refresh()
    else:
        run_crawl()


if __name__ == "__main__":
    main()
