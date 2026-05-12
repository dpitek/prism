"""
api/notes.py — Audit-logged notes on scans and findings.

Routes (all under prefix /api/v1/reports):
  POST   /{scan_id}/notes                         create a new note
  GET    /{scan_id}/notes                         list current notes for a scan
  PATCH  /{scan_id}/notes/{thread_id}             edit (creates new audit version)
  GET    /{scan_id}/notes/{thread_id}/history     full version history for one note
"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.api.deps import require_api_key
from app.models.note import Note

router = APIRouter(dependencies=[Depends(require_api_key)])


# ─── Request / Response schemas ──────────────────────────────────────────────

class CreateNoteRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=10_000)
    author: str = Field(default="Unknown", max_length=120)
    note_type: str = Field(default="scan")       # "scan" | "finding"
    finding_index: Optional[int] = None
    finding_title: str = Field(default="")


class EditNoteRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=10_000)
    author: str = Field(default="Unknown", max_length=120)


class NoteHistoryEntry(BaseModel):
    id: str
    author: str
    content: str
    created_at: datetime
    version: int

    model_config = {"from_attributes": True}


class NoteResponse(BaseModel):
    id: str
    thread_id: str
    scan_id: str
    note_type: str
    finding_index: Optional[int]
    finding_title: str
    author: str
    content: str
    created_at: datetime
    version: int
    is_current: bool
    history: list[NoteHistoryEntry] = []

    model_config = {"from_attributes": True}


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _to_response(note: Note, history: list[Note] | None = None) -> NoteResponse:
    return NoteResponse(
        id=note.id,
        thread_id=note.thread_id,
        scan_id=note.scan_id,
        note_type=note.note_type,
        finding_index=note.finding_index,
        finding_title=note.finding_title,
        author=note.author,
        content=note.content,
        created_at=note.created_at,
        version=note.version,
        is_current=note.is_current,
        history=[
            NoteHistoryEntry(
                id=h.id,
                author=h.author,
                content=h.content,
                created_at=h.created_at,
                version=h.version,
            )
            for h in (history or [])
        ],
    )


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/{scan_id}/notes", response_model=NoteResponse, status_code=201)
async def create_note(
    scan_id: str,
    req: CreateNoteRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new note on a scan or one of its findings."""
    thread_id = str(uuid.uuid4())
    note = Note(
        id=str(uuid.uuid4()),
        thread_id=thread_id,
        scan_id=scan_id,
        note_type=req.note_type,
        finding_index=req.finding_index,
        finding_title=req.finding_title,
        author=req.author,
        content=req.content,
        version=1,
        is_current=True,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return _to_response(note)


@router.get("/{scan_id}/notes", response_model=list[NoteResponse])
async def list_notes(
    scan_id: str,
    include_history: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Return all current notes for a scan. Pass include_history=true to embed edit trails."""
    current_notes = (
        await db.execute(
            select(Note)
            .where(Note.scan_id == scan_id, Note.is_current == True)
            .order_by(Note.note_type, Note.finding_index.asc().nulls_first(), Note.created_at)
        )
    ).scalars().all()

    if not include_history or not current_notes:
        return [_to_response(n) for n in current_notes]

    thread_ids = [n.thread_id for n in current_notes]
    old_versions = (
        await db.execute(
            select(Note)
            .where(Note.thread_id.in_(thread_ids), Note.is_current == False)
            .order_by(Note.thread_id, Note.version)
        )
    ).scalars().all()

    history_map: dict[str, list[Note]] = {}
    for h in old_versions:
        history_map.setdefault(h.thread_id, []).append(h)

    return [_to_response(n, history_map.get(n.thread_id)) for n in current_notes]


@router.patch("/{scan_id}/notes/{thread_id}", response_model=NoteResponse)
async def edit_note(
    scan_id: str,
    thread_id: str,
    req: EditNoteRequest,
    db: AsyncSession = Depends(get_db),
):
    """Edit a note. Marks the existing version as superseded and creates a new one."""
    current = (
        await db.execute(
            select(Note).where(
                Note.thread_id == thread_id,
                Note.scan_id == scan_id,
                Note.is_current == True,
            )
        )
    ).scalar_one_or_none()

    if not current:
        raise HTTPException(status_code=404, detail="Note not found")

    # Retire all versions (sets is_current=False for old versions)
    await db.execute(
        update(Note)
        .where(Note.thread_id == thread_id)
        .values(is_current=False)
    )

    new_note = Note(
        id=str(uuid.uuid4()),
        thread_id=thread_id,
        scan_id=current.scan_id,
        note_type=current.note_type,
        finding_index=current.finding_index,
        finding_title=current.finding_title,
        author=req.author,
        content=req.content,
        version=current.version + 1,
        is_current=True,
    )
    db.add(new_note)
    await db.commit()
    await db.refresh(new_note)
    return _to_response(new_note)


@router.get("/{scan_id}/notes/{thread_id}/history", response_model=list[NoteHistoryEntry])
async def get_note_history(
    scan_id: str,
    thread_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the full edit history for a single note thread, oldest-first."""
    versions = (
        await db.execute(
            select(Note)
            .where(Note.thread_id == thread_id, Note.scan_id == scan_id)
            .order_by(Note.version)
        )
    ).scalars().all()

    if not versions:
        raise HTTPException(status_code=404, detail="Note not found")

    return [
        NoteHistoryEntry(
            id=v.id,
            author=v.author,
            content=v.content,
            created_at=v.created_at,
            version=v.version,
        )
        for v in versions
    ]
