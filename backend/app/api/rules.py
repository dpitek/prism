"""
api/rules.py — Rule pack and analyzer rule management.
Supports viewing installed packs, inspecting rules with provenance,
applying overrides, and installing new packs.
"""
import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.db.database import get_db
from app.db.seeds import install_pack_from_dict
from app.models.rule_pack import RulePack, AnalyzerRule, RuleOverride

logger = logging.getLogger("prism.rules")
router = APIRouter(dependencies=[Depends(require_api_key)])


# ── Response models ───────────────────────────────────────────────────────────

class PackResponse(BaseModel):
    id: str
    version: str
    name: str
    description: str | None
    publisher: str
    published_at: str
    installed_at: str
    active: bool
    sn_releases: list[str]
    rule_count: int = 0


class RuleResponse(BaseModel):
    id: str
    pack_id: str
    pack_version: str
    analyzer: str
    check_id: str
    source: str
    source_url: str | None
    source_excerpt: str | None
    locked: bool
    sn_releases: list[str]
    config: dict
    active: bool
    has_override: bool = False


class OverrideRequest(BaseModel):
    config_patch: dict
    active: bool | None = None
    reason: str
    connection_id: str | None = None
    created_by: str | None = None


class OverrideResponse(BaseModel):
    id: str
    rule_id: str
    connection_id: str | None
    config_patch: dict
    active: bool | None
    reason: str
    created_at: str


# ── Packs ─────────────────────────────────────────────────────────────────────

@router.get("/packs", response_model=list[PackResponse])
async def list_packs(db: AsyncSession = Depends(get_db)):
    packs = (await db.execute(select(RulePack).order_by(RulePack.installed_at.desc()))).scalars().all()
    result = []
    for pack in packs:
        rule_count = len((await db.execute(
            select(AnalyzerRule.id).where(
                AnalyzerRule.pack_id == pack.id, AnalyzerRule.active == True
            )
        )).all())
        result.append(PackResponse(
            id=pack.id,
            version=pack.version,
            name=pack.name,
            description=pack.description,
            publisher=pack.publisher,
            published_at=pack.published_at.isoformat(),
            installed_at=pack.installed_at.isoformat(),
            active=pack.active,
            sn_releases=json.loads(pack.sn_releases),
            rule_count=rule_count,
        ))
    return result


@router.post("/packs/install", status_code=201)
async def install_pack(pack: dict, db: AsyncSession = Depends(get_db)):
    """Install or upgrade a rule pack from a JSON body conforming to the rule pack schema."""
    for required in ["pack_id", "version", "rules"]:
        if required not in pack:
            raise HTTPException(status_code=422, detail=f"Missing required field: {required}")
    installed = await install_pack_from_dict(db, pack)
    return {"installed": installed, "pack_id": pack["pack_id"], "version": pack["version"]}


@router.post("/packs/install-from-url", status_code=201)
async def install_pack_from_url(body: dict, db: AsyncSession = Depends(get_db)):
    """Fetch a rule pack JSON from a URL and install it."""
    url = body.get("url", "").strip()
    if not url:
        raise HTTPException(status_code=422, detail="url is required")
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url, headers={"Accept": "application/json"})
            resp.raise_for_status()
            pack = resp.json()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch pack from URL: {e}")

    for required in ["pack_id", "version", "rules"]:
        if required not in pack:
            raise HTTPException(status_code=422, detail=f"Missing required field in fetched pack: {required}")

    installed = await install_pack_from_dict(db, pack)
    return {"installed": installed, "pack_id": pack["pack_id"], "version": pack["version"], "source_url": url}


# ── Rules ─────────────────────────────────────────────────────────────────────

