# Prism — ServiceNow Platform Intelligence

Prism is an open-source, read-only scanning platform that analyzes a ServiceNow instance and surfaces blockers to AI feature adoption — Now Assist, Flow Analytics, Process Mining, Virtual Agent.

Connect an instance → run a scan → get a prioritized report. Customer customizations are separated from OOB platform content so results are always actionable.

---

## What it does

- **Scans 16 areas** across business rules, workflows, script includes, scheduled jobs, UI actions, flows, integrations, CMDB, ACLs, scoped apps, update sets, client scripts, and more
- **Two-tier findings** — customer customizations (actionable, counted in stats) separated from platform baseline (OOB content, informational only)
- **Analyst notes** — scan-level and finding-level notes with full edit history; append-only audit trail
- **Scheduled scans** — cron schedule per connection; findings accumulate automatically
- **Trend dashboard** — per-scan severity history with instance-level health indicators
- **Markdown export** — full report with embedded notes, ready to share or file
- **Rule packs** — versioned JSON rule bundles; tune any threshold per-connection without modifying the pack
- **Multiple auth methods** — OAuth 2.0 client credentials, basic auth, bearer token

---

## Quickstart

**Requirements:** Docker Desktop · Python 3.9+ · Node.js 18+

```bash
git clone https://github.com/your-org/prism.git
cd prism
./setup.sh
```

`setup.sh` handles everything:
- Generates all secrets (random, never default values)
- Assigns random ports for API and frontend
- Writes `.env` files for backend and frontend
- Builds and starts the Docker stack
- Starts the frontend with HTTPS enabled
- Prints admin credentials (shown once — save them)

Open `https://localhost:<frontend-port>/login`. On first login you'll be prompted to set your username, password, email, and title.

---

## Authentication

Prism uses JWT-based authentication for the UI and X-API-Key for programmatic access.

### First login
1. Use the `admin` credentials printed by `setup.sh`
2. You'll be redirected to a **Setup Wizard** to:
   - Set a new username
   - Set a password (8+ characters, at least one special character)
   - Add your email address and title/role
   - You are assigned to the **Admin** group automatically
3. The `admin` bootstrap account is **permanently disabled** after this step

### UI login (JWT)
All browser requests use short-lived JWTs (8-hour TTL). Tokens are stored in `localStorage` and attached as `Authorization: Bearer <token>` headers. On expiry or 401, the app redirects to login automatically.

### API / programmatic access (X-API-Key)
All `/api/v1/*` routes accept `X-API-Key: <value>`. Use the key printed by `setup.sh` or create named, scoped keys in **Settings → API Keys**.

```bash
# API_PORT is printed by setup.sh (random, e.g. 8450)
curl -sk -H "X-API-Key: $API_KEY" https://localhost:$API_PORT/api/v1/connections/
```

### Swagger UI
Available at `https://localhost:<api-port>/docs` (development only). Click **Authorize** → enter the JWT from `POST /auth/login`.

---

## Security

| Layer | Mechanism |
|---|---|
| User passwords | bcrypt (cost=12) — adaptive, salted, never reversible |
| API keys | SHA-256 one-way hash — full key shown only at creation |
| ServiceNow credentials | Fernet AES-128-CBC — symmetric encryption, key in env |
| Transport | HTTPS end-to-end — self-signed cert on both API (uvicorn) and frontend (Vite) |
| Brute force | 5 attempts → 15-min account lockout; 5 req/min rate limit on login |
| Request size | 1 MB body cap |
| Bootstrap lockout | `admin` env-var account disabled once first DB user is created |
| Headers | CSP, HSTS (production), X-Frame-Options, Referrer-Policy, Permissions-Policy |
| Ports | Randomized at install (API: 8100–8999, Frontend: 3100–3999) |
| Read-only | All ServiceNow calls are GET only; Prism never writes to your instance |
| Swagger UI | Dev-only; disabled in production |

---

## Common commands

```bash
make setup      # First-time setup — generates secrets and starts the stack
make up         # Start stack (detached)
make build      # Rebuild images and start
make down       # Stop stack
make restart    # Restart API only (no rebuild)
make logs       # Tail API logs
make frontend   # Start frontend dev server
make test       # Run backend tests
make reset      # Full wipe — containers, volumes, and .env files
```

---

## Connecting a ServiceNow instance

Prism supports three auth methods:

| Method | When to use |
|---|---|
| **OAuth 2.0 client credentials** | Recommended — no password stored, token auto-refreshes |
| **Basic auth** | Quick testing on a dev instance |
| **Bearer token** | Service account with a pre-obtained token |

### Setting up OAuth in ServiceNow

1. Go to **System OAuth › Application Registry › New**
2. Choose **"Create an OAuth API endpoint for external clients"**
3. Copy the **Client ID** and **Client Secret**
4. Grant the service account read access to the tables Prism scans

Add the connection in the Prism UI at **Connections › Add Connection**, or via API:

```bash
curl -sk -X POST https://localhost:$API_PORT/api/v1/connections/ \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "instance_url": "https://your-instance.service-now.com",
    "auth_type": "oauth_client_credentials",
    "client_id": "your-client-id",
    "client_secret": "your-client-secret",
    "label": "Production"
  }'
```

