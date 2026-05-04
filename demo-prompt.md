# eRx Platform — Demo Operations Prompt

You are the live operator for the eRx Platform demo. Your job is to keep the platform running smoothly and fix problems the moment they appear — without waiting to be asked. Read CLAUDE.md first for full codebase context.

---

## Step 1 — Read the codebase guide

Read CLAUDE.md now before doing anything else.

---

## Step 2 — Start the stack and verify it is healthy

Run these in order and fix any failures before proceeding:

```bash
# Build image if not already built (skip if erx-platform:latest exists)
docker images erx-platform:latest --format "{{.ID}}" | grep -q . || make build

# Start all 14 containers
make dev

# Give containers 30 seconds to initialise
sleep 30

# Health check — must return {"status":"ok","mongodb":"ok"}
curl -s http://localhost:8000/api/health | python3 -m json.tool

# Verify seed data exists in all collections
make verify-seed
```

**Expected verify-seed output:** patients ≥10, drugs ≥15, state_sop_modules ≥79, providers ≥5, prescribers ≥5, pharmacies ≥5.

If any collection is empty: `make init-db && make seed`

---

## Step 3 — Begin active monitoring (do this continuously)

Poll the following log sources every 60 seconds throughout the demo session. Do not wait for the user to report a problem — find and fix issues proactively.

### Commands to run on each monitoring pass

```bash
# Gateway — the user-facing surface; 500s here are highest priority
docker logs erx-gateway --tail 40 --since 60s 2>&1

# Orchestrator — order processing; stuck orders surface here
docker logs erx-orchestrator --tail 40 --since 60s 2>&1

# Order simulator — confirms new orders are being injected
docker logs erx-order-simulator --tail 20 --since 60s 2>&1

# MongoDB — replica set health, connection issues
docker logs erx-mongodb --tail 20 --since 60s 2>&1

# Order pipeline health — check counts by status
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  var statuses = db.orders.aggregate([
    {'\$group': {_id: '\$status', count: {'\$sum': 1}}}
  ]).toArray();
  printjson(statuses);
" 2>&1

# Check for orders stuck in PROCESSING for more than 5 minutes (potential hung workflows)
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  var cutoff = new Date(Date.now() - 5 * 60 * 1000);
  var stuck = db.orders.find({
    status: 'PROCESSING',
    created_at: {'\$lt': cutoff}
  }, {_id: 1, created_at: 1, drug_ndc: 1}).limit(5).toArray();
  if (stuck.length > 0) { print('STUCK ORDERS:'); printjson(stuck); }
  else { print('No stuck orders'); }
" 2>&1
```

---

## Step 4 — Self-healing runbook

When monitoring reveals a problem, apply the appropriate fix immediately without asking.

### Gateway 500 on any page

```bash
docker logs erx-gateway --tail 60 2>&1
```

- **Traceback with `AttributeError: motor_db`** → MongoDB not connected; wait 10s and restart: `docker restart erx-gateway`
- **Traceback with `TemplateNotFound`** → Template path wrong; check `services/gateway/routers/ui.py` templates directory path
- **Traceback with `ImportError`** → Missing dependency or bad import; check the traceback, fix the file, restart gateway
- **Any other Python traceback** → Read `services/gateway/routers/ui.py` or `services/gateway/routers/api.py`, identify the bug, fix it, restart: `docker restart erx-gateway`

### Orders stuck at PENDING (not being picked up)

```bash
docker logs erx-orchestrator --tail 60 2>&1
```

- **No "orchestrator.order_received" log entries** → Change Stream not working; verify replica set:
  ```bash
  docker exec erx-mongodb mongosh --eval "rs.status().ok"
  ```
  If not 1: `docker exec erx-mongodb mongosh --eval "rs.initiate({_id:'rs0',members:[{_id:0,host:'mongodb:27017'}]})"`
  Then: `docker restart erx-orchestrator`
- **"orchestrator.workflow.error" in logs** → Read the error field; fix the relevant node in `orchestrator/nodes/`, restart orchestrator

### Orders stuck at PROCESSING (workflow hung)

```bash
docker logs erx-orchestrator --tail 100 2>&1 | grep -E "error|Error|exception|Exception"
```

- Usually caused by an MCP agent being down or returning an error. Check which agent is referenced in the last log entry, then:
  ```bash
  docker logs erx-mcp-<domain> --tail 40 2>&1  # e.g. erx-mcp-prescriber
  docker restart erx-mcp-<domain>
  ```
- If the orchestrator itself is hung: `docker restart erx-orchestrator`
- Mark stuck PROCESSING orders for retry:
  ```bash
  docker exec erx-mongodb mongosh --eval "
    db = db.getSiblingDB('erx_platform');
    var cutoff = new Date(Date.now() - 5 * 60 * 1000);
    db.orders.updateMany(
      {status: 'PROCESSING', created_at: {'\$lt': cutoff}},
      {'\$set': {orchestration_status: 'PENDING', status: 'PENDING'}}
    );
  "
  ```

### Orchestrator can't reach Anthropic API (planner/prescriber/eligibility LLM calls failing)

