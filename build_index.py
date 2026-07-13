#!/usr/bin/env python3
"""
Build the search index (search_index.json) from ALL markdown files:
- docs/ directory (crawled full docs)
- Numbered topic directories (curated study notes)

Usage: python3 build_index.py
"""

import json
import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent
DOCS_DIR = BASE_DIR / "docs"

# Directories to EXCLUDE from indexing
EXCLUDE_DIRS = {"investigation", ".git", "__pycache__", "node_modules"}


def extract_url(content: str) -> str:
    """Extract source URL from frontmatter."""
    match = re.search(r'source_url:\s*(.+)', content)
    return match.group(1).strip() if match else ""


def extract_title(content: str) -> str:
    """Extract the first heading as title."""
    text = content
    if text.startswith('---'):
        end = text.find('---', 3)
        if end != -1:
            text = text[end+3:]
    match = re.search(r'^#+\s+(.+)$', text, re.MULTILINE)
    if match:
        return match.group(1).strip()[:150]
    for line in text.split('\n'):
        line = line.strip()
        if line and len(line) > 5 and not line.startswith('source_url') and not line.startswith('section'):
            return line[:150]
    return "Untitled"


def clean_content(content: str) -> str:
    """Remove frontmatter and clean up for indexing."""
    if content.startswith('---'):
        end = content.find('---', 3)
        if end != -1:
            content = content[end+3:]
    content = re.sub(r'\n{3,}', '\n\n', content)
    return content.strip()


def get_section(filepath: Path) -> str:
    """Determine the section from the file path."""
    rel = filepath.relative_to(BASE_DIR)
    parts = rel.parts
    # For docs/userguide/foo.md → "userguide"
    # For docs/api-reference/foo.md → "api-reference"
    # For 01-endpoints-and-apis/foo.md → "01-endpoints-and-apis"
    if len(parts) >= 2 and parts[0] == "docs":
        return parts[1]  # Return the subdirectory under docs/
    elif len(parts) >= 2:
        return parts[0]
    return "general"


def should_index(filepath: Path) -> bool:
    """Check if a file should be indexed."""
    rel = filepath.relative_to(BASE_DIR)
    # Exclude investigation, scripts, etc.
    if any(part in EXCLUDE_DIRS for part in rel.parts):
        return False
    # Only .md files
    if filepath.suffix != '.md':
        return False
    # Skip this project's own scripts
    if filepath.name in ('README.md',):
        return False
    return True


def main():
    print("🔨 Building search index...", flush=True)
    
    index = []
    seen_urls = set()  # Deduplicate by URL
    skipped = 0
    
    # Process docs/ FIRST (fuller, fresher) then numbered dirs (curated but may be stale)
    all_md = list(BASE_DIR.rglob('*.md'))
    all_md.sort(key=lambda p: (0 if 'docs' in p.relative_to(BASE_DIR).parts else 1, p))
    
    for md_file in all_md:
        if not should_index(md_file):
            continue
        
        content = md_file.read_text(encoding='utf-8', errors='replace')
        
        # Skip files with almost no content
        if len(content) < 150:
            skipped += 1
            continue
        
        url = extract_url(content)
        
        # Deduplicate: if same URL already indexed, skip (prefer docs/ version which is fuller)
        if url and url in seen_urls:
            skipped += 1
            continue
        if url:
            seen_urls.add(url)
        
        clean = clean_content(content)
        title = extract_title(content)
        section = get_section(md_file)
        
        entry = {
            'filename': md_file.name,
            'section': section,
            'title': title,
            'url': url,
            'content': clean[:80000],
        }
        index.append(entry)
    
    # Write the index atomically (temp + rename)
    import tempfile
    output = BASE_DIR / 'search_index.json'
    fd, tmp_path = tempfile.mkstemp(dir=str(output.parent), suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(index, f, ensure_ascii=False)
        os.replace(tmp_path, str(output))
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    
    # Stats
    total_chars = sum(len(e['content']) for e in index)
    print(f"✅ Indexed {len(index)} documents (skipped {skipped} small/duplicate)", flush=True)
    print(f"📊 Total content: {total_chars:,} characters ({total_chars/1024/1024:.1f} MB)", flush=True)
    print(f"📄 Output: {output}", flush=True)
    print(f"📦 File size: {output.stat().st_size/1024/1024:.1f} MB", flush=True)
    
    # Section breakdown
    sections = {}
    for e in index:
        sections[e['section']] = sections.get(e['section'], 0) + 1
    print(f"\n📁 By section:", flush=True)
    for sec, count in sorted(sections.items()):
        print(f"   {sec}: {count} docs", flush=True)


if __name__ == "__main__":
    main()
