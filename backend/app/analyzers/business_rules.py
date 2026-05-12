from app.analyzers.base import BaseAnalyzer, Finding, Severity


class BusinessRuleAnalyzer(BaseAnalyzer):
    name = "business_rule_analyzer"
    rules_file = "business_rules.json"

    async def run(self) -> list[Finding]:
        await self._check_high_complexity_brs()
        await self._check_abort_brs()
        await self._check_br_count_by_table()
        return self.findings

    async def _check_high_complexity_brs(self):
        cfg = self.config["checks"]["high_complexity"]
        threshold = cfg["script_length_threshold"]
        two_tier = cfg.get("customer_scope_filter", False)

        def _filter(records):
            return [r for r in records if len(r.get("script") or "") > threshold]

        customer_records = _filter(await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": self._build_query(cfg),
            "sysparm_limit": cfg["limit"],
        }))

        platform_count = 0
        if two_tier:
            all_records = _filter(await self.client.get(cfg["table"], {
                "sysparm_fields": cfg["fields"],
                "sysparm_query": cfg["query"],
                "sysparm_limit": cfg["limit"],
            }))
            platform_count = max(0, len(all_records) - len(customer_records))

        sev = Severity(cfg["severity"])
        if customer_records:
            self.add_finding(
                title=cfg["title"].format(count=len(customer_records), threshold=threshold),
                severity=sev,
                origin="customer",
                description=cfg["description"],
                affected_records=[r.get("name", "") for r in customer_records][:30],
                count=len(customer_records),
                remediation=cfg["remediation"],
                ai_products_blocked=cfg["ai_products_blocked"],
            )
        if platform_count > 0:
            self.add_platform_finding(cfg, sev, platform_count)

    async def _check_abort_brs(self):
        cfg = self.config["checks"]["abort_action"]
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

    async def _check_br_count_by_table(self):
        cfg = self.config["checks"]["br_density"]
        threshold = cfg["density_threshold"]
        two_tier = cfg.get("customer_scope_filter", False)

        def _hot_tables(records):
            table_counts: dict[str, int] = {}
            for r in records:
                t = r.get("collection", "unknown")
                table_counts[t] = table_counts.get(t, 0) + 1
            return sorted(
                [(t, c) for t, c in table_counts.items() if c > threshold],
                key=lambda x: x[1], reverse=True,
            )

        customer_records = await self.client.get(cfg["table"], {
            "sysparm_fields": cfg["fields"],
            "sysparm_query": self._build_query(cfg),
            "sysparm_limit": cfg["limit"],
        })
        hot = _hot_tables(customer_records)

        platform_count = 0
        if two_tier:
            all_records = await self.client.get(cfg["table"], {
                "sysparm_fields": cfg["fields"],
                "sysparm_query": cfg["query"],
                "sysparm_limit": cfg["limit"],
            })
            all_hot = _hot_tables(all_records)
            platform_count = max(0, len(all_hot) - len(hot))

        sev = Severity(cfg["severity"])
        if hot:
            self.add_finding(
                title=cfg["title"].format(count=len(hot), threshold=threshold),
                severity=sev,
                origin="customer",
                description=cfg["description"],
                count=len(hot),
                remediation=cfg["remediation"],
                ai_products_blocked=cfg["ai_products_blocked"],
                metadata={"top_tables": dict(hot[:10])},
            )
        if platform_count > 0:
            self.add_platform_finding(cfg, sev, platform_count)
