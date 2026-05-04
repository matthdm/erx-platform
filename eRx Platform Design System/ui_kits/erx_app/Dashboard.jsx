// Dashboard.jsx — eRx Platform Dashboard screen

function Badge({ children, variant = 'neutral' }) {
  const variants = {
    success: { background: 'rgba(0,168,107,.12)', color: '#2ecc71', border: '1px solid rgba(0,168,107,.25)' },
    warning: { background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '1px solid rgba(245,158,11,.25)' },
    error:   { background: 'rgba(229,57,53,.12)',  color: '#f87171', border: '1px solid rgba(229,57,53,.25)' },
    info:    { background: 'rgba(25,116,210,.12)', color: '#60a5fa', border: '1px solid rgba(25,116,210,.25)' },
    neutral: { background: 'rgba(255,255,255,.05)', color: '#505878', border: '1px solid rgba(255,255,255,.07)' },
    orange:  { background: 'rgba(255,97,43,.12)', color: '#FF612B', border: '1px solid rgba(255,97,43,.25)' },
  };
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 4,
      padding: '2px 7px', borderRadius: 10,
      fontSize: 9.5, fontWeight: 700, whiteSpace: 'nowrap',
      ...variants[variant],
    }}>{children}</span>
  );
}

function McpTag({ children }) {
  return (
    <span style={{
      display: 'inline-block', padding: '1px 6px', borderRadius: 3,
      fontSize: 9, fontWeight: 700,
      background: 'rgba(0,123,138,.12)', color: '#007B8A',
      border: '1px solid rgba(0,123,138,.3)',
      letterSpacing: '.02em', fontFamily: "'JetBrains Mono', monospace",
    }}>{children}</span>
  );
}

function StatCard({ label, value, delta, deltaColor, accentColor }) {
  return (
    <div style={{
      background: '#1A2035', border: '1px solid rgba(255,255,255,.07)',
      borderRadius: 12, padding: '14px 16px',
      boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)',
      position: 'relative', overflow: 'hidden', cursor: 'pointer',
      transition: 'all .16s cubic-bezier(.4,0,.2,1)',
    }}
    onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,.12)'; e.currentTarget.style.background = '#202840'; }}
    onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,.07)'; e.currentTarget.style.background = '#1A2035'; }}
    >
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 2, background: accentColor }}></div>
      <div style={{ fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', color: '#505878', marginBottom: 6 }}>{label}</div>
      <div style={{ fontSize: 28, fontWeight: 800, lineHeight: 1, marginBottom: 4, color: '#F1F3FA' }}>{value}</div>
      <div style={{ fontSize: 10, color: '#505878' }}><span style={{ color: deltaColor }}>{delta.icon} {delta.val}</span> {delta.suffix}</div>
    </div>
  );
}

const orders = [
  { id: 'RX-00481', patient: 'Sarah M.',  drug: 'Lisinopril 10mg',    stage: 'eligibility', status: 'Verifying',    sv: 'info' },
  { id: 'RX-00482', patient: 'James K.',  drug: 'Metformin 500mg',    stage: 'pharmacy',    status: 'Routing',      sv: 'success' },
  { id: 'RX-00483', patient: 'Aisha T.',  drug: 'Humira 40mg',        stage: 'prior-auth',  status: 'PA Required',  sv: 'warning', sel: true },
  { id: 'RX-00484', patient: 'Robert C.', drug: 'Atorvastatin 20mg',  stage: 'drug',        status: 'Interaction ⚠',sv: 'error' },
  { id: 'RX-00485', patient: 'Maria L.',  drug: 'Sertraline 50mg',    stage: 'dispensed',   status: 'Dispensed ✓',  sv: 'success' },
];

const pipelineSteps = [
  { label: '✓ Patient',  state: 'done' },
  { label: '✓ Provider', state: 'done' },
  { label: '✓ Drug',     state: 'done' },
  { label: '✓ Elig.',    state: 'done' },
  { label: '⟳ PA',       state: 'active' },
  { label: 'Pharmacy',   state: 'pending' },
];

