#!/usr/bin/env python3
"""
Bedrock Documentation Crawler

Recursively crawls all AWS Bedrock documentation pages and saves as markdown.
Supports incremental refresh via content hashing.

Usage:
    python3 crawl_all.py              # Full crawl (discover + download all)
    python3 crawl_all.py --resume     # Resume an interrupted crawl
    python3 crawl_all.py --refresh    # Re-download changed pages only

Requirements:
    pip install html2text
"""

import os
import sys
import time
import re
import json
import hashlib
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
    "https://docs.aws.amazon.com/bedrock/latest/userguide/",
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
    """Convert a URL to a local file path."""
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.strip('/')

    if '/APIReference/' in url:
        category = "api-reference"
    elif '/nova/' in url:
        category = "nova"
    elif '/claude-platform/' in url:
        category = "claude-platform"
    elif '/userguide/' in url:
        category = "userguide"
    else:
        category = "other"

    filename = path.split('/')[-1]
    if not filename or filename == '/':
        filename = "index.html"
    filename = filename.replace('.html', '.md')

    return OUTPUT_DIR / category / filename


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
        markdown = h2t.handle(html)
        markdown = re.sub(r'\n{4,}', '\n\n\n', markdown)

        return html, markdown, links

    except urllib.error.HTTPError as e:
        return None, f"ERROR: HTTP {e.code}", []
    except Exception as e:
        return None, f"ERROR: {str(e)}", []


def content_hash(text: str) -> str:
    """SHA256 hash of content for change detection."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


def load_manifest() -> dict:
    """Load the content manifest."""
    if MANIFEST_FILE.exists():
        with open(MANIFEST_FILE) as f:
            return json.load(f)
    return {}


def save_manifest(manifest: dict):
    """Save the content manifest."""
    with open(MANIFEST_FILE, 'w') as f:
        json.dump(manifest, f, indent=2)


def save_state(visited: set, queue: deque, errors: list):
    """Save crawl state for resume."""
    state = {
        'visited': list(visited),
        'queue': list(queue),
        'errors': errors,
    }
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f)


def load_state() -> tuple:
    """Load previous crawl state."""
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            state = json.load(f)
        return set(state['visited']), deque(state['queue']), state['errors']
    return set(), deque(), []


def run_refresh():
    """Refresh mode: re-download known pages, detect changes."""
    manifest = load_manifest()
    if not manifest:
        print("❌ No manifest found. Run a full crawl first: python3 crawl_all.py")
        sys.exit(1)

    urls = list(manifest.keys())
    total = len(urls)
    updated = 0
    unchanged = 0
    errors = 0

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
                # Content changed — update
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

        # Save manifest periodically
        if i % 100 == 0:
            save_manifest(manifest)

        time.sleep(0.5)

    save_manifest(manifest)

    print(f"\n{'='*60}", flush=True)
    print(f"📝 Updated: {updated}", flush=True)
    print(f"✓  Unchanged: {unchanged}", flush=True)
    print(f"❌ Errors: {errors}", flush=True)
    print(f"\n💡 Run 'python3 build_index.py' to rebuild the search index.", flush=True)


def run_crawl():
    """Full crawl mode: discover and download all pages."""
    # Initialize or resume
    if RESUME and STATE_FILE.exists():
        visited, queue, errors = load_state()
        print(f"📂 Resuming: {len(visited)} visited, {len(queue)} in queue", flush=True)
    else:
        visited = set()
        queue = deque(SEED_URLS)
        errors = []
        print(f"🆕 Starting fresh crawl with {len(SEED_URLS)} seed URLs", flush=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for subdir in ["userguide", "api-reference", "nova", "claude-platform", "other"]:
        (OUTPUT_DIR / subdir).mkdir(exist_ok=True)

    manifest = load_manifest()
    total_downloaded = len(visited)
    discovered_total = len(visited) + len(queue)

    print(f"{'='*60}", flush=True)

    while queue:
        url = queue.popleft()

        if url in visited:
            continue

        visited.add(url)
        total_downloaded += 1

        filepath = url_to_filepath(url)

        # Resume: skip existing files
        if RESUME and filepath.exists() and filepath.stat().st_size > 200:
            print(f"  [{total_downloaded}/{discovered_total}] ⏭️  {filepath.name}", flush=True)
            continue

        print(f"  [{total_downloaded}/{discovered_total}] {filepath.name}...", end=" ", flush=True)

        html, markdown, links = download_page(url)

        if markdown.startswith("ERROR:"):
            print(f"❌ {markdown[:60]}", flush=True)
            errors.append({'url': url, 'error': markdown})
        else:
            # Save the file
            filepath.parent.mkdir(parents=True, exist_ok=True)
            header = f"---\nsource_url: {url}\n---\n\n"
            filepath.write_text(header + markdown, encoding='utf-8')

            # Update manifest
            manifest[url] = {
                'hash': content_hash(markdown),
                'last_downloaded': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'filepath': str(filepath.relative_to(BASE_DIR)),
            }

            # Discover new links
            new_links = [l for l in links if l not in visited and l not in queue]
            for link in new_links:
                queue.append(link)
            discovered_total += len(new_links)

            chars = len(markdown)
            print(f"✅ ({chars:,} chars, +{len(new_links)} links)", flush=True)

        # Save state periodically
        if total_downloaded % 50 == 0:
            save_state(visited, queue, errors)
            save_manifest(manifest)
            print(f"  💾 State saved ({len(visited)} visited, {len(queue)} remaining)", flush=True)

        time.sleep(0.6)

    # Final save
    save_state(visited, queue, errors)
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
