// LogViewer.jsx — structlog viewer screen

const LOG_LEVELS = ['ALL', 'INFO', 'WARN', 'ERROR'];
const LOG_SERVICES = ['All Services', 'orchestrator', 'mcp-patient', 'mcp-provider', 'mcp-prescriber', 'mcp-drug', 'mcp-eligibility', 'mcp-prior-auth', 'mcp-pharmacy', 'gateway'];

const initialLogs = [
  { time: '09:41:22', lvl: 'INFO',  svc: 'eligibility',    msg: 'check payer=aetna status=covered duration_ms=142 order_id=RX-00481', highlight: null },
  { time: '09:41:21', lvl: 'INFO',  svc: 'mcp-drug',       msg: 'lookup_drug ndc=00074-9374-02 cache=miss rxcui=2056907 ms=31', highlight: null },
  { time: '09:41:20', lvl: 'ERROR', svc: 'mcp-drug',       msg: 'interaction severity=MAJOR drug_a=warfarin drug_b=atorvastatin order_id=RX-00484', highlight: 'error' },
  { time: '09:41:19', lvl: 'INFO',  svc: 'orchestrator',   msg: 'langgraph fan_out order_id=RX-00486 nodes=[patient,provider,drug,sig] parallel=true', highlight: null },
  { time: '09:41:18', lvl: 'WARN',  svc: 'eligibility',    msg: 'pbm_slow payer=express_scripts duration_ms=1820 threshold=800 retry=1', highlight: 'warn' },
  { time: '09:41:17', lvl: 'INFO',  svc: 'mcp-pharmacy',   msg: 'route_prescription order_id=RX-00482 pharmacy=CVS#4821 in_network=true ms=210', highlight: null },
  { time: '09:41:16', lvl: 'INFO',  svc: 'mcp-prior-auth', msg: 'submit_pa order_id=RX-00483 pa_id=29481 payer=aetna status=submitted', highlight: null },
  { time: '09:41:15', lvl: 'INFO',  svc: 'mcp-patient',    msg: 'patient_lookup patient_id_hash=8f2a91 found=true duration_ms=22 audit=logged', highlight: null },
  { time: '09:41:14', lvl: 'INFO',  svc: 'mcp-provider',   msg: 'provider_validate npi=1234567890 oig_clear=true affils=2 supervision=false ms=95', highlight: null },
  { time: '09:41:13', lvl: 'INFO',  svc: 'mcp-prescriber', msg: 'validate_dea dea=AB1234563 state=GA active=true schedule=[II,III,IV,V] ms=211', highlight: null },
  { time: '09:41:12', lvl: 'INFO',  svc: 'gateway',        msg: 'POST /api/erx status=202 duration_ms=4 ip=10.0.0.12 order_id=RX-00483', highlight: null },
];

const newLogPool = [
  { lvl: 'INFO',  svc: 'mcp-patient',    msg: 'patient_lookup found=true duration_ms=19 audit=logged' },
  { lvl: 'INFO',  svc: 'orchestrator',   msg: 'langgraph node=eligibility started parallel=false' },
  { lvl: 'WARN',  svc: 'eligibility',    msg: 'pbm_latency_high payer=united duration_ms=1340 threshold=800' },
  { lvl: 'INFO',  svc: 'mcp-drug',       msg: 'lookup_drug cache=hit ms=2' },
  { lvl: 'INFO',  svc: 'mcp-pharmacy',   msg: 'route selected pharmacy=Walgreens#8812 in_network=true ms=188' },
];

const lvlColors = { INFO: '#1974D2', WARN: '#F59E0B', ERROR: '#E53935' };

