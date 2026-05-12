"""
db/seeds.py — Install rule packs into the DB on startup.
Skips if the pack is already at the current version.
Deactivates old rules from the same pack before inserting new ones.
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.rule_pack import RulePack, AnalyzerRule

logger = logging.getLogger("prism.seeds")

BASE_PACK = Path(__file__).parent.parent / "analyzers" / "rules" / "packs" / "prism-base-v1.2.0.json"


async def seed_base_pack(db: AsyncSession) -> None:
    """Install the bundled base rule pack if not already at this version."""
    await _install_pack(db, BASE_PACK)


async def install_pack_from_dict(db: AsyncSession, pack: dict) -> bool:
    """Install a rule pack from a parsed dict. Returns True if installed, False if already current."""
    return await _install_pack_dict(db, pack)


async def _install_pack(db: AsyncSession, path: Path) -> bool:
    pack = json.loads(path.read_text())
    return await _install_pack_dict(db, pack)


async def _install_pack_dict(db: AsyncSession, pack: dict) -> bool:
    pack_id = pack["pack_id"]
    version = pack["version"]

    existing: RulePack | None = await db.get(RulePack, pack_id)
    if existing and existing.version == version:
        logger.debug("Rule pack %s v%s already installed — skipping", pack_id, version)
        return False

    if existing:
        logger.info("Upgrading rule pack %s: %s → %s", pack_id, existing.version, version)
        existing.version = version
        existing.name = pack["name"]
        existing.description = pack.get("description")
        existing.publisher = pack["publisher"]
        existing.published_at = datetime.fromisoformat(pack["published_at"])
        existing.sn_releases = json.dumps(pack["sn_releases"])
        # Deactivate all previous rules from this pack before re-inserting
        await db.execute(
            update(AnalyzerRule)
            .where(AnalyzerRule.pack_id == pack_id)
            .values(active=False)
        )
    else:
        logger.info("Installing rule pack %s v%s", pack_id, version)
        db.add(RulePack(
            id=pack_id,
            version=version,
            name=pack["name"],
            description=pack.get("description"),
            publisher=pack["publisher"],
            published_at=datetime.fromisoformat(pack["published_at"]),
            sn_releases=json.dumps(pack["sn_releases"]),
        ))

    for rule in pack["rules"]:
        rule_sn_releases = rule.get("sn_releases") or pack["sn_releases"]
        rule_record = AnalyzerRule(
            id=rule["id"],
            pack_id=pack_id,
            pack_version=version,
            analyzer=rule["analyzer"],
            check_id=rule["check_id"],
            source=rule["source"],
            source_url=rule.get("source_url"),
            source_excerpt=rule.get("source_excerpt"),
            locked=rule.get("locked", False),
            sn_releases=json.dumps(rule_sn_releases),
            config_json=json.dumps(rule["config"]),
            active=True,
        )
        await db.merge(rule_record)

    await db.commit()
    logger.info("Rule pack %s v%s installed — %d rules", pack_id, version, len(pack["rules"]))
    return True
