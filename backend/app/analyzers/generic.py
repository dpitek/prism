"""
analyzers/generic.py — Rule-driven table scan analyzer.

Handles any rule whose config contains: table, fields, query, limit.
Supports optional post-retrieval filtering via config keys:
  - filter_keyword: check that this string appears in the record's 'script' field
  - filter_field:   field to apply keyword filter against (default: "script")
  - script_length_threshold: client-side length filter on filter_field
  - density_field:  group-by field; emits one finding if groups exceed density_threshold
  - severity_above_threshold / critical_threshold: escalate severity if count >= threshold

Two-tier reporting:
  When customer_scope_filter=true the check runs twice:
    1. Unfiltered query → all records (customer + platform)
    2. Customer-filtered query → customer records only
  Platform count = all − customer. A [Platform Baseline] finding is emitted for the diff.
"""
import re
from app.analyzers.base import BaseAnalyzer, Finding, Severity


class GenericTableAnalyzer(BaseAnalyzer):
    name = "generic"

    async def run(self) -> list[Finding]:
        checks = (self.config or {}).get("checks", {})
        for check_id, cfg in checks.items():
            try:
                await self._run_check(check_id, cfg)
            except Exception as e:
                import logging
                logging.getLogger(f"prism.{self.name}").error(
                    "Check %s failed: %s", check_id, str(e)
                )
        return self.findings

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _fetch_and_filter(self, cfg: dict, query: str) -> tuple[int, list[str], dict]:
        """Fetch records for a given query string, apply post-retrieval filters,
        and return (count, affected_names, metadata)."""
        records = await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": query,
            "sysparm_limit": cfg.get("limit", 500),
        })

        # keyword filter
        if kw := cfg.get("filter_keyword"):
            field = cfg.get("filter_field", "script")
            records = [r for r in records if kw in (r.get(field) or "")]

        # script length filter
        if threshold := cfg.get("script_length_threshold"):
            field = cfg.get("filter_field", "script")
            records = [r for r in records if len(r.get(field) or "") > threshold]

        # density check
        if density_field := cfg.get("density_field"):
            density_threshold = cfg.get("density_threshold", 10)
            counts: dict[str, int] = {}
            for r in records:
                key = r.get(density_field, "unknown")
                counts[key] = counts.get(key, 0) + 1
            hot = sorted(
                [(k, v) for k, v in counts.items() if v > density_threshold],
                key=lambda x: x[1], reverse=True,
            )
            if not hot:
                return 0, [], {}
            count = len(hot)
            affected = [f"{k} ({v})" for k, v in hot[:30]]
            metadata = {"groups": dict(hot[:10])}
        else:
            count = len(records)
            if count == 0:
                return 0, [], {}
            name_field = cfg.get("name_field", "name")
            affected = [r.get(name_field, str(r.get("sys_id", ""))) for r in records[:30]]
            metadata = {}

        return count, affected, metadata

    async def _run_check(self, check_id: str, cfg: dict):
        two_tier = cfg.get("customer_scope_filter", False)

        # --- customer (or only) query ---
        customer_count, customer_affected, customer_meta = await self._fetch_and_filter(
            cfg, self._build_query(cfg)
        )

        # --- platform diff (only when two-tier is active) ---
        platform_count = 0
        if two_tier:
            all_count, _, _ = await self._fetch_and_filter(cfg, cfg["query"])
            platform_count = max(0, all_count - customer_count)

        if customer_count == 0 and platform_count == 0:
            return

        # severity escalation
        severity_str = cfg.get("severity", "medium")
        if above := cfg.get("severity_above_threshold"):
            if customer_count >= cfg.get("critical_threshold", 9999):
                severity_str = above
        customer_sev = Severity(severity_str)

        if customer_count > 0:
            title = cfg["title"].format(
                count=customer_count,
                threshold=cfg.get("density_threshold") or cfg.get("script_length_threshold") or customer_count,
            )
            self.add_finding(
                title=title,
                severity=customer_sev,
                origin="customer",
                description=cfg.get("description", ""),
                remediation=cfg.get("remediation", ""),
                ai_products_blocked=cfg.get("ai_products_blocked", []),
                affected_records=customer_affected,
                count=customer_count,
                metadata=customer_meta,
            )

        if platform_count > 0:
            self.add_platform_finding(cfg, customer_sev, platform_count)