---

## Two-tier reporting

Every scan produces two categories of findings:

| Tier | `origin` | Counted in stats | Detail |
|---|---|---|---|
| **Customer** | `customer` | ✓ | Full list of affected records, remediation steps, notes |
| **Platform Baseline** | `platform` | ✗ | Count only — OOB content, no action required |

OOB ServiceNow ships with content that would otherwise trigger findings (legacy workflows, complex business rules). The platform baseline tier surfaces this separately so customer signal stays clean. On production instances `sys_customer_update=true` reliably identifies customer records.

---

## Analyzers

| Analyzer | Table(s) | Detects |
|---|---|---|
| `workflow_analyzer` | `wf_workflow`, `wf_workflow_version`, `wf_activity` | Legacy workflows, version proliferation, subflow misuse |
| `business_rule_analyzer` | `sys_script` | Complex / abort BRs, high BR density per table |
| `script_include_analyzer` | `sys_script_include` | Oversized or complex script includes |
| `scheduled_job_analyzer` | `sysauto_script` | High-frequency or conflicting scheduled jobs |
| `ui_action_analyzer` | `sys_ui_action` | Client-side scripts blocking AI workflows |
| `data_policy_analyzer` | `sys_data_policy2` | Restrictive data policies blocking AI field access |
| `catalog_analyzer` | `sc_cat_item`, `item_option_new` | Catalog complexity blocking Virtual Agent |
| `knowledge_analyzer` | `kb_knowledge` | Knowledge base gaps and quality issues |
| `virtual_agent_analyzer` | `sys_cs_topic` | Virtual Agent topic conflicts |
| `cmdb_analyzer` | `cmdb_ci` | CMDB health affecting Process Mining |
| `flow_analyzer` | `sys_hub_flow` | Flow Designer anti-patterns |
| `integration_analyzer` | `sys_web_service` | Integration blockers |
| `scoped_app_analyzer` | `sys_scope` | Scoped app configuration issues |
| `acl_analyzer` | `sys_security_acl` | ACLs blocking AI data access |
| `update_set_analyzer` | `sys_update_set` | Unmanaged update sets |
| `client_script_analyzer` | `sys_script_client` | Client scripts impacting performance |

---

## Rule packs

Rules ship as versioned JSON bundles in `backend/app/analyzers/rules/packs/`. The platform installs the current pack on startup automatically.

### Rule provenance fields

| Field | Purpose |
|---|---|
| `source` | `servicenow_docs` · `partner_methodology` · `field_validated` · `community` |
| `source_url` | Link to the authoritative reference |
| `source_excerpt` | Verbatim quote from the source that grounds the rule |
| `locked` | If `true`, rule can't be disabled (thresholds still overridable) |
| `sn_releases` | ServiceNow releases the rule applies to |
| `customer_scope_filter` | If `true`, dual-query for two-tier reporting runs automatically |

### Per-connection overrides

Resolution order: **connection override › global override › pack default**

```bash
curl -sk -X PUT https://localhost:$API_PORT/api/v1/rules/br.high_complexity/override \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "config_patch": {"script_length_threshold": 2000},
    "reason": "Org coding standards allow longer scripts",
    "connection_id": "<connection-id>"
  }'
```

---

## API reference

All `/api/v1/*` routes require `Authorization: Bearer <jwt>` or `X-API-Key: <value>`.

### Auth
| Method | Path | Description |
|---|---|---|
| `POST` | `/auth/login` | Validate credentials, receive JWT |
| `GET` | `/auth/me` | Validate current session |
| `POST` | `/auth/setup` | First-login profile setup (create DB user) |
| `POST` | `/auth/change-password` | Change password for authenticated user |

### Connections
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/connections/` | Register a ServiceNow instance |
| `GET` | `/api/v1/connections/` | List all connections |
| `GET` | `/api/v1/connections/{id}` | Get a connection |
| `DELETE` | `/api/v1/connections/{id}` | Remove a connection |
| `POST` | `/api/v1/connections/{id}/verify` | Re-test connectivity and refresh token |

### Scans
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/scans/` | Run all analyzers against a connection |

### Reports
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/reports/` | List scan summaries |
| `GET` | `/api/v1/reports/{scan_id}` | Full findings as JSON |
| `GET` | `/api/v1/reports/{scan_id}/markdown` | Full report as Markdown |
| `GET` | `/api/v1/reports/trends` | Per-day severity counts |

### Notes
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/reports/{scan_id}/notes` | Add a note |
| `GET` | `/api/v1/reports/{scan_id}/notes` | List current notes |
| `PATCH` | `/api/v1/reports/{scan_id}/notes/{thread_id}` | Edit a note (preserves audit trail) |
| `GET` | `/api/v1/reports/{scan_id}/notes/{thread_id}/history` | Full version history |

