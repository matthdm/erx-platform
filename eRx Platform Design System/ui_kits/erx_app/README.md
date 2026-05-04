# eRx Platform — Web App UI Kit

## Overview
High-fidelity recreation of the eRx Platform clinical operations web application. Based directly on `erx_ui_mockup.html` and the architecture planning docs.

## Design Width
1280px desktop (dense clinical UI). Min viable: 1024px.

## Screens Covered
1. **Dashboard** — Stat cards, live order queue, order detail panel, agent activity feed
2. **Agent Monitor** — 9 domain MCP server cards, LangGraph workflow viewer
3. **Orders** — Full order list with filters
4. **Prior Auth** — Kanban board (Submitted / Pending / Approved / Denied)
5. **Log Viewer** — structlog viewer with filter bar

## Components
- `Sidebar.jsx` — 232px nav sidebar with brand, sections, nav items, badges, footer
- `Topbar.jsx` — 52px topbar with page title, live indicator, action buttons
- `Dashboard.jsx` — Full dashboard screen
- `AgentMonitor.jsx` — Agent grid + LangGraph workflow panel
- `OrdersTable.jsx` — Orders list view with filter bar
- `PriorAuth.jsx` — Kanban prior auth tracker
- `LogViewer.jsx` — Log viewer with filter bar

## Usage
Load `index.html` directly — all components are embedded via Babel/JSX.
Click nav items to switch screens. Interactive: filter bar, PA kanban click-through.