const activityFeed = [
  { iconName: 'send', color: '#007B8A', title: <>prior_auth › submit_pa <McpTag>PA#29481</McpTag></>, meta: '0.3s · RX-00483 · Aetna portal' },
  { iconName: 'check-circle', color: '#00A86B', title: <>eligibility › check_coverage <Badge variant="success">covered</Badge></>, meta: '142ms · RX-00481 · BlueCross' },
  { iconName: 'alert-triangle', color: '#E53935', title: <>drug › check_interactions <Badge variant="error">MAJOR</Badge></>, meta: '89ms · RX-00484 · Warfarin × Atorva' },
  { iconName: 'building-2', color: '#1974D2', title: <>pharmacy › route_prescription <McpTag>CVS#4821</McpTag></>, meta: '210ms · RX-00482 · In-network' },
];

function PipeStep({ state, label }) {
  const styles = {
    done:    { background: 'rgba(0,168,107,.12)', borderColor: 'rgba(0,168,107,.3)', color: '#2ecc71' },
    active:  { background: 'rgba(255,97,43,.12)',  borderColor: 'rgba(255,97,43,.4)',  color: '#FF612B', animation: 'erx-pulse 2s ease-in-out infinite' },
    pending: { background: '#141826', borderColor: 'rgba(255,255,255,.07)', color: '#505878' },
  };
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 4,
      padding: '4px 9px', border: '1px solid',
      borderRadius: 4, fontSize: 9.5, fontWeight: 600,
      ...styles[state],
    }}>{label}</div>
  );
}

