# Contributing to Prism

Thanks for your interest. Here's what you need to know.

---

## Ways to contribute

- **New analyzers** — ServiceNow tables/patterns not yet covered
- **Rule pack improvements** — better thresholds, new rules, additional SN release coverage
- **Bug fixes** — open an issue first if the fix is non-trivial
- **Documentation** — corrections, examples, deployment guides

---

## Before you start

Open an issue describing what you want to build. This avoids duplicate work and lets us give feedback on approach before you invest time.

For small fixes (typos, obvious bugs) — just open a PR.

---

## Development setup

```bash
git clone https://github.com/your-org/prism.git
cd prism

# Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # fill in secrets
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

---

## Adding an analyzer

1. **Write rules** — use `tools/compiler/compile.py` to extract candidates from ServiceNow docs, or write them manually following the schema in `tools/compiler/schema.json`

2. **Review rules** — every rule needs:
   - `source` — where it comes from (`servicenow_docs`, `partner_methodology`, `field_validated`, `community`)
   - `source_url` — link to the reference
   - `source_excerpt` — verbatim quote that grounds the rule
   - `sn_releases` — which SN releases it applies to

3. **Create the analyzer** — extend `BaseAnalyzer` for custom logic, or add a thin subclass of `GenericTableAnalyzer` in `extended.py` for standard table-scan rules

4. **Register it** — add to `ANALYZER_REGISTRY` in `backend/app/services/scan_service.py`

5. **Test against a real instance** — include at least one result showing the rule fires correctly and the two-tier split works as expected

---

## Rule pack versioning

- Packs are named `prism-base-vX.Y.Z.json`
- Minor version bump (`1.2.0 → 1.3.0`) for new rules or threshold changes
- Major version bump (`1.x → 2.0`) for breaking schema changes
- Update `BASE_PACK` in `backend/app/db/seeds.py` to point to the new pack

---

## Pull request checklist

- [ ] `npm run build` passes with no errors
- [ ] `pytest` passes
- [ ] No hardcoded credentials, personal information, or real instance URLs in code
- [ ] New rules have full provenance fields
- [ ] README updated if routes, analyzers, or env vars changed

---

## Code style

- **Python** — no formatter enforced yet; follow existing style (type hints, async, docstrings on public methods)
- **JavaScript** — no linter enforced yet; match existing patterns (functional components, TanStack Query for data fetching)
- Keep components small and focused

---

## Reporting security issues

Do not open a public issue for security vulnerabilities. Email the maintainers directly (see GitHub profile).