def _rule_to_response(rule: AnalyzerRule, override_ids: set[str]) -> RuleResponse:
    return RuleResponse(
        id=rule.id,
        pack_id=rule.pack_id,
        pack_version=rule.pack_version,
        analyzer=rule.analyzer,
        check_id=rule.check_id,
        source=rule.source,
        source_url=rule.source_url,
        source_excerpt=rule.source_excerpt,
        locked=rule.locked,
        sn_releases=json.loads(rule.sn_releases),
        config=json.loads(rule.config_json),
        active=rule.active,
        has_override=rule.id in override_ids,
    )


@router.get("/", response_model=list[RuleResponse])
async def list_rules(
    analyzer: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(AnalyzerRule).where(AnalyzerRule.active == True)
    if analyzer:
        q = q.where(AnalyzerRule.analyzer == analyzer)
    rules = (await db.execute(q.order_by(AnalyzerRule.analyzer, AnalyzerRule.id))).scalars().all()

    override_ids = {
        row[0] for row in (await db.execute(select(RuleOverride.rule_id).distinct())).all()
    }
    return [_rule_to_response(r, override_ids) for r in rules]


@router.get("/{rule_id}", response_model=RuleResponse)
async def get_rule(rule_id: str, db: AsyncSession = Depends(get_db)):
    rule = await db.get(AnalyzerRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    override_ids = {
        row[0] for row in (await db.execute(select(RuleOverride.rule_id).distinct())).all()
    }
    return _rule_to_response(rule, override_ids)


# ── Overrides ─────────────────────────────────────────────────────────────────

@router.get("/{rule_id}/overrides", response_model=list[OverrideResponse])
async def list_overrides(rule_id: str, db: AsyncSession = Depends(get_db)):
    overrides = (await db.execute(
        select(RuleOverride).where(RuleOverride.rule_id == rule_id)
    )).scalars().all()
    return [
        OverrideResponse(
            id=ov.id, rule_id=ov.rule_id, connection_id=ov.connection_id,
            config_patch=json.loads(ov.config_patch), active=ov.active,
            reason=ov.reason, created_at=ov.created_at.isoformat(),
        )
        for ov in overrides
    ]


@router.put("/{rule_id}/override", response_model=OverrideResponse, status_code=201)
async def set_override(rule_id: str, req: OverrideRequest, db: AsyncSession = Depends(get_db)):
    """Create or replace an override for a rule. Locked rules cannot have active=False."""
    rule = await db.get(AnalyzerRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    if rule.locked and req.active is False:
        raise HTTPException(status_code=422, detail="Locked rules cannot be disabled")

    # Upsert: replace existing override for same rule + connection scope
    existing = (await db.execute(
        select(RuleOverride).where(
            RuleOverride.rule_id == rule_id,
            RuleOverride.connection_id == req.connection_id,
        )
    )).scalar_one_or_none()

    if existing:
        existing.config_patch = json.dumps(req.config_patch)
        existing.active = req.active
        existing.reason = req.reason
        existing.created_by = req.created_by
        ov = existing
    else:
        ov = RuleOverride(
            rule_id=rule_id,
            connection_id=req.connection_id,
            config_patch=json.dumps(req.config_patch),
            active=req.active,
            reason=req.reason,
            created_by=req.created_by,
        )
        db.add(ov)

    await db.commit()
    await db.refresh(ov)
    return OverrideResponse(
        id=ov.id, rule_id=ov.rule_id, connection_id=ov.connection_id,
        config_patch=json.loads(ov.config_patch), active=ov.active,
        reason=ov.reason, created_at=ov.created_at.isoformat(),
    )


@router.delete("/{rule_id}/override", status_code=204)
async def delete_override(
    rule_id: str,
    connection_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Remove an override. Omit connection_id to remove the global override."""
    ov = (await db.execute(
        select(RuleOverride).where(
            RuleOverride.rule_id == rule_id,
            RuleOverride.connection_id == connection_id,
        )
    )).scalar_one_or_none()
    if not ov:
        raise HTTPException(status_code=404, detail="Override not found")
    await db.delete(ov)
    await db.commit()
