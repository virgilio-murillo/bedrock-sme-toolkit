# Bedrock SME Toolkit

A **fully offline**, local fuzzy-search tool over the complete AWS Bedrock documentation. Designed for open-book exams, quick reference, and deep study — no AI, no internet required during use.

![Search Demo](https://img.shields.io/badge/docs-2600%2B%20pages-blue) ![Offline](https://img.shields.io/badge/offline-ready-green) ![No AI](https://img.shields.io/badge/AI-none%20required-orange)

## What is this?

A local search engine that indexes **all** AWS Bedrock documentation:
- **User Guide** — every page, every subpage (~1,000+ docs)
- **API Reference** — all 4 namespaces, every operation, every data type (~1,300+ docs)
- **Amazon Nova docs** — all model-specific documentation (~200+ docs)
- **Claude Platform on AWS** — comparison and usage docs

Total: **2,600+ documents, ~17MB** of searchable content.

## Quick Start

```bash
# 1. Clone
git clone https://github.com/virgilio-murillo/bedrock-sme-toolkit.git
cd bedrock-sme-toolkit

# 2. Download all documentation (takes ~45 minutes)
pip install html2text
python3 crawl_all.py

# 3. Build the search index
python3 build_index.py

# 4. Launch search
python3 serve.py
# → Opens http://localhost:8889/search.html automatically
```

## Features

### 🔍 Two Search Modes
- **Fuzzy mode** — typo-tolerant, finds partial matches (e.g., "agentCollab" finds "agentCollaboration")
- **Exact mode** — 100x faster, AND logic between words (e.g., "SUPERVISOR_ROUTER" finds exact matches instantly)

### 📄 Full Document Access
- Each result shows a relevant snippet with highlighted matches
- Click "Show full document" to expand the complete content
- Click the source URL to go directly to the AWS documentation page

### 🔌 100% Offline
- Fuse.js bundled locally (no CDN dependency)
- All content stored as local markdown files
- Works without internet after initial download

### 🔄 Refresh Mechanism
```bash
# Discover new pages + update changed content
python3 crawl_all.py --refresh

# Resume an interrupted crawl
python3 crawl_all.py --resume

# Rebuild index after any changes
python3 build_index.py
```

## File Structure

```
bedrock-sme-toolkit/
├── search.html          ← Main search UI (open via serve.py)
├── fuse.min.js          ← Fuse.js v7.0.0 (bundled, Apache 2.0)
├── serve.py             ← Local HTTP server (auto port fallback)
├── build_index.py       ← Builds search_index.json from docs/
├── crawl_all.py         ← Recursive crawler for all Bedrock docs
├── download_all.py      ← Manual curated page downloader (legacy)
├── search_index.json    ← Generated search index (not in repo)
├── manifest.json        ← Content hashes for refresh detection
└── docs/                ← Downloaded documentation (not in repo)
    ├── userguide/       ← ~1,000 User Guide pages
    ├── api-reference/   ← ~1,300 API Reference pages
    ├── nova/            ← ~200 Nova docs
    └── claude-platform/ ← ~20 Claude Platform docs
```

## Use Cases

- **Open-book certification exams** — search across all Bedrock docs in seconds
- **SME knowledge validation** — quickly find API parameters, quotas, limits
- **Troubleshooting reference** — search error messages, find relevant docs
- **Offline study** — study without internet dependency

## Requirements

- Python 3.8+
- `html2text` package (`pip install html2text`)
- A web browser (Chrome, Firefox, Safari)
- ~50MB disk space (docs + index)
- Internet only required for initial download / refresh

## Performance

| Operation | Time |
|-----------|------|
| Initial crawl | ~45 minutes (2,600+ pages) |
| Refresh (check for updates) | ~20 minutes |
| Build index | < 5 seconds |
| Search (exact mode) | 15-25ms |
| Search (fuzzy mode) | 800-1700ms |
| Page load (first time) | 3-5 seconds |

## How the Refresh Works

The `--refresh` flag uses content hashing to detect changes:

1. Loads `manifest.json` (URL → SHA256 hash + last download date)
2. Re-downloads each known URL
3. Compares hash — if different, overwrites the file
4. Reports: "X new pages, Y updated, Z unchanged"
5. Discovers any new pages linked from updated content

This ensures your local copy stays current without re-downloading unchanged pages.

## Contributing

Issues and PRs welcome. The main value-add opportunities:
- Additional documentation sources (AWS blog posts, re:Post answers)
- Search UI improvements
- Index optimization for faster fuzzy search
- Support for other AWS services

## License

- **Toolkit code** (search.html, serve.py, build_index.py, crawl_all.py): MIT
- **Fuse.js**: Apache 2.0 (bundled with attribution)
- **Downloaded documentation**: AWS documentation, subject to [AWS terms](https://aws.amazon.com/terms/)

## Disclaimer

This tool downloads publicly available AWS documentation for local offline access. The documentation content belongs to Amazon Web Services. This project provides only the tooling to download, index, and search that content locally.
