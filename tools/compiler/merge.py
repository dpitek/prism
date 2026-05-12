#!/usr/bin/env python3
"""
tools/compiler/merge.py — Merge approved rule candidates into the base pack.

Reads a candidates-<ts>.json file (after human review), merges approved rules
into the current base pack, bumps the version, and writes a new pack file.

Usage:
    python merge.py candidates-20260503T120000.json
    python merge.py candidates-20260503T120000.json --bump minor
    python merge.py candidates-20260503T120000.json --source-type field_validated
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PACKS_DIR = Path(__file__).parent.parent.parent / "backend" / "app" / "analyzers" / "rules" / "packs"
PACK_ID = "prism-base"


def find_current_pack() -> tuple[Path, dict]:
    packs = sorted(PACKS_DIR.glob(f"{PACK_ID}-v*.json"))
    if not packs:
        print(f"ERROR: No pack found matching {PACK_ID}-v*.json in {PACKS_DIR}", file=sys.stderr)
        sys.exit(1)
    path = packs[-1]
    return path, json.loads(path.read_text())


def bump_version(version: str, part: str) -> str:
    major, minor, patch = map(int, version.split("."))
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def main():
    parser = argparse.ArgumentParser(description="Merge approved candidates into base pack")
    parser.add_argument("candidates", help="Path to candidates-<ts>.json file")
    parser.add_argument(
        "--bump", choices=["major", "minor", "patch"], default="patch",
        help="Version segment to bump (default: patch)",
    )
    parser.add_argument(
        "--source-type", dest="source_type", default=None,
        help="Override source type for all merged rules (optional)",
    )
    args = parser.parse_args()

    candidates_path = Path(args.candidates)
    if not candidates_path.exists():
        print(f"ERROR: {candidates_path} not found", file=sys.stderr)
        sys.exit(1)

    raw = json.loads(candidates_path.read_text())
    candidates = raw.get("candidates", raw) if isinstance(raw, dict) else raw

    if not candidates:
        print("No candidates found — nothing to merge.", file=sys.stderr)
        sys.exit(0)

    current_path, pack = find_current_pack()
    existing_ids = {r["id"] for r in pack["rules"]}

    added, skipped = [], []
    for c in candidates:
        rule_id = c.get("id")
        if not rule_id:
            print(f"  SKIP: candidate missing 'id': {c}", file=sys.stderr)
            skipped.append(c)
            continue
        if rule_id in existing_ids:
            print(f"  SKIP: {rule_id} already in pack (update manually if needed)", file=sys.stderr)
            skipped.append(c)
            continue

        rule = {
            "id": rule_id,
            "analyzer": c["analyzer"],
            "check_id": c["check_id"],
            "source": args.source_type or raw.get("source_type", "field_validated"),
            "source_url": raw.get("source_url") if isinstance(raw, dict) else None,
            "source_excerpt": c.get("source_excerpt"),
            "locked": c.get("locked", False),
            "config": c["config"],
        }
        pack["rules"].append(rule)
        added.append(rule_id)
        print(f"  ADD:  {rule_id}", file=sys.stderr)

    if not added:
        print("Nothing new to add.", file=sys.stderr)
        sys.exit(0)

    new_version = bump_version(pack["version"], args.bump)
    pack["version"] = new_version
    pack["published_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    new_path = PACKS_DIR / f"{PACK_ID}-v{new_version}.json"
    new_path.write_text(json.dumps(pack, indent=2))

    # Update seeds.py BASE_PACK pointer
    seeds_path = Path(__file__).parent.parent.parent / "backend" / "app" / "db" / "seeds.py"
    seeds_text = seeds_path.read_text()
    old_filename = current_path.name
    new_filename = new_path.name
    if old_filename in seeds_text:
        seeds_path.write_text(seeds_text.replace(old_filename, new_filename))
        print(f"  Updated seeds.py → {new_filename}", file=sys.stderr)

    print(f"\nPack {PACK_ID} v{pack['version'].replace(new_version, '')} → v{new_version}", file=sys.stderr)
    print(f"  Added:   {len(added)} rule(s): {', '.join(added)}", file=sys.stderr)
    print(f"  Skipped: {len(skipped)}", file=sys.stderr)
    print(f"  Written: {new_path}", file=sys.stderr)
    print(f"\nNext: docker compose up --build (or restart uvicorn) to seed the new pack.", file=sys.stderr)


if __name__ == "__main__":
    main()
