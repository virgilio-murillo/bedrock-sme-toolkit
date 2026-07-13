#!/usr/bin/env python3
"""
Bedrock SME Docs Downloader v2
Downloads all AWS Bedrock documentation pages and saves as clean markdown.
Uses html2text for proper HTML-to-Markdown conversion.

Usage: python3 download_all.py [--resume]
"""

import os
import sys
import time
import urllib.request
import html2text
from pathlib import Path

BASE_DIR = Path(__file__).parent
RESUME = "--resume" in sys.argv

# Configure html2text
h2t = html2text.HTML2Text()
h2t.ignore_links = False
h2t.ignore_images = True
h2t.body_width = 0  # Don't wrap lines
h2t.protect_links = True
h2t.ignore_emphasis = False
h2t.skip_internal_links = False

# All documentation pages to download, organized by section
DOCS = {
    "01-endpoints-and-apis": [
        ("endpoints-supported.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/endpoints.html"),
        ("apis-supported.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/apis.html"),
        ("endpoint-availability-by-model.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/models-endpoint-availability.html"),
        ("api-compatibility-by-model.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/models-api-compatibility.html"),
        ("model-availability-compatibility.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-availability-compatibility.html"),
        ("api-setup.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/api-setup.html"),
        ("api-reference-overview.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/api-reference-overview.html"),
        ("inference-overview.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference.html"),
        ("inference-invoke.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-invoke.html"),
        ("inference-api.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-api.html"),
        ("inference-chat-completions.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions.html"),
    ],
    "02-models": [
        ("models-overview.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/models.html"),
        ("model-access.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html"),
        ("model-ids.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-ids.html"),
        ("model-cards.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html"),
        ("model-card-claude-sonnet-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5.html"),
        ("model-card-claude-fable-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-fable-5.html"),
        ("model-card-claude-mythos-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-mythos-5.html"),
        ("model-card-claude-opus-4-8.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-8.html"),
        ("model-card-claude-opus-4-7.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-7.html"),
        ("model-card-claude-opus-4-6.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-6.html"),
        ("model-card-claude-opus-4-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-5.html"),
        ("model-card-claude-sonnet-4-6.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-6.html"),
        ("model-card-claude-sonnet-4-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-5.html"),
        ("model-card-claude-sonnet-4.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4.html"),
        ("model-card-claude-opus-4-1.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-1.html"),
        ("model-card-claude-haiku-4-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html"),
        ("model-card-claude-3-5-haiku.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-3-5-haiku.html"),
        ("model-card-gpt-54.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-54.html"),
        ("model-card-gpt-55.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-55.html"),
        ("model-card-glm-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-zai-glm-5.html"),
        ("model-card-gemma-4-31b.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-google-gemma-4-31b.html"),
        ("model-card-deepseek-r1.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-deepseek-deepseek-r1.html"),
        ("model-card-deepseek-v3-2.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-deepseek-deepseek-v3-2.html"),
        ("model-card-llama-4-maverick.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-meta-llama-4-maverick-17b-instruct.html"),
        ("model-card-llama-4-scout.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-meta-llama-4-scout-17b-instruct.html"),
        ("model-card-kimi-k2-5.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-moonshot-ai-kimi-k2-5.html"),
        ("model-card-grok-4-3.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-xai-grok-4-3.html"),
        ("model-card-nova-pro.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-pro.html"),
        ("model-card-nova-lite.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html"),
        ("model-card-nova-micro.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-micro.html"),
        ("model-card-nova-premier.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-premier.html"),
        ("model-card-nova-sonic.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-sonic.html"),
        ("model-card-nova-canvas.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-canvas.html"),
        ("model-card-nova-reel.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-reel.html"),
        ("model-parameters-claude-messages.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-messages.html"),
        ("model-parameters-claude-37.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-37.html"),
        ("bedrock-marketplace.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/bedrock-marketplace.html"),
        ("bedrock-marketplace-model-reference.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/bedrock-marketplace-model-reference.html"),
    ],
    "03-inference": [
        ("conversation-inference.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html"),
        ("tool-use.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use.html"),
        ("tool-use-client-side.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-client-side.html"),
        ("tool-use-server-side.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-server-side.html"),
        ("structured-output.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html"),
        ("claude-messages-structured-outputs.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-structured-outputs.html"),
        ("extended-thinking.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html"),
        ("computer-use.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/computer-use.html"),
        ("count-tokens.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html"),
        ("inference-profiles.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles.html"),
        ("inference-profiles-use.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-use.html"),
        ("model-invocation-logging.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html"),
    ],
    "04-guardrails": [
        ("guardrails.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html"),
        ("guardrails-how.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-how.html"),
        ("guardrails-automated-reasoning.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-automated-reasoning-checks.html"),
        ("automated-reasoning-concepts.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/automated-reasoning-checks-concepts.html"),
        ("create-automated-reasoning-policy.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/create-automated-reasoning-policy.html"),
        ("deploy-automated-reasoning-policy.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/deploy-automated-reasoning-policy.html"),
        ("integrate-automated-reasoning.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/integrate-automated-reasoning-checks.html"),
    ],
    "05-knowledge-bases": [
        ("knowledge-base.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html"),
        ("kb-how-it-works.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-it-works.html"),
        ("kb-how-retrieval.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-retrieval.html"),
        ("kb-build-graphs.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-graphs.html"),
        ("kb-advanced-parsing.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html"),
        ("kb-chunking-parsing.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking-parsing.html"),
    ],
    "06-agents": [
        ("agents.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html"),
        ("agents-how.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents-how.html"),
        ("agents-multi-agent-collaboration.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents-multi-agent-collaboration.html"),
        ("create-multi-agent-collaboration.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/create-multi-agent-collaboration.html"),
        ("agents-computer-use.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents-computer-use.html"),
        ("agents-action-groups.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents-action-groups.html"),
        ("agents-session-state.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/agents-session-state.html"),
    ],
    "07-flows-and-prompts": [
        ("flows.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/flows.html"),
        ("prompt-management.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html"),
        ("prompt-management-optimize.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html"),
        ("advanced-prompt-optimization-how.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/advanced-prompt-optimization-how.html"),
        ("advanced-prompt-optimization-evaluation.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/advanced-prompt-optimization-evaluation.html"),
        ("prompt-optimization-migration.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-optimization-migration.html"),
        ("prompt-routing.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html"),
    ],
    "08-customization": [
        ("custom-models.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/custom-models.html"),
        ("custom-model-fine-tuning.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/custom-model-fine-tuning.html"),
        ("reinforcement-fine-tuning.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/reinforcement-fine-tuning.html"),
        ("rft-submit-job.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/rft-submit-job.html"),
        ("rft-open-weight-access-security.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/rft-open-weight-access-security.html"),
        ("model-distillation.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-distillation.html"),
        ("model-distillation-supported.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-distillation-supported.html"),
        ("model-customization-import-model.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-customization-import-model.html"),
        ("custom-model-import-advanced-features.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/custom-model-import-advanced-features.html"),
        ("manage-customized-models.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/manage-customized-models.html"),
        ("prov-throughput.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prov-throughput.html"),
    ],
    "09-monitoring-and-logging": [
        ("monitoring.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring.html"),
        ("monitoring-cw.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-cw.html"),
        ("logging-using-cloudtrail.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html"),
        ("monitoring-agents-cw-metrics.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-agents-cw-metrics.html"),
    ],
    "10-security": [
        ("security-iam.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/security-iam.html"),
        ("security-iam-awsmanpol.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/security-iam-awsmanpol.html"),
        ("api-keys.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys.html"),
        ("api-keys-how.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys-how.html"),
        ("vpc-interface-endpoints.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html"),
    ],
    "11-quotas-and-pricing": [
        ("quotas.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html"),
        ("quotas-token-burndown.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-token-burndown.html"),
        ("quotas-runtime.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html"),
        ("quotas-mantle.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-mantle.html"),
        ("scaling-throughput-best-practices.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/scaling-throughput-best-practices.html"),
        ("cost-management.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/cost-management.html"),
    ],
    "12-mantle-openai-compat": [
        ("bedrock-mantle.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/bedrock-mantle.html"),
        ("inference-chat-completions-mantle.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions-mantle.html"),
        ("inference-messages-api.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/inference-messages-api.html"),
        ("projects.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/projects.html"),
        ("workspaces.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/workspaces.html"),
    ],
    "13-batch-inference": [
        ("batch-inference.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference.html"),
    ],
    "14-evaluation": [
        ("evaluation.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/evaluation.html"),
        ("model-evaluation-create.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-evaluation-jobs-management-create.html"),
        ("model-evaluation-create-human.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-evaluation-jobs-management-create-human.html"),
    ],
    "15-prompt-caching": [
        ("prompt-caching.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html"),
    ],
    "16-cross-region-inference": [
        ("cross-region-inference.md", "https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html"),
    ],
    "17-nova-models": [
        ("nova-speech-bidirection.md", "https://docs.aws.amazon.com/nova/latest/userguide/speech-bidirection.html"),
        ("nova-structured-output.md", "https://docs.aws.amazon.com/nova/latest/userguide/prompting-structured-output.html"),
    ],
    "18-claude-platform": [
        ("cpa-vs-bedrock.md", "https://docs.aws.amazon.com/claude-platform/latest/userguide/cpa-vs-bedrock.html"),
        ("cpa-making-requests.md", "https://docs.aws.amazon.com/claude-platform/latest/userguide/making-requests.html"),
    ],
}


