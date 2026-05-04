// AgentMonitor.jsx — Agent Monitor screen

const agents = [
  { id: 'patient',    name: 'Patient',    port: ':8101', p95: '84ms',   calls: '1.2k', errors: '0',  status: 'online',  tools: 'patient_lookup · validate · allergies' },
  { id: 'provider',   name: 'Provider',   port: ':8102', p95: '95ms',   calls: '892',  errors: '0',  status: 'online',  tools: 'provider_lookup · affiliations · supervision' },
  { id: 'prescriber', name: 'Prescriber', port: ':8103', p95: '211ms',  calls: '788',  errors: '2',  status: 'online',  tools: 'validate_dea · state_license · epcs · pdmp_check' },
  { id: 'orders',     name: 'Orders',     port: ':8104', p95: '165ms',  calls: '2.1k', errors: '1',  status: 'online',  tools: 'create · submit · refill · cancel · status' },
  { id: 'drug',       name: 'Drug',       port: ':8105', p95: '93ms',   calls: '3.4k', errors: '0',  status: 'online',  tools: 'lookup · check_interactions · formulary · schedule' },
  { id: 'sig',        name: 'Sig',        port: ':8106', p95: '47ms',   calls: '1.1k', errors: '3',  status: 'online',  tools: 'parse_sig · validate_sig · generate_label_text' },
  { id: 'eligibility',name: 'Eligibility',port: ':8107', p95: '1.8s',   calls: '654',  errors: '7',  status: 'warn',    tools: 'check_eligibility · formulary_status · copay · gap' },
  { id: 'pharmacy',   name: 'Pharmacy',   port: ':8108', p95: '178ms',  calls: '788',  errors: '0',  status: 'online',  tools: 'find_pharmacy · route · dispense_status · transfer' },
  { id: 'priorauth',  name: 'Prior Auth', port: ':8109', p95: '320ms',  calls: '201',  errors: '0',  status: 'online',  tools: 'determine_pa · auto_approval · submit · get_status' },
];

const workflows = [
  {
    id: 'RX-00486',
    steps: [
      { label: '✓ Patient', state: 'done' },
      { label: '✓ Provider', state: 'done' },
      { label: '✓ Drug', state: 'done' },
      { label: '✓ Sig', state: 'done' },
      { label: '⟳ Eligibility 340ms', state: 'active' },
      { label: 'Pharmacy', state: 'pending' },
    ],
    actions: null,
  },
  {
    id: 'RX-00487',
    steps: [
      { label: '✓ Patient', state: 'done' },
      { label: '✓ Provider', state: 'done' },
      { label: '⏸ Supervisor Sign-off', state: 'paused' },
    ],
    actions: ['Approve', 'Reject'],
  },
  {
    id: 'RX-00488',
    steps: [
      { label: '✓ Patient', state: 'done' },
      { label: '✓ Provider', state: 'done' },
      { label: '✓ Drug', state: 'done' },
      { label: '✓ Sig', state: 'done' },
      { label: '✓ Prescriber', state: 'done' },
      { label: '✓ Eligibility', state: 'done' },
      { label: '✓ PA', state: 'done' },
      { label: '⟳ Pharmacy', state: 'active' },
    ],
    actions: null,
  },
];

