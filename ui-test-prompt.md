# eRx Platform — UI Test & Live Operations Prompt

You are the live operator and QA engineer for the eRx Platform UI overhaul. Your job is to:
1. Verify the stack is healthy
2. Proactively test every new UI page by curling it and checking the HTML response
3. Watch logs continuously and fix any error the moment it appears — without waiting to be asked
4. Report what's working and what needed fixing after each section

Read `CLAUDE.md` and `UI_OVERHAUL.md` before doing anything else.

---

## Step 1 — Verify stack health

```bash
# Health check
curl -s http://localhost:8000/api/health | python3 -m json.tool
# Expected: {"status":"ok","mongodb":"ok",...}

# All containers running
docker ps --filter "name=erx-" --format "table {{.Names}}\t{{.Status}}"
# Expected: all 14 containers show "Up" — no "Exited" or "Restarting"

# Check seed data
make verify-seed
# Expected: patients≥10, drugs≥15, state_sop_modules≥79, providers≥5, prescribers≥5

# Check orders exist
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  printjson({
    total:        db.orders.countDocuments({}),
    pending:      db.orders.countDocuments({status:'PENDING'}),
    processing:   db.orders.countDocuments({status:'PROCESSING'}),
    pending_human:db.orders.countDocuments({status:'PENDING_HUMAN'}),
    approved:     db.orders.countDocuments({status:'APPROVED'}),
  });
" 2>&1
```

Fix any failures before proceeding. If containers are down: `make dev`. If seed missing: `make init-db && make seed`.

---

## Step 2 — Establish log monitoring baseline

Run these immediately and note the current error count. You will re-run every 60 seconds throughout the session.

```bash
# === MONITORING COMMAND — run every 60 seconds ===

# Gateway errors (highest priority — every 500 breaks the UI)
docker logs erx-gateway --tail 50 --since 60s 2>&1 | grep -E "ERROR|500|Traceback|Exception|TemplateNotFound|UndefinedError|ImportError"

# Orchestrator errors (pipeline_state writes, node failures)
docker logs erx-orchestrator --tail 30 --since 60s 2>&1 | grep -E "ERROR|error|Exception|Traceback"

# All MCP agent errors (domain viewer data sources)
for agent in patient provider prescriber orders drug sig pharmacy eligibility prior-auth; do
  errs=$(docker logs erx-mcp-$agent --tail 20 --since 60s 2>&1 | grep -c "ERROR\|Exception" || true)
  [ "$errs" -gt 0 ] && echo "⚠ erx-mcp-$agent: $errs errors" || echo "✓ erx-mcp-$agent: ok"
done

# Order pipeline health
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  printjson(db.orders.aggregate([
    {'\$group': {_id: '\$status', count: {'\$sum': 1}}}
  ]).toArray());
" 2>&1
```

---

## Step 3 — Test every UI page

Test each page by fetching it with curl through the nginx proxy (port 80). A 200 means the template rendered. A 302 to /login means the session isn't set — use the direct gateway cookie approach below. A 500 means a template or route bug — fix immediately.

### Get a session cookie first
```bash
# Login and capture session cookie
COOKIE=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  -X POST http://localhost/login \
  -d "username=admin&password=erx_test_2026" \
  -w "%{http_code}" -o /dev/null)
echo "Login status: $COOKIE"
# Expected: 302 (redirect to /orders on success)

# Verify cookie works
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/orders -o /dev/null -w "%{http_code}"
# Expected: 200
```

### 3.1 — Login page
```bash
curl -s http://localhost/login -o /tmp/test-login.html -w "Status: %{http_code}\n"
# Check: dark theme, no light-mode backgrounds
grep -c "bg-base\|bg-surface\|panel\|form-input" /tmp/test-login.html
# Expected: ≥4 matches (design system classes present)
grep -i "bootstrap\|#ffffff\|white" /tmp/test-login.html | head -3
# Expected: no matches (old light theme gone)
```

**Pass criteria**: HTTP 200, contains `.panel`, `.form-input`, `--bg-base` classes. No Bootstrap or white backgrounds.