def download_page(url: str) -> str:
    """Download a page and convert to markdown using html2text."""
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            html = resp.read().decode('utf-8', errors='replace')
        
        # Extract just the main content area if possible
        import re
        # AWS docs use <main> or <div id="main-content"> or similar
        main_match = re.search(r'<main[^>]*>(.*?)</main>', html, re.DOTALL)
        if main_match:
            html = main_match.group(1)
        else:
            # Try to find content div
            content_match = re.search(r'<div\s+id="main-col-body"[^>]*>(.*?)</div>\s*</div>\s*</div>', html, re.DOTALL)
            if content_match:
                html = content_match.group(1)
        
        # Convert to markdown
        markdown = h2t.handle(html)
        
        # Clean up excessive whitespace
        markdown = re.sub(r'\n{4,}', '\n\n\n', markdown)
        
        return markdown
        
    except urllib.error.HTTPError as e:
        return f"ERROR: HTTP {e.code} - {e.reason}"
    except Exception as e:
        return f"ERROR: {str(e)}"


def save_page(section: str, filename: str, url: str, content: str) -> Path:
    """Save content with metadata header."""
    filepath = BASE_DIR / section / filename
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    header = f"""---
source_url: {url}
section: {section}
---

"""
    filepath.write_text(header + content, encoding='utf-8')
    return filepath