function LogViewer() {
  const [logs, setLogs] = React.useState(initialLogs);
  const [levelFilter, setLevelFilter] = React.useState('ALL');
  const [svcFilter, setSvcFilter] = React.useState('All Services');
  const [search, setSearch] = React.useState('');

  React.useEffect(() => {
    const iv = setInterval(() => {
      const template = newLogPool[Math.floor(Math.random() * newLogPool.length)];
      const now = new Date();
      const t = now.toTimeString().slice(0, 8);
      setLogs(prev => [{
        time: t,
        lvl: template.lvl,
        svc: template.svc,
        msg: template.msg,
        highlight: template.lvl === 'WARN' ? 'warn' : template.lvl === 'ERROR' ? 'error' : null,
        fresh: true,
      }, ...prev].slice(0, 20));
    }, 4000);
    return () => clearInterval(iv);
  }, []);

  const filtered = logs.filter(l => {
    if (levelFilter !== 'ALL' && l.lvl !== levelFilter) return false;
    if (svcFilter !== 'All Services' && l.svc !== svcFilter) return false;
    if (search && !l.msg.includes(search) && !l.svc.includes(search)) return false;
    return true;
  });

  const selStyle = { background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#8B95B5', padding: '5px 9px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', cursor: 'pointer', outline: 'none' };

  return (
    <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
      {/* Header */}
      <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>structlog Viewer — MongoDB app_logs</span>
        <span style={{ background: 'rgba(255,255,255,.05)', color: '#505878', border: '1px solid rgba(255,255,255,.07)', fontSize: 9, fontWeight: 700, padding: '2px 7px', borderRadius: 10 }}>30-day TTL</span>
        <span style={{ fontSize: 10, color: '#505878' }}>Auto-refresh 5s via HTMX</span>
      </div>

      {/* Filter bar */}
      <div style={{ display: 'flex', gap: 8, padding: '10px 14px', borderBottom: '1px solid rgba(255,255,255,.07)', alignItems: 'center', flexWrap: 'wrap' }}>
        <select style={selStyle} value={levelFilter} onChange={e => setLevelFilter(e.target.value)}>
          {LOG_LEVELS.map(l => <option key={l}>{l}</option>)}
        </select>
        <select style={selStyle} value={svcFilter} onChange={e => setSvcFilter(e.target.value)}>
          {LOG_SERVICES.map(s => <option key={s}>{s}</option>)}
        </select>
        <select style={selStyle}><option>Last 1 hour</option><option>Last 6 hours</option><option>Last 24 hours</option></select>
        <input value={search} onChange={e => setSearch(e.target.value)}
          placeholder="Search message, order_id, patient_id_hash…"
          style={{ background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#F1F3FA', padding: '5px 11px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', outline: 'none', flex: 1, minWidth: 140 }} />
        <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: '#202840', color: '#8B95B5', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>Refresh</button>
      </div>

      {/* Log feed */}
      <div style={{ maxHeight: 380, overflowY: 'auto', padding: '6px 8px', fontFamily: "'JetBrains Mono', monospace", fontSize: 10 }}>
        {filtered.map((log, i) => (
          <div key={i} style={{
            display: 'flex', gap: 8, padding: '3px 5px', borderRadius: 4,
            marginBottom: 1, alignItems: 'flex-start', cursor: 'default',
            background: log.highlight === 'error' ? 'rgba(229,57,53,.05)' : log.highlight === 'warn' ? 'rgba(245,158,11,.04)' : 'transparent',
            animation: log.fresh ? 'erx-slidein .22s ease' : 'none',
          }}
          onMouseEnter={e => e.currentTarget.style.background = '#202840'}
          onMouseLeave={e => e.currentTarget.style.background = log.highlight === 'error' ? 'rgba(229,57,53,.05)' : log.highlight === 'warn' ? 'rgba(245,158,11,.04)' : 'transparent'}
          >
            <span style={{ color: '#505878', flexShrink: 0, width: 58 }}>{log.time}</span>
            <span style={{ flexShrink: 0, fontWeight: 700, width: 44, color: lvlColors[log.lvl] || '#505878' }}>{log.lvl}</span>
            <span style={{ color: '#007B8A', flexShrink: 0, width: 110, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{log.svc}</span>
            <span style={{ color: '#8B95B5', flex: 1 }}>{log.msg}</span>
          </div>
        ))}
      </div>

      {/* Footer */}
      <div style={{ padding: '7px 14px', borderTop: '1px solid rgba(255,255,255,.07)', display: 'flex', gap: 14, fontSize: 10, color: '#505878' }}>
        <span>Showing {filtered.length} of <strong style={{ color: '#8B95B5' }}>14,831</strong> entries</span>
        <span>·</span><span style={{ color: '#00A86B' }}>12,940 INFO</span>
        <span>·</span><span style={{ color: '#F59E0B' }}>1,720 WARN</span>
        <span>·</span><span style={{ color: '#E53935' }}>171 ERROR</span>
      </div>
    </div>
  );
}

Object.assign(window, { LogViewer });