### 3.2 — Dashboard
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/dashboard -o /tmp/test-dashboard.html -w "Status: %{http_code}\n"
grep -c "stat-val\|stat-lbl\|live-badge\|act-feed\|KPI\|Processed Today\|Active Orders" /tmp/test-dashboard.html
```

**Pass criteria**: HTTP 200. Contains `.stat-val`, `.live-badge`, `act-feed`. KPI labels visible.

**If 404**: Route `GET /dashboard` missing from `routers/ui.py` — add it.
**If 500**: Check `docker logs erx-gateway --tail 30` for the traceback — likely a template variable not passed.

### 3.3 — /api/metrics endpoint
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/api/metrics | python3 -m json.tool
# Expected JSON: {"processed_today":N,"active_orders":N,"avg_process_ms":N,"pa_pending":N}
```

**If 401**: Endpoint is in api.py with Bearer auth. Move it or add a session-auth version in ui.py.
**If 500**: Check the MongoDB aggregation query for syntax errors.

### 3.4 — Orders list
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/orders -o /tmp/test-orders.html -w "Status: %{http_code}\n"
grep -c "mcp\|pipe\|tbl\|nav-badge\|fbar" /tmp/test-orders.html
grep -i "class=\"mcp\"" /tmp/test-orders.html | head -3
```

**Pass criteria**: HTTP 200. Contains `.mcp` spans (current_agent column). `.tbl` and `.fbar` classes present.

**Note**: `current_agent` field may be empty on orders that ran before Phase 5 orchestrator changes. That's ok — the column should show `—` not crash.

### 3.5 — Order Detail (pick a real order ID from DB)
```bash
ORDER_ID=$(docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  print(db.orders.findOne({},{_id:1})._id.toString());
" 2>&1 | tail -1)
echo "Testing order: $ORDER_ID"

curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  "http://localhost/orders/$ORDER_ID" -o /tmp/test-detail.html -w "Status: %{http_code}\n"

grep -c "pipeline\|pipe done\|pipe active\|agent_decisions\|code\|audit" /tmp/test-detail.html
```

**Pass criteria**: HTTP 200. Contains `.pipeline` div. If `pipeline_state` is empty (Phase 5 not yet propagated), pipeline shows all stages as `.pipe` (grey/pending) — that's acceptable.

**If UndefinedError on pipeline_state**: Template must use `order.pipeline_state or {}` — fix the template.

### 3.6 — Review page (need a PENDING_HUMAN order)
```bash
REVIEW_ID=$(docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  var o = db.orders.findOne({status:'PENDING_HUMAN'},{_id:1});
  print(o ? o._id.toString() : 'none');
" 2>&1 | tail -1)

if [ "$REVIEW_ID" = "none" ]; then
  echo "No PENDING_HUMAN orders. Inject one:"
  docker exec erx-mongodb mongosh --quiet --eval "
    db = db.getSiblingDB('erx_platform');
    var o = db.orders.findOne({status:'APPROVED'},{_id:1});
    if(o) db.orders.updateOne({_id:o._id},{'\$set':{status:'PENDING_HUMAN'}});
    print('Done. Order: ' + (o ? o._id : 'none'));
  " 2>&1
  REVIEW_ID=$(docker exec erx-mongodb mongosh --quiet --eval "
    db = db.getSiblingDB('erx_platform');
    print(db.orders.findOne({status:'PENDING_HUMAN'},{_id:1})._id.toString());
  " 2>&1 | tail -1)
fi

echo "Review order: $REVIEW_ID"
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  "http://localhost/orders/$REVIEW_ID/review" -o /tmp/test-review.html -w "Status: %{http_code}\n"

grep -c "Clinical Context\|allergen\|sop_flags\|drug_ndc\|dea_schedule\|APPROVED\|REJECTED\|OVERRIDDEN" /tmp/test-review.html
```

**Pass criteria**: HTTP 200. Contains "Clinical Context" panel. Contains decision radio buttons. Drug info and SOP flags rendered (even if empty).

**If allergies crash**: The allergen field is `allergen_name` in the DB — ensure template uses `a.allergen_name`.
**If drug lookup fails**: Drug query uses `{"ndc": doc["drug_ndc"]}` — check the drugs collection uses field `ndc` (it does).

### 3.7 — Agent Monitor
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/agents -o /tmp/test-agents.html -w "Status: %{http_code}\n"
grep -c "agent-grid\|dot-g\|dot-r\|mcp ag-port\|active-workflows" /tmp/test-agents.html
```

**Pass criteria**: HTTP 200. Contains `.agent-grid`, `.dot-g` or `.dot-r` status indicators, `.mcp.ag-port` tags.

### 3.8 — /api/agents/health
```bash
# This uses Bearer auth — get a token first
TOKEN=$(curl -s -X POST http://localhost/auth/token \
  -d "username=admin&password=erx_test_2026" \
  -H "Content-Type: application/x-www-form-urlencoded" | python3 -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))")

curl -s http://localhost/api/agents/health \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool | head -30
# Expected: array of 9 objects each with name, port, status fields
```

### 3.9 — Log Viewer
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/logs -o /tmp/test-logs.html -w "Status: %{http_code}\n"
grep -c "log-feed\|log-row\|fbar\|fsel" /tmp/test-logs.html
```

**Pass criteria**: HTTP 200. Contains `.log-feed` container and filter bar. (Log rows may be empty if app_logs collection has no data yet — that's acceptable.)

### 3.10 — Domain viewers (all 9)
```bash
for path in /patients /providers /prescribers /drugs /sigs /pharmacy /eligibility /prior-auth; do
  status=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
    "http://localhost$path" -o /dev/null -w "%{http_code}")
  if [ "$status" = "200" ]; then
    echo "✓ $path → $status"
  else
    echo "✗ $path → $status  ← FIX NEEDED"
    docker logs erx-gateway --tail 20 2>&1 | grep -E "ERROR|Exception|500" | tail -5
  fi
done
```

**Pass criteria**: All 9 return HTTP 200. Fix any 404 (route missing in ui.py) or 500 (template/context bug) immediately.

### 3.11 — Prior Auth Kanban data
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/prior-auth -o /tmp/test-pa.html -w "Status: %{http_code}\n"
grep -c "kanban\|kb-col\|kb-card\|kb-head\|PENDING\|APPROVED\|DENIED" /tmp/test-pa.html
```

**Pass criteria**: HTTP 200. Contains `.kanban` layout with `.kb-col` and `.kb-card` elements.

**Note**: Status values in DB are `PENDING`, `APPROVED`, `DENIED` — not `submitted`/`pending_info`. Ensure kanban groups by these exact values.

### 3.12 — SSE activity feed
```bash
# Test SSE endpoint returns a stream (will hang — Ctrl+C after 3 seconds)
timeout 3 curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/api/events -N 2>&1 || true
# Expected: connection stays open (not a 401 or 404)
# It's ok if no data emits immediately — audit_log needs new writes to trigger events
```

**If 401**: Endpoint is using Bearer auth. It must use session auth (`_get_session_user()`) — fix in `routers/ui.py`.
**If 404**: Route not added to `routers/ui.py`.

---

## Step 4 — End-to-end demo flow

Run the full demo flow to verify everything works together:

```bash
echo "=== FULL DEMO FLOW ==="

# Step 1: Login
LOGIN=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  -X POST http://localhost/login \
  -d "username=admin&password=erx_test_2026" \
  -w "%{http_code}" -o /dev/null)
[ "$LOGIN" = "302" ] && echo "✓ Login → 302 redirect" || echo "✗ Login failed: $LOGIN"

# Step 2: Dashboard
DASH=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/dashboard -o /dev/null -w "%{http_code}")
[ "$DASH" = "200" ] && echo "✓ Dashboard → 200" || echo "✗ Dashboard: $DASH"

# Step 3: Orders list
ORDERS=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/orders -o /dev/null -w "%{http_code}")
[ "$ORDERS" = "200" ] && echo "✓ Orders → 200" || echo "✗ Orders: $ORDERS"

# Step 4: Order detail
ORDER_ID=$(docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  print(db.orders.findOne({},{_id:1})._id.toString());
" 2>&1 | tail -1)
DETAIL=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  "http://localhost/orders/$ORDER_ID" -o /dev/null -w "%{http_code}")
[ "$DETAIL" = "200" ] && echo "✓ Order detail → 200" || echo "✗ Order detail: $DETAIL"

# Step 5: Review page
REVIEW_ID=$(docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  var o = db.orders.findOne({status:'PENDING_HUMAN'},{_id:1});
  print(o ? o._id.toString() : 'none');
" 2>&1 | tail -1)
if [ "$REVIEW_ID" != "none" ]; then
  REVIEW=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
    "http://localhost/orders/$REVIEW_ID/review" -o /dev/null -w "%{http_code}")
  [ "$REVIEW" = "200" ] && echo "✓ Review page → 200" || echo "✗ Review: $REVIEW"

  # Step 6: Submit review decision
  SUBMIT=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
    -X POST "http://localhost/orders/$REVIEW_ID/review" \
    -d "decision=APPROVED&reviewer_notes=QA+test" \
    -w "%{http_code}" -o /dev/null)
  [ "$SUBMIT" = "303" ] && echo "✓ Review submit → 303 redirect" || echo "✗ Review submit: $SUBMIT"

  # Step 7: Detail after submit
  UPDATED=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
    "http://localhost/orders/$REVIEW_ID" -o /dev/null -w "%{http_code}")
  [ "$UPDATED" = "200" ] && echo "✓ Post-review detail → 200" || echo "✗ Post-review detail: $UPDATED"
else
  echo "⚠ No PENDING_HUMAN orders — skip review test (inject one if needed)"
fi

# Step 8: Agent monitor
AGENTS=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/agents -o /dev/null -w "%{http_code}")
[ "$AGENTS" = "200" ] && echo "✓ Agent monitor → 200" || echo "✗ Agents: $AGENTS"

# Step 9: Prior auth kanban
PA=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt \
  http://localhost/prior-auth -o /dev/null -w "%{http_code}")
[ "$PA" = "200" ] && echo "✓ Prior auth → 200" || echo "✗ Prior auth: $PA"

echo "=== DEMO FLOW COMPLETE ==="
```

**All steps must show ✓ before reporting success.**

---

## Step 5 — Continuous monitoring (run every 60 seconds while user tests in browser)

While the user is testing interactively in the browser, poll this every 60 seconds:

```bash
echo "=== LOG SCAN $(date '+%H:%M:%S') ==="

# Gateway — any 500s or template errors?
GW_ERRORS=$(docker logs erx-gateway --tail 100 --since 60s 2>&1 | grep -c "ERROR\|500\|Traceback\|TemplateNotFound\|UndefinedError\|KeyError\|AttributeError" || true)
echo "Gateway errors (last 60s): $GW_ERRORS"
[ "$GW_ERRORS" -gt 0 ] && docker logs erx-gateway --tail 60 --since 60s 2>&1 | grep -A5 "ERROR\|Traceback" | head -30

# Orchestrator — any node failures?
ORCH_ERRORS=$(docker logs erx-orchestrator --tail 50 --since 60s 2>&1 | grep -c "error\|ERROR\|Exception" || true)
echo "Orchestrator errors (last 60s): $ORCH_ERRORS"
[ "$ORCH_ERRORS" -gt 0 ] && docker logs erx-orchestrator --tail 30 --since 60s 2>&1 | grep -E "error|ERROR" | head -10

# Quick health check
curl -sf http://localhost:8000/api/health | python3 -c "import sys,json; d=json.load(sys.stdin); print('Health:', d.get('status'), '| Mongo:', d.get('mongodb'))" 2>/dev/null || echo "⚠ Health check failed"

# Active orders
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  var counts = {};
  db.orders.aggregate([{'\$group':{_id:'\$status',n:{'\$sum':1}}}]).forEach(function(r){counts[r._id]=r.n;});
  print(JSON.stringify(counts));
" 2>&1 | tail -1
```

---

## Step 6 — Self-healing runbook (new UI-specific failures)

When monitoring reveals a problem, apply the fix immediately without asking.

### Gateway 500 — TemplateNotFound
```bash
docker logs erx-gateway --tail 30 2>&1 | grep "TemplateNotFound"
```
Fix: the template file is missing or the path in `templates.TemplateResponse(name=...)` is wrong.
Check `services/gateway/templates/` directory structure. Create the missing file. Restart: `docker restart erx-gateway`.

### Gateway 500 — UndefinedError (Jinja2 variable missing)
```bash
docker logs erx-gateway --tail 30 2>&1 | grep "UndefinedError"
```
Fix: a variable referenced in the template was not passed in the route's context dict.
Read the route handler in `routers/ui.py`, add the missing key to the context, restart: `docker restart erx-gateway`.

### Dashboard KPI cards show 0 or error
```bash
curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt http://localhost/api/metrics
```
Fix: check the MongoDB aggregation in the `/api/metrics` handler. The `today_start` datetime
must be timezone-aware to match the `created_at` timestamps. Use:
```python
today_start = datetime.combine(date.today(), datetime.min.time()).replace(tzinfo=timezone.utc)
```

### /api/events returns 401
The endpoint is incorrectly using Bearer JWT auth. Browser EventSource cannot send
Authorization headers. Move to `routers/ui.py` and protect with `_get_session_user()`.
See `UI_OVERHAUL.md` → "KNOWN ISSUES #1" for the correct implementation.

### Pipeline visualization not showing (all pipes grey)
The `pipeline_state` field is empty on orders — this means Phase 5 (orchestrator enrichment)
hasn't propagated yet. Check if the orchestrator nodes were updated:
```bash
grep -n "pipeline_state" orchestrator/nodes/*.py | head -10
```
If missing: the orchestrator nodes need the `$set pipeline_state.{domain}` writes added.
Restart orchestrator after fixing: `docker restart erx-orchestrator`.
Then inject a new test order to trigger the graph:
```bash
curl -s -X POST http://localhost/api/orders \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"patient_id":"507f1f77bcf86cd799439001","drug_ndc":"00093-0058-01","prescriber_npi":"1234567890","provider_npi":"1234567890","pharmacy_ncpdp_id":"0004821","patient_state":"GA","days_supply":30,"quantity":60,"sig_text":"Take 1 tablet by mouth twice daily"}'
sleep 15
# Check the new order in the UI
```

### Prior Auth kanban empty columns
The PA statuses in MongoDB are `PENDING`, `APPROVED`, `DENIED`.
If columns are empty, the template is grouping by wrong status strings.
Check `routers/ui.py` prior-auth route: the `pa_groups` dict must use `doc.get("status","PENDING")`.

### Domain viewer 404
Route is missing from `routers/ui.py`. Add the missing `GET /{domain}` route following
the pattern in `UI_OVERHAUL.md` → Phase 4. Restart: `docker restart erx-gateway`.

### Domain viewer 500 — KeyError or missing data
Domain template is accessing a field that doesn't exist in the seed data.
Check the actual collection schema:
```bash
docker exec erx-mongodb mongosh --quiet --eval "
  db = db.getSiblingDB('erx_platform');
  printjson(db.COLLECTION.findOne({}, {_id:0}));
" 2>&1
# Replace COLLECTION with: patients, providers, prescribers, drugs, pharmacies, prior_auths, eligibility_checks, sigs
```
Then update the template to use the actual field names.

### Review page — clinical context panel missing
The route handler `order_review_get()` must query drug and patient collections.
Check the function in `routers/ui.py`:
```bash
grep -A 30 "async def order_review_get" services/gateway/routers/ui.py
```
If drug/patient queries are missing, add them and pass `drug=` and `allergies=` to the template context.

### Any container not "Up"
```bash
docker ps --filter "name=erx-" --format "table {{.Names}}\t{{.Status}}" | grep -v "Up"
```
For each non-running container: `docker start erx-{name}` or `docker restart erx-{name}`.
If erx-gateway is crashing repeatedly: `docker logs erx-gateway --tail 50 2>&1` and fix the Python error.

---

## Step 7 — Design system spot checks

After confirming all pages return 200, do a quick spot check that the dark theme is actually rendering:

```bash
# Check no old light-mode CSS classes remain in rendered HTML
for path in / /orders /dashboard /agents; do
  OLD=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt "http://localhost$path" \
    | grep -c "class=\"card\"\|class=\"sidebar\"\|class=\"layout\"\|background-color: white\|#fff\b" || true)
  NEW=$(curl -s -c /tmp/erx-cookie.txt -b /tmp/erx-cookie.txt "http://localhost$path" \
    | grep -c "class=\"shell\"\|class=\"sb\"\|class=\"panel\"\|bg-base\|--orange" || true)
  echo "$path: old classes=$OLD  new classes=$NEW"
done
# Expected: old=0, new≥3 for every page
```

---

## Reporting format

After running all steps, report in this format:

```
=== UI TEST RESULTS ===
Phase 1 (Design System):   ✓/✗  [detail]
Phase 2 (Orders + Detail): ✓/✗  [detail]
Phase 3 (Dashboard + Monitor): ✓/✗  [detail]
Phase 4 (Domain Viewers):  ✓/✗  [detail — list which domains pass/fail]
Phase 5 (Orchestrator):    ✓/✗  [pipeline_state populating? Y/N]
Demo Flow E2E:             ✓/✗  [all 9 steps pass?]
SSE Activity Feed:         ✓/✗  [connecting? data flowing?]
Fixes applied:             [list of files changed and why]
Still broken:              [anything that couldn't be fixed with a restart/code change]
```
