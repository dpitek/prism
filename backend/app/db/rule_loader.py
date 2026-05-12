"""
db/rule_loader.py — Resolves effective rules for a scan.
Loads active AnalyzerRule records, applies RuleOverride patches
(connection-specific overrides win over global ones), and returns
the config dict the analyzers expect.
"""
import json
import logging
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.rule_pack import AnalyzerRule, RuleOverride

logger = logging.getLogger("prism.rule_loader")


class RuleLoader:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def load(self, connection_id: str | None = None) -> dict[str, dict]:
        """
        Returns effective rules for all analyzers as:
          { analyzer_name: { "checks": { check_id: config_dict } } }

        Override resolution order (highest wins):
          1. Connection-specific override
          2. Global override
          3. Pack default
        """
        rules = (await self.db.execute(
            select(AnalyzerRule).where(AnalyzerRule.active == True)
        )).scalars().all()

        overrides = (await self.db.execute(
            select(RuleOverride).where(
                or_(
                    RuleOverride.connection_id == None,
                    RuleOverride.connection_id == connection_id,
                )
            )
        )).scalars().all()

        # Build override map: rule_id → merged patch (global first, connection-specific on top)
        override_map: dict[str, dict] = {}
        active_map: dict[str, bool | None] = {}

        for ov in sorted(overrides, key=lambda o: o.connection_id is not None):
            patch = json.loads(ov.config_patch)
            override_map[ov.rule_id] = {**override_map.get(ov.rule_id, {}), **patch}
            if ov.active is not None:
                active_map[ov.rule_id] = ov.active

        result: dict[str, dict] = {}
        for rule in rules:
            # Respect active override (locked rules cannot be disabled)
            if not rule.locked and active_map.get(rule.rule_id if hasattr(rule, 'rule_id') else rule.id) is False:
                continue

            config = {**json.loads(rule.config_json), **override_map.get(rule.id, {})}

            if rule.analyzer not in result:
                result[rule.analyzer] = {"checks": {}}
            result[rule.analyzer]["checks"][rule.check_id] = config

        logger.debug(
            "Loaded %d rules across %d analyzers (connection=%s)",
            sum(len(v["checks"]) for v in result.values()),
            len(result),
            connection_id or "global",
        )
        return result
