"""
scheduler.py — APScheduler integration for recurring scans.
Loads active schedules from DB on startup, fires them via CronTrigger.
"""
import logging
from datetime import datetime, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger("prism.scheduler")
_scheduler = AsyncIOScheduler(timezone="UTC")


def get_scheduler() -> AsyncIOScheduler:
    return _scheduler


async def _run_scheduled_scan(schedule_id: str):
    """Job function: executed by APScheduler on each cron fire."""
    from app.db.database import SessionLocal
    from app.models.scheduled_scan import ScheduledScan
    from app.models.connection import SNConnection
    from app.services.scan_service import execute_scan, ScanError

    async with SessionLocal() as db:
        schedule = await db.get(ScheduledScan, schedule_id)
        if not schedule or not schedule.enabled:
            return

        conn = await db.get(SNConnection, schedule.connection_id)
        if not conn:
            logger.warning("Scheduled scan %s: connection %s not found", schedule_id, schedule.connection_id)
            return

        try:
            await execute_scan(conn, db)
            schedule.last_run_at = datetime.now(timezone.utc)
            await db.commit()
            logger.info("Scheduled scan complete: %s", schedule.label)
        except ScanError as e:
            logger.error("Scheduled scan failed: %s — %s", schedule.label, e)


def register_schedule(schedule_id: str, cron_expression: str, label: str):
    """Add or replace a job in the scheduler."""
    job_id = f"scan_{schedule_id}"
    try:
        parts = cron_expression.split()
        if len(parts) != 5:
            raise ValueError(f"Invalid cron expression: {cron_expression}")
        minute, hour, day, month, day_of_week = parts
        trigger = CronTrigger(
            minute=minute, hour=hour, day=day,
            month=month, day_of_week=day_of_week, timezone="UTC"
        )
        _scheduler.add_job(
            _run_scheduled_scan, trigger, args=[schedule_id],
            id=job_id, replace_existing=True, name=label,
        )
        logger.info("Registered schedule: %s (%s)", label, cron_expression)
    except Exception as e:
        logger.error("Failed to register schedule %s: %s", schedule_id, e)


def unregister_schedule(schedule_id: str):
    job_id = f"scan_{schedule_id}"
    try:
        _scheduler.remove_job(job_id)
    except Exception:
        pass


async def load_schedules_from_db():
    """Called on startup to restore all active schedules."""
    from app.db.database import SessionLocal
    from app.models.scheduled_scan import ScheduledScan
    from sqlalchemy import select

    async with SessionLocal() as db:
        schedules = (await db.execute(
            select(ScheduledScan).where(ScheduledScan.enabled == True)
        )).scalars().all()

    for s in schedules:
        register_schedule(s.id, s.cron_expression, s.label)
    logger.info("Loaded %d schedule(s) from DB", len(schedules))