function Dashboard({ onNavigate }) {
  const [procCount, setProcCount] = React.useState(1284);

  React.useEffect(() => {
    const iv = setInterval(() => {
      if (Math.random() > 0.5) setProcCount(c => c + Math.floor(Math.random() * 3));
    }, 3500);
    return () => clearInterval(iv);
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Stat cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 12 }}>
        <StatCard label="Processed Today"  value={procCount.toLocaleString()} accentColor="#FF612B" delta={{ icon: '↑', val: '8.3%', suffix: 'vs yesterday' }} deltaColor="#00A86B" />
        <StatCard label="Active Orders"    value="342"  accentColor="#1974D2" delta={{ icon: '', val: '12', suffix: 'in-flight now' }} deltaColor="#00A86B" />
        <StatCard label="Avg Process Time" value="1.4s" accentColor="#00A86B" delta={{ icon: '', val: 'p95 2.1s', suffix: '' }} deltaColor="#00A86B" />
        <StatCard label="PA Pending"       value={<span style={{ color: '#F59E0B' }}>47</span>} accentColor="#E53935" delta={{ icon: '↑', val: '5', suffix: 'since 9am' }} deltaColor="#E53935" />
      </div>

      {/* Main grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 14 }}>
        {/* Order queue */}
        <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
          <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 13 }}>◈</span>
            <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>Live Order Queue</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 7px', borderRadius: 10, fontSize: 9, fontWeight: 700, background: 'rgba(0,168,107,.12)', color: '#00A86B', border: '1px solid rgba(0,168,107,.3)' }}>● LIVE</span>
            <button style={{ padding: '4px 9px', borderRadius: 4, fontSize: 10, fontWeight: 600, background: '#202840', color: '#8B95B5', border: 'none', cursor: 'pointer', marginLeft: 4 }}>View all</button>
          </div>
          {/* Filter bar */}
          <div style={{ display: 'flex', gap: 8, padding: '10px 14px', borderBottom: '1px solid rgba(255,255,255,.07)', alignItems: 'center' }}>
            <select style={{ background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#8B95B5', padding: '5px 9px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', cursor: 'pointer', outline: 'none' }}>
              <option>All Status</option><option>Verifying</option><option>Routing</option><option>PA Required</option><option>Dispensed</option>
            </select>
            <input placeholder="Search patient, drug, order ID…" style={{ background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#F1F3FA', padding: '5px 11px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', outline: 'none', flex: 1 }} />
          </div>
          {/* Table */}
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ background: '#141826' }}>
                {['Order ID','Patient','Drug','Stage','Status'].map(h => (
                  <th key={h} style={{ padding: '8px 11px', textAlign: 'left', fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.05em', color: '#505878', borderBottom: '1px solid rgba(255,255,255,.07)' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {orders.map(o => (
                <tr key={o.id} onClick={() => onNavigate('orders2')}
                  style={{ cursor: 'pointer', background: o.sel ? '#26304D' : 'transparent', transition: 'all .16s' }}
                  onMouseEnter={e => { if (!o.sel) e.currentTarget.style.background = '#202840'; Array.from(e.currentTarget.cells).forEach(c => c.style.color = '#F1F3FA'); }}
                  onMouseLeave={e => { if (!o.sel) e.currentTarget.style.background = o.sel ? '#26304D' : 'transparent'; Array.from(e.currentTarget.cells).forEach(c => c.style.color = '#8B95B5'); }}
                >
                  <td style={{ padding: '9px 11px', fontSize: 11, color: '#505878', borderBottom: '1px solid rgba(255,255,255,.04)', fontFamily: 'monospace' }}>{o.id}</td>
                  <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>{o.patient}</td>
                  <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>{o.drug}</td>
                  <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}><McpTag>{o.stage}</McpTag></td>
                  <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}><Badge variant={o.sv}>{o.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Right column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {/* Order detail */}
          <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
            <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>RX-00483</span>
              <Badge variant="warning">PA Required</Badge>
            </div>
            <div style={{ padding: '12px 15px', borderBottom: '1px solid rgba(255,255,255,.07)' }}>
              <div style={{ fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', color: '#505878', marginBottom: 8 }}>LangGraph Pipeline</div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 0, flexWrap: 'wrap', rowGap: 4 }}>
                {pipelineSteps.map((s, i) => (
                  <React.Fragment key={i}>
                    <PipeStep {...s} />
                    {i < pipelineSteps.length - 1 && <span style={{ color: '#2E3452', padding: '0 3px', fontSize: 10 }}>→</span>}
                  </React.Fragment>
                ))}
              </div>
            </div>
            <div style={{ padding: '12px 15px' }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px 16px' }}>
                {[
                  ['Patient', 'Aisha T. (MBI ••••4821)'],
                  ['Prescriber', 'Dr. K. Shah NPI 1234567890'],
                  ['Drug (NDC)', 'Humira 40mg'],
                  ['Formulary', <Badge variant="warning">Tier 4 — PA</Badge>],
                ].map(([k, v]) => (
                  <div key={k}>
                    <div style={{ fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', color: '#505878', marginBottom: 3 }}>{k}</div>
                    <div style={{ fontSize: 11, color: '#F1F3FA' }}>{v}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Activity feed */}
          <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden', flex: 1 }}>
            <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>Agent Activity</span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 7px', borderRadius: 10, fontSize: 9, fontWeight: 700, background: 'rgba(0,168,107,.12)', color: '#00A86B', border: '1px solid rgba(0,168,107,.3)' }}>● SSE</span>
            </div>
            <div style={{ overflowY: 'auto', maxHeight: 200 }}>
              {activityFeed.map((a, i) => (
                <div key={i} style={{ display: 'flex', gap: 10, padding: '8px 14px', borderBottom: '1px solid rgba(255,255,255,.04)', alignItems: 'flex-start' }}>
                  <div style={{ width: 26, height: 26, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 11, flexShrink: 0, background: a.color + '20', color: a.color }}>
                    <LucideIcon name={a.iconName} size={13} color={a.color} />
                  </div>
                  <div>
                    <div style={{ fontSize: 11, fontWeight: 600, color: '#F1F3FA' }}>{a.title}</div>
                    <div style={{ fontSize: 10, color: '#505878', marginTop: 1 }}>{a.meta}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { Dashboard, Badge, McpTag, PipeStep });