function AgentCard({ agent, onClick }) {
  const dotColor = agent.status === 'online' ? '#00A86B' : '#FF612B';
  const isWarn = agent.status === 'warn';
  return (
    <div onClick={() => onClick(agent.id)} style={{
      background: '#141826',
      border: `1px solid ${isWarn ? 'rgba(245,158,11,.3)' : 'rgba(255,255,255,.07)'}`,
      borderRadius: 8, padding: '10px 12px',
      cursor: 'pointer', transition: 'all .16s cubic-bezier(.4,0,.2,1)',
    }}
    onMouseEnter={e => { e.currentTarget.style.background = '#202840'; e.currentTarget.style.borderColor = 'rgba(255,255,255,.12)'; }}
    onMouseLeave={e => { e.currentTarget.style.background = '#141826'; e.currentTarget.style.borderColor = isWarn ? 'rgba(245,158,11,.3)' : 'rgba(255,255,255,.07)'; }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 5 }}>
        <div style={{ width: 7, height: 7, borderRadius: '50%', background: dotColor, boxShadow: `0 0 5px ${dotColor}`, animation: isWarn ? 'erx-pulse 2s ease-in-out infinite' : 'none', flexShrink: 0 }}></div>
        <div style={{ fontSize: 11, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>{agent.name}</div>
        <span style={{ fontFamily: 'monospace', fontSize: 9, background: 'rgba(0,123,138,.12)', color: '#007B8A', padding: '1px 5px', borderRadius: 3, border: '1px solid rgba(0,123,138,.3)' }}>{agent.port}</span>
      </div>
      <div style={{ display: 'flex', gap: 10, marginBottom: 4 }}>
        <div style={{ fontSize: 9, color: '#505878' }}>p95 <strong style={{ color: isWarn && agent.id === 'eligibility' ? '#F59E0B' : '#8B95B5', fontWeight: 600 }}>{agent.p95}</strong></div>
        <div style={{ fontSize: 9, color: '#505878' }}>calls <strong style={{ color: '#8B95B5', fontWeight: 600 }}>{agent.calls}</strong></div>
        <div style={{ fontSize: 9, color: '#505878' }}>errors <strong style={{ color: parseInt(agent.errors) > 0 ? (isWarn ? '#F59E0B' : '#8B95B5') : '#8B95B5', fontWeight: 600 }}>{agent.errors}</strong></div>
      </div>
      <div style={{ fontSize: 9, color: '#505878', lineHeight: 1.4 }}>{agent.tools}</div>
    </div>
  );
}

function WorkflowRow({ wf }) {
  const stepStyles = {
    done:    { background: 'rgba(0,168,107,.12)', borderColor: 'rgba(0,168,107,.3)', color: '#2ecc71' },
    active:  { background: 'rgba(255,97,43,.12)',  borderColor: 'rgba(255,97,43,.4)',  color: '#FF612B', animation: 'erx-pulse 2s ease-in-out infinite' },
    paused:  { background: 'rgba(245,158,11,.12)', borderColor: 'rgba(245,158,11,.3)',color: '#F59E0B' },
    pending: { background: '#141826', borderColor: 'rgba(255,255,255,.07)', color: '#505878' },
  };
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 0, padding: '6px 0', borderBottom: '1px solid rgba(255,255,255,.04)', flexWrap: 'wrap', rowGap: 4 }}>
      <span style={{ fontFamily: 'monospace', fontSize: 10, color: '#505878', width: 80, flexShrink: 0 }}>{wf.id}</span>
      <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 0, rowGap: 3, flex: 1 }}>
        {wf.steps.map((s, i) => (
          <React.Fragment key={i}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '4px 9px', border: '1px solid', borderRadius: 4, fontSize: 9.5, fontWeight: 600, ...stepStyles[s.state] }}>{s.label}</div>
            {i < wf.steps.length - 1 && <span style={{ color: '#2E3452', padding: '0 3px', fontSize: 10 }}>→</span>}
          </React.Fragment>
        ))}
      </div>
      {wf.actions && (
        <div style={{ display: 'flex', gap: 6, marginLeft: 10 }}>
          <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: 'transparent', color: '#1974D2', border: '1px solid rgba(25,116,210,.4)', cursor: 'pointer', fontFamily: 'inherit' }}>Approve</button>
          <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: 'rgba(229,57,53,.12)', color: '#E53935', border: '1px solid rgba(229,57,53,.3)', cursor: 'pointer', fontFamily: 'inherit' }}>Reject</button>
        </div>
      )}
    </div>
  );
}

function AgentMonitor({ onNavigate }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Agent grid */}
      <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
        <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>Domain MCP Servers — 9/9 Online</span>
          <span style={{ display: 'inline-flex', alignItems: 'center', padding: '2px 7px', borderRadius: 10, fontSize: 9.5, fontWeight: 700, background: 'rgba(0,168,107,.12)', color: '#2ecc71', border: '1px solid rgba(0,168,107,.25)' }}>All Healthy</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 8, padding: 12 }}>
          {agents.map(a => <AgentCard key={a.id} agent={a} onClick={onNavigate} />)}
        </div>
      </div>

      {/* LangGraph workflows */}
      <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
        <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>LangGraph — Active Workflows</span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 7px', borderRadius: 10, fontSize: 9, fontWeight: 700, background: 'rgba(0,168,107,.12)', color: '#00A86B', border: '1px solid rgba(0,168,107,.3)' }}>● SSE stream</span>
        </div>
        <div style={{ padding: '12px 15px' }}>
          {workflows.map(wf => <WorkflowRow key={wf.id} wf={wf} />)}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { AgentMonitor });
