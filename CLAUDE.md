# eRx Platform — Codebase Guide

HIPAA-compliant multi-agent electronic prescribing platform. 9 domain MCP servers orchestrated by a LangGraph StateGraph, all backed by MongoDB. No Redis, no Celery, no hardcoded SOP rules.

---

## Development Principles

These rules apply to every decision made in this codebase. They are non-negotiable.

**1. Research before building.** When a gap exists in the architecture or an unfamiliar problem arises, research the best available solution first — industry standards, HIPAA/DEA/CMS compliance requirements, framework documentation — before proposing or implementing anything. Never guess at regulatory requirements.

**2. Architecture and planning docs are the source of truth.** All implementation must conform to `eRx_Platform_Architecture_v4.docx` and `eRx_Platform_Planning_v4.docx`. When those docs and the code diverge, either update the docs to reflect a deliberate decision or fix the code. Silence the divergence by noting it — never leave it unresolved.

**3. Most optimal, testable, industry-standard, government-compliant approach always wins.** When there are multiple valid approaches, pick the one that is most verifiable (testable), most aligned with NCPDP/DEA/CMS/HIPAA standards, and most maintainable. Not the fastest to write.

**4. No hardcoded SOP rules, ever.** All SOP content lives in `state_sop_modules` in MongoDB. The engine is `sops/sop_injection.py`. If a new rule type is needed, add it to the collection — never inline it in Python.

**5. PHI discipline.** Every field marked PHI in `canonical_schemas.py` must be encrypted with `shared.security.encrypt_phi()` before any MongoDB write. PHI must never appear in logs, audit records, or error messages. Use `hash_for_audit()` for correlation identifiers in the audit log.

**6. Audit everything.** Every agent action that touches an order must produce an `audit_log` record via `shared.audit.write_audit()`. The audit log is insert-only — no updates, no deletes.

**7. Tests are mandatory, not optional.** Every tool function in every MCP server must have a unit test using `mongomock-motor`. Coverage target: 80% per domain agent. No agent ships without tests.

**8. Mock adapters for payer integrations.** Real NCPDP D.0 (270/271 eligibility) and payer portal connections require clearinghouse agreements. All payer I/O uses mock adapters in `agents/eligibility/mock_pbm.py` and `agents/prior_auth/mock_payer.py`. Mock responses must match the shape of real PBM responses.

---

## Repository Layout

```
erx-platform/
├── agents/                      # 9 FastMCP domain servers (one per domain)
│   ├── patient/                 # port 8101
│   ├── provider/                # port 8102
│   ├── prescriber/              # port 8103
│   ├── orders/                  # port 8104
│   ├── drug/                    # port 8105
│   ├── sig/                     # port 8106
│   ├── pharmacy/                # port 8107
│   ├── eligibility/             # port 8108
│   └── prior_auth/              # port 8109
│
├── orchestrator/                # LangGraph StateGraph + domain node functions
│   ├── main.py                  # Entry point — watches MongoDB Change Streams
│   ├── graph.py                 # StateGraph definition, edges, compile
│   └── nodes/                   # One async node function per domain
│
├── services/
│   └── gateway/                 # FastAPI — REST API + HTMX UI
│       ├── main.py
│       ├── routers/
│       │   ├── api.py           # /api/* JSON endpoints
│       │   └── ui.py            # / HTML routes
│       ├── templates/           # Jinja2 HTML templates
│       └── static/              # CSS, icons
│
├── shared/                      # Imported by every service
│   ├── db.py                    # Motor + Beanie init (call init_db() at startup)
│   ├── logging.py               # structlog config (call configure_logging(service))
│   ├── security.py              # Fernet PHI encryption, JWT, password hashing
│   └── audit.py                 # HIPAA audit log writer (append-only)
│
├── schemas/
│   └── canonical_schemas.py     # ALL Beanie document models + enums
│
├── sops/
│   └── sop_injection.py         # DB-driven SOP prompt assembly engine
│
├── db/
│   ├── setup/
│   │   └── init_collections.py  # Creates 11 collections + indexes (run once)
│   ├── seed-data/               # 9 domain seed modules + SOP seeds
│   │   └── erx_sop_seed.py      # 79 SOP rules (upsert-safe, run any time)
│   ├── scenarios/
│   │   └── seed_edge_cases.py   # 17 pipeline test scenarios (run separately)
│   └── run_seed.py              # Orchestrates full domain seed
│
├── infra/
│   ├── podman-compose.yml       # 13 containers
│   ├── mongo/init.js            # DB user creation (runs on first container start)
│   └── nginx/nginx.conf         # Reverse proxy config
│
├── Dockerfile                   # Shared image for all Python services
├── pyproject.toml               # All dependencies + tool config
├── Makefile                     # Developer commands (make dev, seed, lint, test)
└── .env.example                 # Environment variable template
```

---

## Key Architectural Rules

### 1. All SOP rules live in MongoDB — nothing hardcoded

SOP rules are in the `state_sop_modules` collection. The assembly engine is at `sops/sop_injection.py`.

```python
# In any domain agent node:
from sops.sop_injection import build_system_prompt

system_prompt = await build_system_prompt(
    domain="prescriber",
    patient_state="FL",
    prescriber_state="FL",
    drug_schedule=DEASchedule.CII,
)
```

Three layers assembled in order:
1. **Header** (`SOP-{DOMAIN}-HDR`) — role, authority, output contract
2. **Federal rules** — CMS, DEA, NCPDP, HIPAA (scope=FEDERAL)
3. **State rules** — filtered by patient/prescriber state + DEA schedule (scope=STATE)

To update a rule: insert new document (version+1, status=ACTIVE), set old to SUPERSEDED. No deploy needed.