def main():
    total = sum(len(pages) for pages in DOCS.values())
    downloaded = 0
    skipped = 0
    errors = []
    
    print(f"📚 Downloading {total} documentation pages...", flush=True)
    print(f"{'='*60}", flush=True)
    
    for section, pages in DOCS.items():
        print(f"\n📁 {section} ({len(pages)} pages)", flush=True)
        
        for filename, url in pages:
            downloaded += 1
            filepath = BASE_DIR / section / filename
            
            # Resume support: skip existing files
            if RESUME and filepath.exists() and filepath.stat().st_size > 100:
                skipped += 1
                print(f"  [{downloaded}/{total}] {filename}... ⏭️ exists", flush=True)
                continue
            
            print(f"  [{downloaded}/{total}] {filename}...", end=" ", flush=True)
            
            content = download_page(url)
            
            if content.startswith("ERROR:"):
                print(f"❌ {content[:80]}", flush=True)
                errors.append((section, filename, url, content))
            else:
                save_page(section, filename, url, content)
                chars = len(content)
                print(f"✅ ({chars:,} chars)", flush=True)
            
            # Rate limiting - be gentle with AWS docs
            time.sleep(0.8)
    
    print(f"\n{'='*60}", flush=True)
    print(f"✅ Downloaded: {downloaded - len(errors) - skipped}/{total}", flush=True)
    if skipped:
        print(f"⏭️  Skipped (existing): {skipped}", flush=True)
    if errors:
        print(f"❌ Errors: {len(errors)}", flush=True)
        for s, f, u, e in errors:
            print(f"   {s}/{f}: {e[:80]}", flush=True)
    
    # Save error log
    if errors:
        error_log = BASE_DIR / "download_errors.log"
        with open(error_log, 'w') as f:
            for s, fn, u, e in errors:
                f.write(f"{s}/{fn}\n  URL: {u}\n  Error: {e}\n\n")
        print(f"\n📝 Error log: {error_log}", flush=True)


if __name__ == "__main__":
    main()
