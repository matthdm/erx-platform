# eRx Platform — UI Overhaul Implementation Guide

Read `CLAUDE.md` first. This document drives implementation of the visual overhaul
(Phase 6 of the platform build). Work phase-by-phase. After each phase, restart the
gateway and verify the demo flow still works before moving to the next phase.

Demo flow: `http://localhost` → login (admin / erx_test_2026) → /orders → click any order → /orders/{id}/review → submit → verify redirect.

---

## Design System Reference

Source tokens: `eRx Platform Design System/design-system/tokens.css`

Key dark-mode variables (copy from source, do not re-invent):
```
--bg-base: #0C0F1A     --bg-surface: #141826   --bg-card: #1A2035
--bg-hover: #202840    --bg-active: #26304D    --bg-border: rgba(255,255,255,.07)
--orange: #FF612B      --navy: #002677         --blue: #1974D2
--green: #00A86B       --red: #E53935          --amber: #F59E0B
--teal: #007B8A        --t1: #F1F3FA           --t2: #8B95B5
--t3: #505878          --t4: #2E3452
--font: 'Inter', system-ui, sans-serif
--mono: 'JetBrains Mono', 'Courier New', monospace
```

Component classes needed in tokens.css (see mockup `erx_ui_mockup.html` for full CSS):
`.shell` `.sb` `.sb-brand` `.sb-section` `.sb-label` `.sb-footer`
`.nav` `.nav-ico` `.nav-lbl` `.nav-badge`
`.main` `.top` `.top-title-wrap` `.content`
`.panel` `.ph` `.ph-title` `.ph-sub` `.ph-actions`
`.stat` `.stat-lbl` `.stat-val` `.stat-delta` `.stats`
`.badge` `.b-success` `.b-warning` `.b-error` `.b-info` `.b-neutral` `.b-orange` `.b-teal`
`.mcp` (monospace teal tag)
`.tbl` `.tbl th` `.tbl td` `.tbl tr`
`.pipe` `.pipeline` `.pipe-arr` — done/active/paused states
`.ag` `.agent-grid` `.ag-top` `.ag-name` `.ag-stats`
`.kanban` `.kb-col` `.kb-head` `.kb-card`
`.log-feed` `.log-row` `.log-time` `.log-lvl` `.log-svc` `.log-msg`
`.fbar` `.fsel` `.finp`
`.btn` `.btn-primary` `.btn-ghost` `.btn-outline` `.btn-danger` `.btn-sm`
`.tabs` `.tab`
`.dot` `.dot-g` `.dot-o` `.dot-r` `.live-badge`
`.ds` `.ds-key` `.ds-val` `.dg2` `.dg3`
`.act-item` `.act-ico` `.act-title` `.act-meta`
`.form-group` `.form-label` `.form-input` `.form-grid`
`.grid-2` `.grid-3-1` `.grid-2-1` `.col`
`.code` `.c-kw` `.c-fn` `.c-str` `.c-cm` `.c-num`

---

## Phase 1 — Design System & Shell  `[1–2 days]`

