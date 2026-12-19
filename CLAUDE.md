# CLAUDE.md

Project notes for Claude Code. Moved verbatim from ~/CLAUDE.md on 2026-11-28 so they load only in this repo.

## prism — ServiceNow Health Analyzer (`~/Developer/prism`)
FastAPI (Python) backend + React/Vite/Tailwind frontend. Analyzes ServiceNow instances against rule packs.
**Primary dev cycle is Docker-based.** The backend runs inside a container; `make restart` picks up code changes without a full rebuild.

```bash
cd ~/Developer/prism

make setup      # first-time: generates secrets, writes .env files, starts stack
make up         # start all services (detached)
make build      # rebuild containers then start
make restart    # restart API only — fastest way to pick up backend code changes
make logs       # tail API logs
make shell      # shell into API container
make frontend   # start Vite dev server (separate terminal)
make test       # run backend pytest suite
make down       # stop all services
make reset      # nuke containers + volumes + .env (re-run make setup after)
```

**Architecture:**
- `backend/app/main.py` — FastAPI entry point
- `backend/app/services/scan_service.py` — `ANALYZER_REGISTRY` (central registry of all analyzers)
- `backend/app/analyzers/` — extend `BaseAnalyzer` or `GenericTableAnalyzer`; add to `ANALYZER_REGISTRY` to activate
- `backend/app/api/` — route handlers
- `backend/app/db/` — SQLAlchemy async + Alembic migrations
- `backend/app/scheduler.py` — cron scheduling for automated scans
- `frontend/` — Vite + React + Tailwind

Adding an analyzer: write rules → extend `BaseAnalyzer` → register in `ANALYZER_REGISTRY`.