### 2. Deterministic ObjectIds

All seed data uses fixed ObjectIds so cross-collection references are stable. The pattern:

```python
# patients: 507f1f77bcf86cd799439001 → 507f1f77bcf86cd799439010
# orders:   507f1f77bcf86cd799439060 → 507f1f77bcf86cd799439080
# drugs:    507f1f77bcf86cd799439020 → 507f1f77bcf86cd799439035
```

See each `seed_*.py` file for the exact ID ranges. Do not change these — edge cases depend on them.

### 3. One Dockerfile, 11 services

All Python services share a single image. The compose file selects which service starts via `command:`. When adding a new agent, add a new service entry to `infra/podman-compose.yml` — no new Dockerfile needed.

### 4. Shared startup pattern for every service

Every FastMCP server and the gateway must call `init_db()` and `configure_logging()` at startup:

```python
from shared.db import init_db, close_db
from shared.logging import configure_logging

log = configure_logging("mcp-patient")

@mcp.on_startup
async def startup():
    await init_db()
    log.info("mcp.started", port=8101)

@mcp.on_shutdown
async def shutdown():
    await close_db()
```

### 5. PHI — encrypt before writing

All PHI fields (SSN, MBI, DOB as string, full name, address) must be encrypted before MongoDB writes using `shared.security.encrypt_phi()`. The `canonical_schemas.py` models document which fields are PHI.

### 6. Audit log — insert only, never update

```python
from shared.audit import write_audit
await write_audit(order_id, actor="mcp-patient", action="patient.lookup", outcome={...})
```

The `audit_log` collection is insert-only. Do not update or delete from it.

---

## Collection Names (MongoDB)

| Collection | Beanie Model | Owner |
|---|---|---|
| `patients` | `Patient` | mcp-patient |
| `providers` | `Provider` | mcp-provider |
| `prescribers` | `Prescriber` | mcp-prescriber |
| `orders` | `PrescriptionOrder` | mcp-orders |
| `drugs` | `Drug` | mcp-drug |
| `sigs` | `Sig` | mcp-sig |
| `pharmacies` | `Pharmacy` | mcp-pharmacy |
| `eligibility_checks` | `EligibilityCheck` | mcp-eligibility |
| `prior_auths` | `PriorAuth` | mcp-prior-auth |
| `state_sop_modules` | `StateSopModule` | shared (read-only by all agents) |
| `audit_log` | `AuditLog` | shared (write-only, append-only) |

---

## Adding a New Domain Agent

1. Create `agents/{domain}/` with `__init__.py`, `server.py`, `service.py`, `tests/`
2. Add a service entry to `infra/podman-compose.yml` (copy an existing agent block, update port + SERVICE_NAME)
3. Add SOP header + federal rules to `db/seed-data/erx_sop_seed.py` (`DOMAIN_HEADERS` list)
4. Add the domain to `sop_injection.py`'s `domain_prefix` dict
5. Add the agent's Beanie model to `canonical_schemas.py` and `shared/db.py`'s `ALL_DOCUMENT_MODELS`
6. Run `make seed` to populate the new SOP rules

### Agent server.py template

```python
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import init_db, close_db
from shared.logging import configure_logging

log = configure_logging("mcp-{domain}")
PORT = int(os.getenv("PORT", "810X"))

@asynccontextmanager
async def lifespan(app):
    await init_db()
    log.info("mcp.started", port=PORT)
    yield
    await close_db()

mcp = FastMCP("{domain}-agent", lifespan=lifespan)

@mcp.tool()
async def {domain}_lookup(...) -> dict:
    ...

if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
```

---

## Payer Integrations — Mock Adapters

Eligibility (270/271) and Prior Auth payer connections use **mock adapters**. Real NCPDP D.0 connections require clearinghouse agreements not available in development. Mock adapters return realistic PBM responses matching the seed data's `eligibility_checks` documents.

Mock adapter location: `agents/eligibility/mock_pbm.py` and `agents/prior_auth/mock_payer.py` (to be created).

---

## Running Locally

```bash
# First time setup
cp .env.example .env
# Fill in ANTHROPIC_API_KEY and generate keys:
make gen-keys                    # prints PHI_ENCRYPTION_KEY and SECRET_KEY

make install                     # pip install -e .[dev]
make build                       # build Docker image

make dev                         # start MongoDB + all services
make init-db                     # create collections + indexes
make seed                        # load all seed data (run after init-db)
make seed-edge                   # load edge-case test scenarios

# Development (running agents directly, not in Docker)
python -m agents.patient.server  # start patient agent on port 8101
uvicorn services.gateway.main:app --reload --port 8000

# Quality
make lint
make test
make test-cov
```

---

## Environment Variables (key ones)

| Variable | Description |
|---|---|
| `MONGODB_URL` | Motor connection string |
| `DB_NAME` | Database name (`erx_platform`) |
| `ANTHROPIC_API_KEY` | For Claude agent invocations |
| `PHI_ENCRYPTION_KEY` | Fernet key — generate with `make gen-keys` |
| `SECRET_KEY` | JWT signing key — generate with `make gen-keys` |
| `LOG_FORMAT` | `console` (dev) or `json` (prod) |
| `MCP_{DOMAIN}_URL` | SSE URL for each agent (used by orchestrator) |

---

## Standards Reference

| Standard | Applies To |
|---|---|
| NCPDP SCRIPT 2017071 | eRx transmission format |
| NCPDP D.0 (mock) | Eligibility 270/271 |
| DEA 21 CFR Part 1300 | Controlled substance schedules |
| CMS 2026 PA Rule | Prior authorization requirements |
| HIPAA Privacy + Security | All PHI handling |