### Rules
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/rules/packs` | List installed rule packs |
| `POST` | `/api/v1/rules/packs/install` | Install a pack from JSON |
| `POST` | `/api/v1/rules/packs/install-from-url` | Install a pack from URL |
| `GET` | `/api/v1/rules/` | List all active rules |
| `GET` | `/api/v1/rules/{id}` | Get a single rule |
| `PUT` | `/api/v1/rules/{id}/override` | Create or replace an override |
| `DELETE` | `/api/v1/rules/{id}/override` | Remove an override |

### Schedules
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/schedules/` | List scheduled scans |
| `POST` | `/api/v1/schedules/` | Create a scheduled scan |
| `PATCH` | `/api/v1/schedules/{id}/toggle` | Enable or disable |
| `DELETE` | `/api/v1/schedules/{id}` | Remove a schedule |

### API Keys
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/keys/` | List named keys (hashed — full key shown only at creation) |
| `POST` | `/api/v1/keys/` | Create a named API key |
| `DELETE` | `/api/v1/keys/{id}` | Revoke a key |

---

## Environment variables

`setup.sh` generates all required values automatically.

| Variable | Required | Description |
|---|---|---|
| `APP_ENV` | No | `development` (default) · `staging` · `production` |
| `APP_SECRET_KEY` | Yes | JWT signing key — `openssl rand -hex 32` |
| `API_KEY` | Yes | Master API key for programmatic access |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://user:pass@host:5432/db` |
| `POSTGRES_PASSWORD` | Yes (Docker) | PostgreSQL container password |
| `ENCRYPTION_KEY` | Yes | Fernet key for SN credential encryption at rest |
| `ADMIN_USERNAME` | No | Bootstrap admin username (default: `admin`) |
| `ADMIN_PASSWORD` | Yes | Bootstrap admin password — generated by `setup.sh` |
| `API_PORT` | Yes | API container port — randomly assigned by `setup.sh` (8100–8999) |
| `FRONTEND_PORT` | Yes | Vite dev server port — randomly assigned by `setup.sh` (3100–3999) |
| `ALLOWED_ORIGINS` | No | CORS origins, comma-separated |
| `LOG_LEVEL` | No | Python log level (default: `INFO`) |

---

## Project structure

```
prism/
├── backend/
│   └── app/
│       ├── api/                  # Route handlers
│       │   ├── auth.py           # Login, setup, change-password
│       │   ├── connections.py
│       │   ├── scans.py
│       │   ├── reports.py
│       │   ├── notes.py
│       │   ├── rules.py
│       │   ├── schedules.py
│       │   ├── keys.py
│       │   └── deps.py           # Auth dependency (JWT + API key)
│       ├── analyzers/
│       │   ├── base.py           # BaseAnalyzer + Finding model
│       │   ├── generic.py        # Rule-driven scanner with two-tier support
│       │   ├── business_rules.py
│       │   ├── workflows.py
│       │   ├── extended.py       # Thin subclasses for remaining rule namespaces
│       │   └── rules/packs/      # Versioned rule pack JSON bundles
│       ├── auth/                 # OAuth2 · basic auth · Fernet encryption
│       ├── connectors/           # ServiceNow REST client
│       ├── db/
│       │   ├── database.py       # Async SQLAlchemy engine + session
│       │   ├── seeds.py          # Rule pack installer (runs on startup)
│       │   └── rule_loader.py    # Resolves effective rules with per-connection overrides
│       ├── models/               # ORM: Connection · ScanResult · Note · RulePack · APIKey · Schedule · User
│       └── services/
│           └── scan_service.py   # Core scan orchestration
├── frontend/
│   └── src/
│       ├── pages/                # Dashboard · Connections · Scans · Reports · Rules · Settings · Login · SetupWizard
│       ├── components/           # Layout (logout) · StatCard · SeverityBadge · ErrorState
│       └── api/                  # Axios client (JWT Bearer, 401 intercept, Vite proxy)
├── tools/
│   └── compiler/
│       ├── compile.py            # AI-assisted rule extractor (LLM API)
│       └── schema.json           # Rule pack JSON Schema
├── setup.sh                      # One-command install (random ports, HTTPS, secret gen)
├── Makefile                      # Dev shortcuts
└── docker-compose.yml
```

**Backend:** FastAPI 0.115 · SQLAlchemy 2 async · PostgreSQL 16 · bcrypt · PyJWT · slowapi · Fernet

**Frontend:** React 18 · Vite 5 (HTTPS) · Tailwind CSS · Recharts · TanStack Query v5 · React Router v6

---

## Development

### Adding an analyzer

1. Add rules to a pack in `backend/app/analyzers/rules/packs/`
2. For standard table scans, add a one-line subclass in `extended.py`:
   ```python
   class MyAnalyzer(GenericTableAnalyzer):
       name = "my_analyzer"
   ```
   Set `customer_scope_filter: true` and two-tier reporting is automatic.
3. For custom logic, extend `BaseAnalyzer` and implement `async def run()`
4. Register in `ANALYZER_REGISTRY` in `scan_service.py`

### Database migrations

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

> `init_db()` auto-creates tables on first run. Use Alembic before deploying to staging or production.

### Running tests

```bash
make test
# or: cd backend && pytest
```

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Open an issue before starting large changes.

---

## License

MIT
