from app.analyzers.base import BaseAnalyzer, Finding, Severity


class WorkflowAnalyzer(BaseAnalyzer):
    name = "workflow_analyzer"
    rules_file = "workflows.json"

    async def run(self) -> list[Finding]:
        await self._check_legacy_workflows()
        await self._check_workflow_versions()
        await self._check_subflows_in_legacy()
        return self.findings

    async def _check_legacy_workflows(self):
        cfg = self.config["checks"]["legacy_workflows"]
        two_tier = cfg.get("customer_scope_filter", False)

        customer_records = await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": self._build_query(cfg),
            "sysparm_limit": cfg["limit"],
        })

        platform_count = 0
        if two_tier:
            all_records = await self.client.get(cfg["table"], {
                "sysparm_fields": cfg["fields"],
                "sysparm_query": cfg["query"],
                "sysparm_limit": cfg["limit"],
            })
            platform_count = max(0, len(all_records) - len(customer_records))

        count = len(customer_records)
        threshold = cfg.get("critical_threshold", 20)
        sev = Severity(cfg["severity_above_threshold"] if count > threshold else cfg["severity"])

        if count > 0:
            names = [r.get("name", "unknown") for r in customer_records]
            self.add_finding(
                title=cfg["title"].format(count=count),
                severity=sev,
                origin="customer",
                description=cfg["description"],
                affected_records=names[:50],
                count=count,
                remediation=cfg["remediation"],
                ai_products_blocked=cfg["ai_products_blocked"],
                metadata={"sample_names": names[:10]},
            )
        if platform_count > 0:
            self.add_platform_finding(cfg, sev, platform_count)

    async def _check_workflow_versions(self):
        cfg = self.config["checks"]["workflow_versions"]
        two_tier = cfg.get("customer_scope_filter", False)

        customer_records = await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": self._build_query(cfg),
            "sysparm_limit": cfg["limit"],
        })

        platform_count = 0
        if two_tier:
            all_records = await self.client.get(cfg["table"], {
                "sysparm_fields": cfg["fields"],
                "sysparm_query": cfg["query"],
                "sysparm_limit": cfg["limit"],
            })
            platform_count = max(0, len(all_records) - len(customer_records))

        sev = Severity(cfg["severity"])
        if customer_records:
            self.add_finding(
                title=cfg["title"].format(count=len(customer_records)),
                severity=sev,
                origin="customer",
                description=cfg["description"],
                count=len(customer_records),
                remediation=cfg["remediation"],
                ai_products_blocked=cfg["ai_products_blocked"],
            )
        if platform_count > 0:
            self.add_platform_finding(cfg, sev, platform_count)

    async def _check_subflows_in_legacy(self):
        cfg = self.config["checks"]["subflows_in_legacy"]
        two_tier = cfg.get("customer_scope_filter", False)

        customer_records = await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": self._build_query(cfg),
            "sysparm_limit": cfg["limit"],
        })

        platform_count = 0
        if two_tier:
            all_records = await self.client.get(cfg["table"], {
                "sysparm_fields": cfg["fields"],
                "sysparm_query": cfg["query"],
                "sysparm_limit": cfg["limit"],
            })
            platform_count = max(0, len(all_records) - len(customer_records))

        sev = Severity(cfg["severity"])
        if customer_records:
            self.add_finding(
                title=cfg["title"].format(count=len(customer_records)),
                severity=sev,
                origin="customer",
                description=cfg["description"],
                count=len(customer_records),
                remediation=cfg["remediation"],
                ai_products_blocked=cfg["ai_products_blocked"],
            )
        if platform_count > 0:
            self.add_platform_finding(cfg, sev, platform_count)
