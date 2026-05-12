#!/usr/bin/env python3
"""
tools/compiler/compile.py — Rule candidate extractor.

Reads a source document (plain text, paste, or file) and uses an LLM to
extract structured rule candidates in Prism rule format. Output is
candidate JSON for human review — NOT automatically added to a pack.

Usage:
    export ANTHROPIC_API_KEY=<your-key>
    export LLM_MODEL=<model-name>

    # From a file
    python compile.py --source path/to/sn-doc.txt --source-url https://docs.servicenow.com/...

    # From stdin
    pbpaste | python compile.py --source - --source-url https://...

    # Specify source type (default: servicenow_docs)
    python compile.py --source doc.txt --type field_validated

Output:
    candidates-<timestamp>.json  — rule candidates for review
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

VALID_SOURCE_TYPES = ["servicenow_docs", "partner_methodology", "field_validated", "community"]

SYSTEM_PROMPT = """You are an expert in ServiceNow platform architecture and AI feature compatibility.
Your task is to analyze source documentation and extract structured rule definitions for the
Prism AI Readiness Scanner. Each rule describes a ServiceNow configuration pattern that
blocks or degrades AI feature adoption (Now Assist, Flow Analytics, Predictive Intelligence,
Virtual Agent, Process Mining).

You must output ONLY a valid JSON array of rule candidate objects. No prose, no markdown, no explanation.
Each object must conform exactly to this structure:

{
  "id": "<namespace.snake_case_unique_id>",
  "analyzer": "<analyzer_name>",
  "check_id": "<snake_case_check_id>",
  "source_excerpt": "<verbatim excerpt from the source that grounds this rule, max 300 chars>",
  "locked": <true if the rule comes from official SN docs and is non-negotiable>,
  "config": {
    "table": "<sys_script | wf_workflow | etc>",
    "fields": "<comma-separated sysparm_fields>",
    "query": "<servicenow encoded query string>",
    "limit": <integer>,
    "title": "<{count} short finding title, may include {threshold}>",
    "severity": "<critical|high|medium|low|info>",
    "description": "<1-3 sentence technical description of why this blocks AI>",
    "remediation": "<concrete remediation steps>",
    "ai_products_blocked": ["<Now Assist ITSM|Now Assist HR|Now Assist CSM|Flow Analytics|Process Mining|Virtual Agent|Predictive Intelligence>"]
  }
}

Analyzer naming conventions:
- workflow_analyzer — wf_workflow, wf_workflow_version, wf_activity tables
- business_rule_analyzer — sys_script table
- script_include_analyzer — sys_script_include table
- scheduled_job_analyzer — sysauto_script table
- ui_action_analyzer — sys_ui_action table
- data_policy_analyzer — sys_data_policy2 table

Rules for extraction:
1. Only extract rules where there is a clear, queryable ServiceNow table and condition.
2. Do not fabricate thresholds — use explicit values from the source or omit the threshold field.
3. If severity is ambiguous, use "medium".
4. The source_excerpt must be a direct quote from the provided text, not a paraphrase.
5. If no valid rules can be extracted, return an empty array [].
"""

EXTRACTION_PROMPT = """Source type: {source_type}
Source URL: {source_url}

--- BEGIN SOURCE ---
{source_text}
--- END SOURCE ---

Extract all ServiceNow AI readiness rule candidates from the source above.
Return only the JSON array."""


def extract_rules(source_text: str, source_url: str, source_type: str) -> list[dict]:
    model = os.environ.get("LLM_MODEL")
    if not model:
        print("ERROR: LLM_MODEL environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic()

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": EXTRACTION_PROMPT.format(
                source_type=source_type,
                source_url=source_url,
                source_text=source_text[:24000],   # stay within context budget
            ),
        }],
    )

    raw = message.content[0].text.strip()

    # Strip markdown code fences if the model wraps the output
    if raw.startswith("```"):
        raw = "\n".join(raw.split("\n")[1:])
        if raw.endswith("```"):
            raw = raw[: raw.rfind("```")]

    candidates = json.loads(raw)
    if not isinstance(candidates, list):
        raise ValueError(f"Expected a JSON array, got {type(candidates)}")
    return candidates


def main():
    parser = argparse.ArgumentParser(description="Prism rule compiler")
    parser.add_argument("--source", required=True, help="Source file path or '-' for stdin")
    parser.add_argument("--source-url", required=True, help="URL of the source document")
    parser.add_argument(
        "--type", dest="source_type", default="servicenow_docs",
        choices=VALID_SOURCE_TYPES, help="Source type classification",
    )
    parser.add_argument("--out", default=None, help="Output file path (default: candidates-<ts>.json)")
    args = parser.parse_args()

    if args.source == "-":
        source_text = sys.stdin.read()
    else:
        source_text = Path(args.source).read_text()

    print(f"Extracting rules from {args.source_url} (type={args.source_type}) ...", file=sys.stderr)
    candidates = extract_rules(source_text, args.source_url, args.source_type)
    print(f"  Extracted {len(candidates)} candidate(s)", file=sys.stderr)

    # Annotate with provenance before saving
    output = {
        "compiled_at": datetime.now(timezone.utc).isoformat(),
        "source_url": args.source_url,
        "source_type": args.source_type,
        "candidate_count": len(candidates),
        "status": "pending_review",
        "candidates": candidates,
    }

    out_path = args.out or f"candidates-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.json"
    Path(out_path).write_text(json.dumps(output, indent=2))
    print(f"  Saved to {out_path}", file=sys.stderr)
    print(f"\nNext step: review {out_path}, then merge approved candidates into a rule pack.", file=sys.stderr)


if __name__ == "__main__":
    main()
