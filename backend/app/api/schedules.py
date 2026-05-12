"""
api/schedules.py — CRUD for recurring scan schedules.
"""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from apscheduler.triggers.cron import CronTrigger

from app.api.deps import require_api_key
from app.db.database import get_db
from app.models.scheduled_scan import ScheduledScan
from app.models.connection import SNConnection
from app.scheduler import register_schedule, unregister_schedule

logger = logging.getLogger("prism.schedules")
router = APIRouter(dependencies=[Depends(require_api_key)])

PRESETS = {
    "hourly":  "0 * * * *",
    "daily":   "0 6 * * *",
    "weekly":  "0 6 * * 1",
    "monthly": "0 6 1 * *",
}


class CreateScheduleRequest(BaseModel):
    connection_id: str
    label: str
    cron_expression: str
    enabled: bool = True


class ScheduleResponse(BaseModel):
    id: str
    connection_id: str
    label: str
    cron_expression: str
    enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


def _validate_cron(expr: str):
    try:
        parts = expr.strip().split()
        if len(parts) != 5:
            raise ValueError
        minute, hour, day, month, dow = parts
        CronTrigger(minute=minute, hour=hour, day=day, month=month, day_of_week=dow)
    except Exception:
        raise HTTPException(status_code=422, detail=f"Invalid cron expression: '{expr}'. Expected 5 fields (min hour day month weekday).")


@router.get("/presets")
async def list_presets():
    return PRESETS


@router.post("/", response_model=ScheduleResponse, status_code=201)
async def create_schedule(req: CreateScheduleRequest, db: AsyncSession = Depends(get_db)):
    conn = await db.get(SNConnection, req.connection_id)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    _validate_cron(req.cron_expression)

    schedule = ScheduledScan(
        connection_id=req.connection_id,
        label=req.label,
        cron_expression=req.cron_expression.strip(),
        enabled=req.enabled,
    )
    db.add(schedule)
    await db.commit()
    await db.refresh(schedule)

    if schedule.enabled:
        register_schedule(schedule.id, schedule.cron_expression, schedule.label)

    logger.info("Schedule created: %s (%s)", schedule.label, schedule.cron_expression)
    return schedule


@router.get("/", response_model=list[ScheduleResponse])
async def list_schedules(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ScheduledScan).order_by(ScheduledScan.created_at.desc()))).scalars().all()
    return rows


@router.patch("/{schedule_id}/toggle", response_model=ScheduleResponse)
async def toggle_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    schedule = await db.get(ScheduledScan, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    schedule.enabled = not schedule.enabled
    await db.commit()
    await db.refresh(schedule)

    if schedule.enabled:
        register_schedule(schedule.id, schedule.cron_expression, schedule.label)
    else:
        unregister_schedule(schedule.id)
    return schedule


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(schedule_id: str, db: AsyncSession = Depends(get_db)):
    schedule = await db.get(ScheduledScan, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    unregister_schedule(schedule.id)
    await db.delete(schedule)
    await db.commit()