### 1.1 Replace `services/gateway/static/css/tokens.css`
Copy the full CSS from `eRx Platform Design System/design-system/tokens.css`.
Add all component classes listed above (they are already in the mockup's `<style>` block).
Import Inter + JetBrains Mono from Google Fonts in the CSS `@import`.

### 1.2 Rewrite `services/gateway/templates/base.html`

Structure:
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{% block title %}eRx Platform{% endblock %}</title>
  <link rel="stylesheet" href="/static/css/tokens.css">
  <script src="https://unpkg.com/htmx.org@2.0.3" crossorigin="anonymous"></script>
  <script src="https://unpkg.com/alpinejs@3.14.1/dist/cdn.min.js" defer></script>
</head>
<body>
<div class="shell">
  <nav class="sb">
    <!-- Brand -->
    <div class="sb-brand">
      <div class="sb-icon">⬡</div>
      <div><div class="sb-name">eRx Platform</div><div class="sb-sub">MCP · LangGraph · MongoDB</div></div>
    </div>

    <!-- Main section -->
    <div class="sb-section">
      <div class="sb-label">Main</div>
      <a href="/dashboard" class="nav {% if active_page == 'dashboard' %}active{% endif %}">
        <span class="nav-ico">⬡</span><span class="nav-lbl">Dashboard</span>
        <span class="nav-badge" id="queue-badge">{{ pending_count | default('') }}</span>
      </a>
      <a href="/orders" class="nav {% if active_page == 'orders' %}active{% endif %}">
        <span class="nav-ico">◈</span><span class="nav-lbl">Orders</span>
      </a>
      <a href="/agents" class="nav {% if active_page == 'agents' %}active{% endif %}">
        <span class="nav-ico">◎</span><span class="nav-lbl">Agent Monitor</span>
      </a>
      <a href="/logs" class="nav {% if active_page == 'logs' %}active{% endif %}">
        <span class="nav-ico">≡</span><span class="nav-lbl">Log Viewer</span>
      </a>
    </div>

    <!-- Domains section -->
    <div class="sb-section">
      <div class="sb-label">Domains</div>
      <a href="/patients"    class="nav {% if active_domain == 'patient' %}active{% endif %}"><span class="nav-ico">◉</span><span class="nav-lbl">Patient</span></a>
      <a href="/providers"   class="nav {% if active_domain == 'provider' %}active{% endif %}"><span class="nav-ico">⬟</span><span class="nav-lbl">Provider</span></a>
      <a href="/prescribers" class="nav {% if active_domain == 'prescriber' %}active{% endif %}"><span class="nav-ico">◆</span><span class="nav-lbl">Prescriber</span></a>
      <a href="/orders"      class="nav {% if active_domain == 'order_detail' %}active{% endif %}"><span class="nav-ico">◇</span><span class="nav-lbl">Order Detail</span></a>
      <a href="/drugs"       class="nav {% if active_domain == 'drug' %}active{% endif %}"><span class="nav-ico">⬢</span><span class="nav-lbl">Drug &amp; Interactions</span>
        {% if drug_alert_count %}<span class="nav-badge red">{{ drug_alert_count }}</span>{% endif %}</a>
      <a href="/sigs"        class="nav {% if active_domain == 'sig' %}active{% endif %}"><span class="nav-ico">≈</span><span class="nav-lbl">Sig Parser</span></a>
      <a href="/pharmacy"    class="nav {% if active_domain == 'pharmacy' %}active{% endif %}"><span class="nav-ico">⊕</span><span class="nav-lbl">Pharmacy</span></a>
      <a href="/eligibility" class="nav {% if active_domain == 'eligibility' %}active{% endif %}"><span class="nav-ico">◑</span><span class="nav-lbl">Eligibility</span></a>
      <a href="/prior-auth"  class="nav {% if active_domain == 'prior_auth' %}active{% endif %}"><span class="nav-ico">◧</span><span class="nav-lbl">Prior Auth</span>
        {% if pa_pending_count %}<span class="nav-badge amber">{{ pa_pending_count }}</span>{% endif %}</a>
    </div>

    <div class="sb-footer">
      <a href="/logout" class="nav" style="color:var(--t3)">
        <span class="nav-ico">⚙</span><span class="nav-lbl">{{ current_user or 'Settings' }}</span>
      </a>
      <div style="padding:8px 10px;font-size:9px;color:var(--t4)">
        Orchestrator <span class="dot dot-g pulse" style="display:inline-block;margin:0 3px"></span> Online
      </div>
    </div>
  </nav>

  <div class="main">
    <div class="top">
      <div class="top-title-wrap">
        <div class="top-title">{% block page_title %}eRx Platform{% endblock %}</div>
        <div class="top-sub">{% block page_sub %}{% endblock %}</div>
      </div>
      <div style="display:flex;align-items:center;gap:6px">
        <div class="dot dot-g pulse"></div>
        <span style="font-size:10px;color:var(--t3)">LangGraph live</span>
      </div>
      <div style="display:flex;gap:8px">
        <a href="/logout" class="btn btn-ghost btn-sm">Logout</a>
      </div>
    </div>

    {% if flash %}
    <div style="padding:10px 20px 0">
      <div class="alert alert-{{ flash.type }}">{{ flash.message }}</div>
    </div>
    {% endif %}

    <div class="content">
      {% block content %}{% endblock %}
    </div>
  </div>
</div>
</body>
</html>
```

Note: add `active_page`, `active_domain`, `pending_count`, `pa_pending_count`, `drug_alert_count`
to every route context dict in `routers/ui.py`. Most default to empty string / None.
`pending_count` = `await db["orders"].count_documents({"status": "PENDING_HUMAN"})`.

### 1.3 Update `services/gateway/templates/auth/login.html`
Dark centered card. No sidebar (do not extend base.html — standalone page):
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Login — eRx Platform</title>
  <link rel="stylesheet" href="/static/css/tokens.css">
</head>
<body style="display:flex;align-items:center;justify-content:center;min-height:100vh;background:var(--bg-base)">
  <div class="panel" style="width:360px;padding:0">
    <div class="ph" style="justify-content:center;padding:20px">
      <div class="sb-icon" style="width:36px;height:36px;font-size:18px">⬡</div>
      <div style="margin-left:10px">
        <div style="font-size:15px;font-weight:700">eRx Platform</div>
        <div style="font-size:9px;color:var(--t3)">MCP · LangGraph · MongoDB</div>
      </div>
    </div>
    <div style="padding:20px;display:flex;flex-direction:column;gap:14px">
      {% if error %}
      <div class="badge b-error" style="padding:8px 12px;border-radius:var(--r2);font-size:11px">{{ error }}</div>
      {% endif %}
      <form method="POST" action="/login" style="display:flex;flex-direction:column;gap:12px">
        <div class="form-group">
          <div class="form-label">Username</div>
          <input name="username" class="form-input" autocomplete="username" required>
        </div>
        <div class="form-group">
          <div class="form-label">Password</div>
          <input name="password" type="password" class="form-input" autocomplete="current-password" required>
        </div>
        <button type="submit" class="btn btn-primary" style="width:100%;padding:9px">Sign In</button>
      </form>
    </div>
  </div>
</body>
</html>
```

### 1.4 Update `services/gateway/templates/partials/status_badge.html`
```html
{% if status == 'APPROVED' or status == 'DISPENSED' %}
  <span class="badge b-success">{{ status }}</span>
{% elif status == 'PENDING_HUMAN' or status == 'PA_REQUIRED' %}
  <span class="badge b-warning">{{ status }}</span>
{% elif status == 'DENIED' or status == 'ERROR' %}
  <span class="badge b-error">{{ status }}</span>
{% elif status == 'PROCESSING' or status == 'REVIEWING' %}
  <span class="badge b-info">{{ status }}</span>
{% else %}
  <span class="badge b-neutral">{{ status or '—' }}</span>
{% endif %}
```

### 1.5 After Phase 1
```bash
docker restart erx-gateway
sleep 5
curl -s http://localhost:8000/api/health
# Open http://localhost — verify dark shell renders, login works, /orders loads
```

---

## Phase 2 — Existing Pages Overhaul  `[2 days]`

### 2.1 `templates/orders/index.html`
Extend base.html. Use `.panel` + `.tbl`. Add filter bar with `.fbar`/`.fsel`/`.finp`.
Columns: Order ID (`.mono`), Patient (patient_name or patient_id[:8]), Drug NDC,
Current Agent (`.mcp` span from `order.current_agent`), Status badge, Created.

Add HTMX auto-refresh:
```html
<div hx-get="/partials/orders{% if status_filter %}?status={{ status_filter }}{% endif %}"
     hx-trigger="every 15s" hx-swap="innerHTML" id="orders-tbody">
  {% include "partials/order_row.html" %}
</div>
```

Filter bar with GET params:
```html
<div class="fbar">
  <select class="fsel" onchange="window.location='?status='+this.value">
    <option value="">All Status</option>
    <option value="PENDING" {% if status_filter=='PENDING' %}selected{% endif %}>Pending</option>
    <option value="PROCESSING" {% if status_filter=='PROCESSING' %}selected{% endif %}>Processing</option>
    <option value="PENDING_HUMAN" {% if status_filter=='PENDING_HUMAN' %}selected{% endif %}>Needs Review</option>
    <option value="APPROVED" {% if status_filter=='APPROVED' %}selected{% endif %}>Approved</option>
    <option value="DENIED" {% if status_filter=='DENIED' %}selected{% endif %}>Denied</option>
  </select>
</div>
```

### 2.2 `templates/partials/order_row.html`
```html
{% for order in orders %}
<tr onclick="window.location='/orders/{{ order.order_id }}'" style="cursor:pointer">
  <td class="mono">{{ order.order_id[:8] }}</td>
  <td>{{ order.patient_name or (order.patient_id[:8] + '…') }}</td>
  <td><code style="font-size:10px">{{ order.drug_ndc }}</code></td>
  <td>{% if order.current_agent %}<span class="mcp">{{ order.current_agent }}</span>{% else %}—{% endif %}</td>
  <td>{% set status = order.status %}{% include "partials/status_badge.html" %}</td>
  <td class="mono" style="font-size:10px;color:var(--t3)">{{ order.created_at[:16] }}</td>
</tr>
{% endfor %}
```

### 2.3 `templates/orders/detail.html` — Pipeline visualization
Add at top of order content (before existing fields):
```html
<!-- LangGraph Pipeline -->
<div class="panel" style="margin-bottom:14px">
  <div class="ph"><span class="ph-title">LangGraph Workflow State</span>
    {% set status = order.status %}{% include "partials/status_badge.html" %}
  </div>
  <div style="padding:14px">
    {% set stages = ['patient','provider','prescriber','drug','sig','eligibility','prior_auth','pharmacy'] %}
    {% set ps = order.pipeline_state or {} %}
    <div class="pipeline">
      {% for stage in stages %}
        {% set state = ps.get(stage, 'pending') if ps else 'pending' %}
        {% if loop.index0 > 0 %}<div class="pipe-arr">→</div>{% endif %}
        <div class="pipe {% if state == 'done' %}done{% elif state == 'active' %}active pulse{% elif state == 'error' %}{% endif %}">
          {% if state == 'done' %}✓ {% elif state == 'active' %}⟳ {% endif %}{{ stage | replace('_',' ') | title }}
        </div>
      {% endfor %}
    </div>
  </div>
</div>
```

### 2.4 `templates/orders/detail.html` — Agent reasoning trace
Replace raw `agent_decisions` dict dump with a formatted code block:
```html
{% if order.agent_decisions %}
<div class="ds">
  <div class="ds-key" style="margin-bottom:6px">Agent Reasoning Trace</div>
  <div class="code" style="max-height:160px;overflow:auto;font-size:9.5px">
    {% for d in order.agent_decisions %}
    <span class="c-fn">{{ d.agent }}_node</span>    → <span class="c-str">{{ d.outcome }}</span>  <span class="c-cm">{{ d.tool }}  {{ d.ms }}ms  {{ d.timestamp[:16] if d.timestamp else '' }}</span>
    {% endfor %}
  </div>
</div>
{% endif %}
```

### 2.5 `templates/orders/detail.html` — Audit timeline
Query audit_log in `order_detail()` route: `await db["audit_log"].find({"order_id": order_id}).sort("ts", 1).limit(20)`
Pass as `audit_entries` to template. Render as vertical timeline (colored dot + event + actor + time).

### 2.6 `templates/orders/review.html` — Clinical context panel
Add above the decision form. Fetch in `order_review_get()`:
- Drug info: `await db["drugs"].find_one({"ndc": doc["drug_ndc"]})` → tier, schedule, REMS
- Allergies: `await db["patients"].find_one({"_id": ObjectId(doc["patient_id"])})` → allergies list
- SOP flags: already in `doc.get("sop_flags", [])`

Render:
```html
<!-- Clinical context -->
<div class="panel" style="margin-bottom:14px">
  <div class="ph" style="color:var(--orange)">⚠ Clinical Context — Review Before Deciding</div>
  <div class="ds"><div class="dg2">
    <div><div class="ds-key">Drug (NDC)</div><div class="ds-val">{{ order.drug_ndc }}</div></div>
    <div><div class="ds-key">Drug Name</div><div class="ds-val">{{ (drug.brand_name or drug.generic_name) if drug else '—' }}</div></div>
    <div><div class="ds-key">DEA Schedule</div><div class="ds-val">{{ drug.dea_schedule if drug else '—' }}</div></div>
    <div><div class="ds-key">REMS Program</div><div class="ds-val">{{ 'Yes — ' + drug.rems_program if (drug and drug.rems_required) else 'No' }}</div></div>
    <div><div class="ds-key">Patient State</div><div class="ds-val">{{ order.patient_state }}</div></div>
  </div></div>
  {% if allergies %}
  <div class="ds" style="background:var(--red-lt);border-top:1px solid rgba(229,57,53,.3)">
    <div class="ds-key" style="color:var(--red)">⚠ Patient Allergies</div>
    {% for a in allergies %}
    {# field is allergen_name in seed data (not allergen) #}
    <div style="font-size:11px;font-weight:600;color:var(--red);margin-top:4px">
      {{ a.allergen_name or a.get('allergen','Unknown') }} — {{ a.severity or '—' }}
    </div>
    {% endfor %}
  </div>
  {% endif %}
  {% if order.sop_flags %}
  <div class="ds">
    <div class="ds-key" style="margin-bottom:6px">SOP Flags Triggered</div>
    {% for flag in order.sop_flags %}
    <span class="badge b-warning" style="margin-right:6px;margin-bottom:4px">{{ flag.flag if flag is mapping else flag }}</span>
    {% endfor %}
  </div>
  {% endif %}
</div>
```

---

## Phase 3 — Dashboard + Agent Monitor  `[2–3 days]`

### New routes in `routers/ui.py`
- `GET /dashboard` → `templates/dashboard/index.html`
- `GET /agents` → `templates/agents/index.html`
- `GET /logs` → `templates/logs/index.html`

### New API routes in `routers/api.py`

**GET /api/metrics**
```python
@router.get("/metrics")
async def metrics(request: Request, _user=Depends(get_current_user)):
    db = _db(request)
    from datetime import date
    today_start = datetime.combine(date.today(), datetime.min.time()).replace(tzinfo=timezone.utc)
    processed = await db["orders"].count_documents({"status": {"$in": ["APPROVED","DENIED"]}, "created_at": {"$gte": today_start}})
    active     = await db["orders"].count_documents({"status": {"$in": ["PENDING","PROCESSING","REVIEWING"]}})
    pa_pending = await db["prior_auths"].count_documents({"status": "submitted"})
    # avg processing_ms from completed orders (if field exists)
    pipeline = [{"$match": {"processing_ms": {"$exists": True}}}, {"$group": {"_id": None, "avg": {"$avg": "$processing_ms"}}}]
    avg_result = await db["orders"].aggregate(pipeline).to_list(1)
    avg_ms = round(avg_result[0]["avg"]) if avg_result else 0
    return {"processed_today": processed, "active_orders": active, "avg_process_ms": avg_ms, "pa_pending": pa_pending}
```

**GET /api/agents/health**
```python
@router.get("/agents/health")
async def agents_health(request: Request, _user=Depends(get_current_user)):
    import httpx, asyncio
    agent_urls = {
        "patient": os.getenv("MCP_PATIENT_URL","http://erx-mcp-patient:8101").rstrip("/sse"),
        "provider": os.getenv("MCP_PROVIDER_URL","http://erx-mcp-provider:8102").rstrip("/sse"),
        "prescriber": os.getenv("MCP_PRESCRIBER_URL","http://erx-mcp-prescriber:8103").rstrip("/sse"),
        "orders": os.getenv("MCP_ORDERS_URL","http://erx-mcp-orders:8104").rstrip("/sse"),
        "drug": os.getenv("MCP_DRUG_URL","http://erx-mcp-drug:8105").rstrip("/sse"),
        "sig": os.getenv("MCP_SIG_URL","http://erx-mcp-sig:8106").rstrip("/sse"),
        "pharmacy": os.getenv("MCP_PHARMACY_URL","http://erx-mcp-pharmacy:8107").rstrip("/sse"),
        "eligibility": os.getenv("MCP_ELIGIBILITY_URL","http://erx-mcp-eligibility:8108").rstrip("/sse"),
        "prior_auth": os.getenv("MCP_PRIOR_AUTH_URL","http://erx-mcp-prior-auth:8109").rstrip("/sse"),
    }
    results = []
    async with httpx.AsyncClient(timeout=2.0) as client:
        for name, base_url in agent_urls.items():
            port = base_url.split(":")[-1]
            try:
                r = await client.get(f"{base_url}/health")
                ok = r.status_code == 200
            except Exception:
                ok = False
            results.append({"name": name, "port": port, "status": "running" if ok else "down"})
    return results
```

**GET /api/events** (SSE global activity)

> **Important**: Browser `EventSource` cannot send `Authorization` headers. This endpoint
> must use **session auth** (same cookie as UI routes), not Bearer JWT.
> Add it to `routers/ui.py` (not api.py), protected by `_get_session_user()`.

```python
# In routers/ui.py  (session-protected, NOT Bearer)
@router.get("/api/events")
async def events_stream(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)
    db = request.app.state.motor_db
    import json
    async def gen():
        try:
            async with db["audit_log"].watch(full_document="updateLookup") as stream:
                async for change in stream:
                    doc = change.get("fullDocument") or {}
                    if doc:
                        data = {
                            "agent":    doc.get("actor", ""),
                            "action":   doc.get("action", ""),
                            "outcome":  str(doc.get("outcome", {}))[:80],
                            "order_id": str(doc.get("order_id", "")),
                            "ts":       datetime.utcnow().isoformat(),
                        }
                        yield f"data: {json.dumps(data)}\n\n"
        except Exception:
            yield f"data: {json.dumps({'error': 'stream closed'})}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```

### `templates/dashboard/index.html`
```html
{% extends "base.html" %}
{% block title %}Dashboard — eRx Platform{% endblock %}
{% block page_title %}Dashboard{% endblock %}
{% block page_sub %}Real-time eRx processing{% endblock %}
{% block content %}

<!-- KPI stat cards -->
<div class="stats"
     hx-get="/partials/metrics" hx-trigger="every 30s" hx-swap="outerHTML">
  <div class="stat c-o">
    <div class="stat-lbl">Processed Today</div>
    <div class="stat-val">{{ metrics.processed_today | default(0) }}</div>
    <div class="stat-delta">orders approved or denied</div>
  </div>
  <div class="stat c-b">
    <div class="stat-lbl">Active Orders</div>
    <div class="stat-val">{{ metrics.active_orders | default(0) }}</div>
    <div class="stat-delta">in-flight now</div>
  </div>
  <div class="stat c-g">
    <div class="stat-lbl">Avg Process Time</div>
    <div class="stat-val">{{ '%.1f' | format(metrics.avg_process_ms / 1000) if metrics.avg_process_ms else '—' }}s</div>
    <div class="stat-delta">end-to-end</div>
  </div>
  <div class="stat c-r">
    <div class="stat-lbl">PA Pending</div>
    <div class="stat-val" style="color:var(--amber)">{{ metrics.pa_pending | default(0) }}</div>
    <div class="stat-delta">awaiting payer decision</div>
  </div>
</div>

<div class="grid-3-1">
  <!-- Live order queue -->
  <div class="panel">
    <div class="ph">
      <span class="ph-title">Live Order Queue</span>
      <span class="live-badge">● LIVE</span>
      <div class="ph-actions"><a href="/orders" class="btn btn-ghost btn-sm">View all</a></div>
    </div>
    <table class="tbl">
      <thead><tr><th>Order ID</th><th>Patient</th><th>Drug</th><th>Stage</th><th>Status</th></tr></thead>
      <tbody hx-get="/partials/orders?limit=8" hx-trigger="every 10s" hx-swap="innerHTML">
        {% for order in orders %}
        <tr onclick="window.location='/orders/{{ order.order_id }}'">
          <td class="mono">{{ order.order_id[:8] }}</td>
          <td>{{ order.patient_name or '—' }}</td>
          <td>{{ order.drug_ndc }}</td>
          <td>{% if order.current_agent %}<span class="mcp">{{ order.current_agent }}</span>{% else %}—{% endif %}</td>
          <td>{% set status = order.status %}{% include "partials/status_badge.html" %}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>

  <!-- Right col: activity feed -->
  <div class="col">
    <div class="panel" style="flex:1">
      <div class="ph"><span class="ph-title">Agent Activity</span><span class="live-badge">● SSE</span></div>
      <div id="act-feed" style="overflow:auto;max-height:300px"></div>
    </div>
  </div>
</div>

<script>
const src = new EventSource('/api/events');
src.onmessage = function(e) {
  const d = JSON.parse(e.data);
  const feed = document.getElementById('act-feed');
  if (!feed) return;
  const div = document.createElement('div');
  div.className = 'act-item';
  div.innerHTML = `<div class="act-ico" style="background:var(--teal-lt);color:var(--teal)">◎</div>
    <div><div class="act-title">${d.agent} › ${d.action}</div>
    <div class="act-meta">${d.ts?.slice(11,19) || ''} · ${d.order_id?.slice(-8) || ''}</div></div>`;
  feed.prepend(div);
  if (feed.children.length > 10) feed.removeChild(feed.lastChild);
};
</script>
{% endblock %}
```

### `templates/agents/index.html`
```html
{% extends "base.html" %}
{% block title %}Agent Monitor — eRx Platform{% endblock %}
{% block page_title %}Agent Monitor{% endblock %}
{% block page_sub %}9 domain MCP servers · LangGraph workflows live{% endblock %}
{% block content %}

<div class="panel">
  <div class="ph">
    <span class="ph-title">Domain MCP Servers</span>
    <span class="badge b-success" id="health-summary">Loading…</span>
    <div class="ph-actions"><button class="btn btn-ghost btn-sm" onclick="location.reload()">Refresh</button></div>
  </div>
  <div class="agent-grid" id="agent-grid">
    <!-- Populated by JS from /api/agents/health -->
  </div>
</div>

<!-- Active workflows -->
<div class="panel">
  <div class="ph"><span class="ph-title">Active Workflows</span><span class="live-badge">● LIVE</span></div>
  <div hx-get="/partials/active-workflows" hx-trigger="every 5s" hx-swap="innerHTML" style="padding:12px">
    {% for order in active_orders %}
    <div style="display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid var(--bg-border)">
      <span class="mono" style="font-size:10px;width:80px;flex-shrink:0">{{ order.order_id[:8] }}</span>
      <div class="pipeline" style="flex:1">
        {% set stages = ['patient','provider','prescriber','drug','sig','eligibility','prior_auth','pharmacy'] %}
        {% set ps = order.pipeline_state or {} %}
        {% for stage in stages %}
          {% if loop.index0 > 0 %}<div class="pipe-arr">→</div>{% endif %}
          {% set state = ps.get(stage, 'pending') if ps else 'pending' %}
          <div class="pipe {% if state == 'done' %}done{% elif state == 'active' %}active pulse{% endif %}">
            {% if state == 'done' %}✓ {% elif state == 'active' %}⟳ {% endif %}{{ stage[:4] | title }}
          </div>
        {% endfor %}
      </div>
    </div>
    {% else %}
    <div style="color:var(--t3);font-size:11px;padding:8px">No orders currently processing.</div>
    {% endfor %}
  </div>
</div>

<script>
fetch('/api/agents/health', {headers: {'Authorization': 'Bearer ' + (document.cookie.match(/token=([^;]+)/) || ['',''])[1]}})
  .then(r => r.json()).catch(() => [])
  .then(agents => {
    if (!agents.length) return;
    const grid = document.getElementById('agent-grid');
    const online = agents.filter(a => a.status === 'running').length;
    document.getElementById('health-summary').textContent = `${online}/9 Online`;
    document.getElementById('health-summary').className = 'badge ' + (online === 9 ? 'b-success' : 'b-warning');
    const portMap = {patient:'8101',provider:'8102',prescriber:'8103',orders:'8104',drug:'8105',sig:'8106',pharmacy:'8107',eligibility:'8108',prior_auth:'8109'};
    grid.innerHTML = agents.map(a => `
      <div class="ag">
        <div class="ag-top">
          <div class="dot ${a.status === 'running' ? 'dot-g' : 'dot-r'}"></div>
          <div class="ag-name">${a.name}</div>
          <span class="mcp ag-port">:${a.port}</span>
        </div>
        <div style="font-size:9px;color:var(--t3);margin-top:4px">${a.status === 'running' ? 'Online' : '⚠ Unreachable'}</div>
      </div>`).join('');
  });
</script>
{% endblock %}
```

---

## Phase 4 — Domain Viewers  `[3–4 days]`

Create `templates/domains/` directory. Each file extends `base.html`.
Each route sets `active_domain = 'patient'` (etc.) in the context.

### Domain routes to add to `routers/ui.py`

```python
@router.get("/patients", response_class=HTMLResponse)
async def patients_page(request: Request, q: str | None = None):
    user = _get_session_user(request)
    if not user: return _redirect_to_login()
    db = request.app.state.motor_db
    query = {}
    patients = []
    if q:
        # simple text search — adjust to your index
        query = {"$or": [{"last_name": {"$regex": q, "$options":"i"}},
                         {"first_name": {"$regex": q, "$options":"i"}}]}
    async for p in db["patients"].find(query).limit(20):
        patients.append(_serialize_doc(p))
    return templates.TemplateResponse(request=request, name="domains/patient.html",
        context={"patients": patients, "q": q, "current_user": user,
                 "active_page": None, "active_domain": "patient"})

# Similarly for /providers, /prescribers, /drugs, /sigs, /pharmacy, /eligibility, /prior-auth
# Each queries the relevant MongoDB collection and passes data to its template.
```

### Domain API endpoints to add to `routers/api.py`

```python
@router.get("/patients")
async def list_patients(request: Request, _user=Depends(get_current_user), q: str | None = None):
    db = _db(request)
    query = {}
    if q:
        query = {"$or": [{"last_name": {"$regex": q, "$options":"i"}},
                         {"first_name": {"$regex": q, "$options":"i"}}]}
    patients = []
    async for p in db["patients"].find(query).limit(20):
        patients.append(_serialize(p))
    return patients

@router.get("/providers/{npi}")
async def get_provider(npi: str, request: Request, _user=Depends(get_current_user)):
    db = _db(request)
    doc = await db["providers"].find_one({"npi": npi})
    if not doc: raise HTTPException(404, "Provider not found")
    return _serialize(doc)

@router.get("/drugs/interactions")
async def drug_interactions(request: Request, _user=Depends(get_current_user)):
    db = _db(request)
    # Orders with INTERACTION errors in the last 24h
    orders = []
    async for o in db["orders"].find({"errors": {"$elemMatch": {"$regex": "INTERACTION", "$options":"i"}}}).limit(20):
        orders.append(_serialize(o))
    return orders

@router.get("/prior-auths")
async def list_prior_auths(request: Request, _user=Depends(get_current_user), status: str | None = None):
    db = _db(request)
    query = {}
    if status: query["status"] = status
    pas = []
    async for pa in db["prior_auths"].find(query).sort("created_at", -1).limit(50):
        pas.append(_serialize(pa))
    return pas
```

### `templates/domains/prior_auth.html` — Kanban

> **Actual PA statuses in seed data**: `PENDING`, `APPROVED`, `DENIED`.
> Map PENDING → "Submitted / Pending" column. No `pending_info` or `submitted` values exist.

```html
{% extends "base.html" %}
{% block page_title %}Prior Auth{% endblock %}
{% block content %}
<div class="panel">
  <div class="ph"><span class="ph-title">Prior Auth Tracker</span>
    <span class="badge b-warning">{{ pa_groups.PENDING | length }} Pending</span>
    <div class="ph-actions"><a href="/prior-auth" class="btn btn-ghost btn-sm">Refresh</a></div>
  </div>
  <div class="kanban">
    {# Statuses in DB: PENDING, APPROVED, DENIED — mapped to 3 visible columns #}
    {% for col, label, css in [('PENDING','Pending (Submitted)','pending'),('APPROVED','Approved','approved'),('DENIED','Denied / Appeal','denied')] %}
    <div class="kb-col">
      <div class="kb-head {{ css }}">{{ label }} ({{ pa_groups[col] | length }})</div>
      {% for pa in pa_groups[col] %}
      <div class="kb-card">
        <div class="kb-drug">{{ pa.drug_name or pa.drug_ndc or '—' }}</div>
        <div class="kb-patient">{{ pa.patient_name or (pa.patient_id[:8] + '…' if pa.patient_id else '—') }}</div>
        <div class="kb-payer">{{ pa.payer_name or pa.payer_id or '—' }}</div>
        <div class="kb-meta">
          <span class="mcp" style="font-size:8px">PA#{{ pa.pa_id or pa._id[-6:] }}</span>
          {% if pa.auto_approved %}<span class="badge b-success" style="font-size:8px">Auto</span>{% endif %}
        </div>
      </div>
      {% endfor %}
    </div>
    {% endfor %}
  </div>
</div>
{% endblock %}
```

In the `/prior-auth` UI route, group PAs:
```python
from collections import defaultdict
pa_groups = defaultdict(list)
async for pa in db["prior_auths"].find({}).sort("created_at", -1).limit(100):
    pa_groups[pa.get("status", "PENDING")].append(_serialize_doc(pa))
# Pass: context={"pa_groups": dict(pa_groups), ...}
```

---

## Phase 5 — Orchestrator Enrichment  `[1–2 days]`

### Add to each node in `orchestrator/nodes/*.py`

At the **start** of each node function, set `current_agent` and mark the stage active:
```python
await state["motor_db"]["orders"].update_one(
    {"_id": ObjectId(order_id)},
    {"$set": {
        "current_agent": "patient",          # use the domain name
        "pipeline_state.patient": "active",
    }}
)
```

At the **end** of each node (success), mark done and append to agent_decisions:
```python
from datetime import datetime, timezone
await state["motor_db"]["orders"].update_one(
    {"_id": ObjectId(order_id)},
    {"$set": {"pipeline_state.patient": "done"},
     "$push": {"agent_decisions": {
         "agent": "patient", "tool": "patient_lookup",
         "outcome": "verified", "ms": elapsed_ms,
         "timestamp": datetime.now(timezone.utc).isoformat()
     }}}
)
```

On error, set `"pipeline_state.{domain}": "error"`.

For `patient_name`: after patient lookup resolves, write:
```python
# Non-PHI display name — first initial + last name only
first = (patient.first_name or "")[:1]
last  = patient.last_name or ""
display = f"{first}. {last}".strip(". ")
await db["orders"].update_one({"_id": oid}, {"$set": {"patient_name": display}})
```

---

## Phase 6 — Log Viewer (nice-to-have)  `[1 day]`

### Add to `shared/logging.py`
```python
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

class MongoLogHandler(logging.Handler):
    """Async-safe structlog sink that writes to app_logs collection."""
    def __init__(self, mongodb_url: str, db_name: str):
        super().__init__()
        client = AsyncIOMotorClient(mongodb_url)
        self._col = client[db_name]["app_logs"]

    def emit(self, record):
        try:
            import json
            msg = json.loads(record.getMessage()) if record.getMessage().startswith('{') else {"event": record.getMessage()}
            msg["ts"] = datetime.now(timezone.utc)
            msg["level"] = record.levelname
            asyncio.get_event_loop().create_task(self._col.insert_one(msg))
        except Exception:
            pass
```

### Add to `db/setup/init_collections.py`
```python
await db["app_logs"].create_index("ts", expireAfterSeconds=2592000)  # 30-day TTL
```

### `GET /api/logs` route
```python
@router.get("/logs")
async def get_logs(request: Request, _user=Depends(get_current_user),
                   level: str | None = None, service: str | None = None,
                   q: str | None = None, limit: int = Query(50, le=200)):
    db = _db(request)
    query: dict = {}
    if level:   query["level"]   = level.upper()
    if service: query["service"] = service
    if q:       query["$text"]   = {"$search": q}
    logs = []
    async for doc in db["app_logs"].find(query).sort("ts", -1).limit(limit):
        doc["_id"] = str(doc["_id"])
        doc["ts"]  = doc["ts"].isoformat() if isinstance(doc.get("ts"), datetime) else str(doc.get("ts",""))
        logs.append(doc)
    return logs
```

---

---

## Missing HTMX Partial Endpoints (add to `routers/ui.py`)

The dashboard and agent monitor templates poll these partials. Both must be added:

```python
@router.get("/partials/metrics", response_class=HTMLResponse)
async def partial_metrics(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)
    db = request.app.state.motor_db
    from datetime import date
    today_start = datetime.combine(date.today(), datetime.min.time())
    processed  = await db["orders"].count_documents({"status": {"$in": ["APPROVED","DENIED"]}, "created_at": {"$gte": today_start}})
    active     = await db["orders"].count_documents({"status": {"$in": ["PENDING","PROCESSING","REVIEWING"]}})
    pa_pending = await db["prior_auths"].count_documents({"status": "PENDING"})
    # Return replacement for the .stats div (hx-swap="outerHTML" on the stats div)
    return templates.TemplateResponse(request=request, name="partials/metrics.html",
        context={"processed": processed, "active": active, "pa_pending": pa_pending})


@router.get("/partials/active-workflows", response_class=HTMLResponse)
async def partial_active_workflows(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)
    db = request.app.state.motor_db
    active_orders = []
    async for doc in db["orders"].find({"status": {"$in": ["PROCESSING","REVIEWING"]}}).sort("created_at", -1).limit(10):
        active_orders.append({
            "order_id":      str(doc["_id"]),
            "pipeline_state": doc.get("pipeline_state", {}),
            "current_agent":  doc.get("current_agent", ""),
        })
    return templates.TemplateResponse(request=request, name="partials/active_workflows.html",
        context={"active_orders": active_orders})
```

Also create `templates/partials/metrics.html` (a stats grid fragment) and
`templates/partials/active_workflows.html` (the workflow rows fragment) matching
the HTML used in the dashboard and agents templates respectively.

---

## nginx SSE fix (required for /api/events to work through nginx)

Add to `infra/nginx/nginx.conf` inside the relevant `location /api/` block:
```nginx
proxy_buffering      off;
proxy_read_timeout   3600s;
proxy_http_version   1.1;
proxy_set_header     Connection "";
```

---

## Restart reference

| Changed files | Command |
|---|---|
| `services/gateway/**` | `docker restart erx-gateway` |
| `orchestrator/nodes/**` | `docker restart erx-orchestrator` |
| `shared/logging.py` | `make dev-down && make dev` |
| `infra/nginx/nginx.conf` | `docker restart erx-nginx` |

After any restart: `docker ps --filter "name=erx-" --format "table {{.Names}}\t{{.Status}}"`

---

## Definition of Done

- [ ] Dark shell renders on all pages (no white backgrounds)
- [ ] Login page dark card, Optum orange submit button
- [ ] Orders list shows Current Agent `.mcp` badge and patient display name
- [ ] Order Detail shows `.pipeline` visualization from `pipeline_state` field
- [ ] Order Detail shows formatted agent reasoning trace (not raw dict)
- [ ] Review page shows drug tier, patient allergies, SOP flags above form
- [ ] Dashboard KPI cards populated from `/api/metrics`
- [ ] Agent Monitor shows all 9 agents with green/red status dot
- [ ] Prior Auth kanban renders 4 columns from `prior_auths` collection
- [ ] All domain viewers load without 500 errors
- [ ] SSE activity feed updates in real time on Dashboard
- [ ] Full demo flow works: login → dashboard → orders → detail → review → submit
- [ ] No raw PHI in any rendered HTML (no SSN, full DOB, MBI, full name)

---

## One-Shot Claude CLI Prompt

Copy and paste this entire block to Claude CLI to implement the full overhaul in one session:

```
Read CLAUDE.md and UI_OVERHAUL.md fully before writing any code.

You are implementing the complete UI overhaul for the eRx Platform gateway.
The stack is running: `make dev` is already up. Do not restart the full stack — only restart
individual containers as you go.

Work through Phases 1–5 in order. After each phase, restart erx-gateway and verify
`curl -s http://localhost:8000/api/health` returns {"status":"ok","mongodb":"ok"} and
that http://localhost loads without a 500 error before proceeding.

KNOWN ISSUES to handle (do not reproduce these bugs):

1. Browser EventSource cannot send Authorization headers.
   /api/events MUST be in routers/ui.py using _get_session_user() — not in api.py with Bearer JWT.

2. Drug collection has no formulary_tier field. Use: drug.brand_name, drug.generic_name,
   drug.dea_schedule, drug.rems_required, drug.rems_program.

3. Patient allergies field is allergen_name (not allergen). Template: a.allergen_name.

4. Prior auth statuses in DB are PENDING, APPROVED, DENIED only.
   Kanban maps: PENDING → "Pending (Submitted)", APPROVED → "Approved", DENIED → "Denied / Appeal".

5. Two HTMX partials must be created in routers/ui.py:
   GET /partials/metrics → returns updated .stats grid HTML
   GET /partials/active-workflows → returns workflow rows HTML for agent monitor

6. Create these template subdirectories before writing templates:
   services/gateway/templates/dashboard/
   services/gateway/templates/agents/
   services/gateway/templates/logs/
   services/gateway/templates/domains/
   services/gateway/templates/partials/ (already exists, add metrics.html + active_workflows.html)

PHASE ORDER:
Phase 1: tokens.css + base.html + login.html + status_badge.html → restart erx-gateway → verify
Phase 2: orders/index.html + order_row.html + orders/detail.html + orders/review.html + ui.py route updates → restart erx-gateway → verify
Phase 3: dashboard/index.html + agents/index.html + /api/metrics + /api/events (session-auth) + /api/agents/health (api.py) + /partials/metrics + /partials/active-workflows → restart erx-gateway → verify
Phase 4: All 9 domain templates in templates/domains/ + domain UI routes in ui.py + domain API endpoints in api.py → restart erx-gateway → verify
Phase 5: Update each orchestrator/nodes/*.py to write pipeline_state, current_agent, agent_decisions, patient_name on state transitions → restart erx-orchestrator → verify

After all phases complete, run the full demo flow:
1. http://localhost → dark login page ✓
2. Login admin/erx_test_2026 → dashboard with KPI cards ✓
3. /orders → dark table with current_agent mcp badges ✓
4. Click any order → pipeline visualization + agent trace ✓
5. Click PENDING_HUMAN order → review page with clinical context + allergies + SOP flags ✓
6. Submit APPROVED → redirect to detail with updated status ✓
7. /agents → 9 agent cards with status dots ✓
8. /prior-auth → kanban with PENDING/APPROVED/DENIED columns ✓

Report any files changed and any errors encountered at each phase boundary.
```
