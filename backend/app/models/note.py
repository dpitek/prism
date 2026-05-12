"""
models/note.py — Audit-logged notes on scans and individual findings.

Every note write (create or edit) is a new row. Notes are never mutated.
thread_id groups all versions of the same note together.
is_current=True marks the live version; older versions have is_current=False.

note_type:
  "scan"    — attached to the scan as a whole
  "finding" — attached to a specific finding (by finding_index in findings_json)
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Integer, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.models.connection import Base


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # Groups all versions of the same logical note
    thread_id: Mapped[str] = mapped_column(String, nullable=False, index=True)

    scan_id: Mapped[str] = mapped_column(String, nullable=False, index=True)

    # "scan" | "finding"
    note_type: Mapped[str] = mapped_column(String(20), nullable=False, default="scan")

    # Null for scan-level notes; 0-based index into findings_json for finding notes
    finding_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Denormalized for display without re-fetching the full findings array
    finding_title: Mapped[str] = mapped_column(String(500), nullable=False, default="")

    # Who wrote this version
    author: Mapped[str] = mapped_column(String(120), nullable=False, default="Unknown")

    # Note body
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # When this version was written
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # 1 = original, 2 = first edit, etc.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # True only for the latest version of each thread
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
