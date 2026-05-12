#!/usr/bin/env bash
# build_packs.sh — Generate and merge rule candidates for all product areas.
# Usage: ANTHROPIC_API_KEY=<key> LLM_MODEL=<model> ./build_packs.sh
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/.venv/bin/python3"
SOURCES="$DIR/sources"
MERGE="$DIR/merge.py"
COMPILE="$DIR/compile.py"

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo "ERROR: ANTHROPIC_API_KEY is not set."
  echo "  export ANTHROPIC_API_KEY=<your-key>"
  exit 1
fi

if [ -z "$LLM_MODEL" ]; then
  echo "ERROR: LLM_MODEL is not set."
  echo "  export LLM_MODEL=<model-name>"
  exit 1
fi

run() {
  local source_file="$1"
  local source_url="$2"
  local source_type="$3"
  local label="$4"

  echo ""
  echo "━━━ $label ━━━"
  local ts
  ts=$(date -u +%Y%m%dT%H%M%S)
  local out="$DIR/candidates-${ts}-${label// /-}.json"

  "$VENV" "$COMPILE" \
    --source "$SOURCES/$source_file" \
    --source-url "$source_url" \
    --type "$source_type" \
    --out "$out"

  echo "  Merging into base pack..."
  "$VENV" "$MERGE" "$out" --bump minor
  sleep 2   # avoid version timestamp collisions
}

run "script_includes.txt" \
    "https://docs.servicenow.com/bundle/xanadu-api-reference/page/script/server-scripting/concept/c_ScriptInclude.html" \
    "field_validated" \
    "Script Includes"

run "scheduled_jobs.txt" \
    "https://docs.servicenow.com/bundle/xanadu-it-operations-management/page/product/process-mining/concept/process-mining-prerequisites.html" \
    "field_validated" \
    "Scheduled Jobs"

run "ui_actions.txt" \
    "https://docs.servicenow.com/bundle/xanadu-platform-user-interface/page/administer/ui-actions/concept/c_UIActions.html" \
    "field_validated" \
    "UI Actions"

run "data_policies.txt" \
    "https://docs.servicenow.com/bundle/xanadu-platform-administration/page/administer/data-policies/concept/c_DataPolicies.html" \
    "field_validated" \
    "Data Policies"

run "now_assist_prereqs.txt" \
    "https://docs.servicenow.com/bundle/xanadu-now-assist/page/administer/now-assist-platform/concept/now-assist-prerequisites.html" \
    "servicenow_docs" \
    "Now Assist"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "All packs built. Restart the backend to seed new rules:"
echo "  docker compose up --build"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
