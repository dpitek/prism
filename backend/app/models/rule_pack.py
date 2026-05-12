import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Boolean, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.connection import Base


class RulePack(Base):
    """Metadata for an installed rule pack."""
    __tablename__ = "rule_packs"

    id: Mapped[str] = mapped_column(String, primary_key=True)           # e.g. "prism-base"
    version: Mapped[str] = mapped_column(String, nullable=False)         # "1.0.0"
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    publisher: Mapped[str] = mapped_column(String, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    installed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sn_releases: Mapped[str] = mapped_column(Text, nullable=False)       # JSON array


class AnalyzerRule(Base):
    """
    A single check definition, sourced from a rule pack.
    config_json holds the full check config (table, query, thresholds, text).
    Customers may override severity/thresholds via RuleOverride; locked rules cannot be disabled.
    """
    __tablename__ = "analyzer_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True)            # "wf.legacy_workflows"
    pack_id: Mapped[str] = mapped_column(String, nullable=False)
    pack_version: Mapped[str] = mapped_column(String, nullable=False)
    analyzer: Mapped[str] = mapped_column(String, nullable=False)        # "workflow_analyzer"
    check_id: Mapped[str] = mapped_column(String, nullable=False)        # "legacy_workflows"
    source: Mapped[str] = mapped_column(String, nullable=False)          # "servicenow_docs" | ...
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    source_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    sn_releases: Mapped[str] = mapped_column(Text, nullable=False)       # JSON array
    config_json: Mapped[str] = mapped_column(Text, nullable=False)       # full check config
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class RuleOverride(Base):
    """
    Customer-defined override for a specific rule.
    connection_id=None means global; a set connection_id scopes it to one instance.
    config_patch is a partial JSON object merged on top of the rule's config_json.
    Locked rules: severity and threshold patches are allowed; active=False is not.
    """
    __tablename__ = "rule_overrides"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    rule_id: Mapped[str] = mapped_column(String, nullable=False)
    connection_id: Mapped[str | None] = mapped_column(String, nullable=True)
    config_patch: Mapped[str] = mapped_column(Text, nullable=False)      # partial JSON
    active: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # None = inherit
    reason: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    created_by: Mapped[str | None] = mapped_column(String, nullable=True)