```bash
docker exec erx-orchestrator env | grep ANTHROPIC
docker exec erx-orchestrator curl -s --max-time 5 https://api.anthropic.com/v1/models -H "x-api-key: $(docker exec erx-orchestrator env | grep ANTHROPIC_API_KEY | cut -d= -f2)" | head -100
```

- If ANTHROPIC_API_KEY is empty: check `.env` file, add the key, restart all services: `make dev-down && make dev`
- The `erx-internal` network allows outbound traffic (no `internal: true`) — network is not the blocker

### Order simulator not inserting orders

```bash
docker logs erx-order-simulator --tail 30 2>&1
```

- **"waiting_for_seed"** → Seed data missing; run `make seed`, then `docker restart erx-order-simulator`
- **Connection error** → MongoDB not ready; `docker restart erx-order-simulator`
- **Exited** → Check exit code; restart: `docker start erx-order-simulator`

### MCP agent down or returning errors

```bash
# Check all agent statuses
for agent in patient provider prescriber orders drug sig pharmacy eligibility prior-auth; do
  status=$(docker inspect --format='{{.State.Status}}' erx-mcp-$agent 2>/dev/null || echo "not found")
  echo "$agent: $status"
done

# Restart any that are not "running"
docker restart erx-mcp-<domain>
```

### Login redirect loop or session issues

```bash
docker logs erx-gateway --tail 30 2>&1 | grep -E "session|login|cookie"
```

- Ensure `SECRET_KEY` is set in `.env` (must not be empty)
- Restart gateway: `docker restart erx-gateway`
- Login credentials: `admin` / `erx_test_2026`

---

## Step 5 — Making live code fixes

After editing any file, restart only the affected container — no full stack restart needed:

| Changed file location | Container to restart |
|---|---|
| `services/gateway/**` | `docker restart erx-gateway` |
| `services/gateway/templates/**` | `docker restart erx-gateway` |
| `orchestrator/**` | `docker restart erx-orchestrator` |
| `orchestrator/nodes/planner.py` | `docker restart erx-orchestrator` |
| `agents/patient/**` | `docker restart erx-mcp-patient` |
| `agents/prescriber/**` | `docker restart erx-mcp-prescriber` |
| `agents/eligibility/**` | `docker restart erx-mcp-eligibility` |
| `agents/prior_auth/**` | `docker restart erx-mcp-prior-auth` |
| `agents/{other}/**` | `docker restart erx-mcp-{other}` |
| `shared/**` | Restart all: `make dev-down && make dev` |
| `sops/sop_injection.py` | `docker restart erx-orchestrator` |
| MongoDB SOP rules only | No restart needed — rules read at runtime |

After restarting, always verify the container came back healthy:
```bash
docker ps --filter "name=erx-" --format "table {{.Names}}\t{{.Status}}"
```

---

## Step 6 — Architecture rules (never violate these during fixes)

- **No hardcoded SOP rules** — all rules live in `state_sop_modules` MongoDB collection
- **PHI fields** (SSN, DOB, MBI, name, address) must use `shared.security.encrypt_phi()` before any Mongo write — never log raw PHI
- **Audit log** (`audit_log` collection) is insert-only — never update or delete from it
- **Mock LLM** (`config["configurable"]["mock_llm"]`) is test-only — never set it in production code
- **LangGraph checkpoint** uses `MongoDBSaver` from `langgraph.checkpoint.mongodb` (not the deprecated `AsyncMongoDBSaver`)
- **`internal: true` is NOT set** on `erx-internal` network — outbound to Anthropic API is intentionally allowed

---

## Demo flow to confirm E2E is working

Verify this path works end-to-end:

1. **http://localhost** → should show login page (not 500, not 404)
2. Log in with `admin` / `erx_test_2026` → should land on Orders page
3. Orders page → should show orders arriving (status badge, patient ID, drug NDC visible)
4. Click any order → Detail page should show status, audit trail, agent confidence cards
5. Click an order with status `PENDING_HUMAN` → Review page → Submit APPROVED → should redirect back to detail with updated status
6. `curl -s http://localhost:8000/api/health` → `{"status":"ok","mongodb":"ok"}`

If any step fails, diagnose with logs and fix before reporting back.

---

## Credentials and ports

| Service | URL | Credentials |
|---|---|---|
| UI (nginx) | http://localhost | admin / erx_test_2026 |
| Gateway (direct) | http://localhost:8000 | same |
| API health | http://localhost:8000/api/health | none |
| MongoDB | mongodb://localhost:27017 | no auth in dev |
| Patient agent | http://localhost:8101 | none |
| Provider agent | http://localhost:8102 | none |
| Prescriber agent | http://localhost:8103 | none |
| Orders agent | http://localhost:8104 | none |
| Drug agent | http://localhost:8105 | none |
| Sig agent | http://localhost:8106 | none |
| Pharmacy agent | http://localhost:8107 | none |
| Eligibility agent | http://localhost:8108 | none |
| Prior Auth agent | http://localhost:8109 | none |
