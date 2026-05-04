// Topbar.jsx — eRx Platform top bar
// 52px fixed height, page title + subtitle, live indicator, action buttons

const pageMeta = {
  dashboard:   ['Dashboard',           'May 1, 2026 · Real-time eRx processing'],
  orders:      ['All Orders',          '342 active · Filter and manage prescriptions'],
  orders2:     ['Order Detail',        'RX-00483 · Humira 40mg · Aisha T.'],
  agents:      ['Agent Monitor',       '9 domain MCP servers · LangGraph workflows live'],
  logs:        ['Log Viewer',          'structlog · MongoDB app_logs · 30-day TTL · Auto-refresh 5s'],
  patient:     ['Patient Domain',      'MCP Server :8101 · patient_lookup · demographics · PHI'],
  provider:    ['Provider Domain',     'MCP Server :8102 · NPI registry · affiliations · supervision'],
  prescriber:  ['Prescriber Domain',   'MCP Server :8103 · DEA · state license · EPCS · PDMP'],
  drug:        ['Drug & Interactions', 'MCP Server :8105 · NDC lookup · interaction alerts · formulary'],
  sig:         ['Sig Parser',          'MCP Server :8106 · NCPDP structured sig · safety validation'],
  pharmacy:    ['Pharmacy',            'MCP Server :8108 · NCPDP routing · dispense tracking'],
  eligibility: ['Eligibility',         'MCP Server :8107 · PBM real-time check · formulary · copay'],
  priorauth:   ['Prior Authorization', 'MCP Server :8109 · 47 active · Kanban · auto-approval'],
};

function Topbar({ activePage, onNewRx }) {
  const [title, sub] = pageMeta[activePage] || ['Dashboard', ''];
  const [live, setLive] = React.useState(true);

  return (
    <div style={{
      height: 52, background: '#141826',
      borderBottom: '1px solid rgba(255,255,255,.07)',
      display: 'flex', alignItems: 'center',
      padding: '0 20px', gap: 14, flexShrink: 0,
    }}>
      {/* Title */}
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#F1F3FA' }}>{title}</div>
        <div style={{ fontSize: 10, color: '#505878', marginTop: 1 }}>{sub}</div>
      </div>

      {/* Live indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
        <div style={{
          width: 7, height: 7, borderRadius: '50%',
          background: '#00A86B', boxShadow: '0 0 6px #00A86B',
          animation: 'erx-pulse 2s ease-in-out infinite', flexShrink: 0,
        }}></div>
        <span style={{ fontSize: 10, color: '#505878' }}>LangGraph live</span>
      </div>

      {/* Actions */}
      <div style={{ display: 'flex', gap: 8 }}>
        <button style={{
          padding: '6px 13px', borderRadius: 4, fontSize: 11, fontWeight: 600,
          background: '#202840', color: '#8B95B5', border: 'none', cursor: 'pointer',
          fontFamily: "'Inter', system-ui, sans-serif",
          transition: 'all .16s cubic-bezier(.4,0,.2,1)',
        }}
        onMouseEnter={e => { e.target.style.background = '#26304D'; e.target.style.color = '#F1F3FA'; }}
        onMouseLeave={e => { e.target.style.background = '#202840'; e.target.style.color = '#8B95B5'; }}
        >Export</button>
        <button onClick={onNewRx} style={{
          padding: '6px 13px', borderRadius: 4, fontSize: 11, fontWeight: 600,
          background: '#FF612B', color: '#fff', border: 'none', cursor: 'pointer',
          fontFamily: "'Inter', system-ui, sans-serif",
          transition: 'all .16s cubic-bezier(.4,0,.2,1)',
        }}
        onMouseEnter={e => e.target.style.background = '#E5511F'}
        onMouseLeave={e => e.target.style.background = '#FF612B'}
        >+ New eRx</button>
      </div>
    </div>
  );
}

Object.assign(window, { Topbar, pageMeta });
