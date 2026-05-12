"""
analyzers/extended.py — Thin analyzer subclasses for all rule namespaces beyond
workflow_analyzer and business_rule_analyzer. Each class maps one-to-one with
an analyzer name in the rule pack, inheriting all scan logic from GenericTableAnalyzer.
"""
from app.analyzers.generic import GenericTableAnalyzer


class ScriptIncludeAnalyzer(GenericTableAnalyzer):
    name = "script_include_analyzer"


class ScheduledJobAnalyzer(GenericTableAnalyzer):
    name = "scheduled_job_analyzer"


class UIActionAnalyzer(GenericTableAnalyzer):
    name = "ui_action_analyzer"


class DataPolicyAnalyzer(GenericTableAnalyzer):
    name = "data_policy_analyzer"


class CatalogAnalyzer(GenericTableAnalyzer):
    name = "catalog_analyzer"


class KnowledgeAnalyzer(GenericTableAnalyzer):
    name = "knowledge_analyzer"


class VirtualAgentAnalyzer(GenericTableAnalyzer):
    name = "virtual_agent_analyzer"


class CMDBAnalyzer(GenericTableAnalyzer):
    name = "cmdb_analyzer"


class FlowAnalyzer(GenericTableAnalyzer):
    name = "flow_analyzer"


class IntegrationAnalyzer(GenericTableAnalyzer):
    name = "integration_analyzer"


class ScopedAppAnalyzer(GenericTableAnalyzer):
    name = "scoped_app_analyzer"


class ACLAnalyzer(GenericTableAnalyzer):
    name = "acl_analyzer"


class UpdateSetAnalyzer(GenericTableAnalyzer):
    name = "update_set_analyzer"


class ClientScriptAnalyzer(GenericTableAnalyzer):
    name = "client_script_analyzer"
