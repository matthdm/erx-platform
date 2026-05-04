// OrdersTable.jsx — Full orders list with filter bar

const allOrders = [
  { id: 'RX-00483', patient: 'Aisha T.',  drug: 'Humira 40mg',        prescriber: 'Dr. Shah',  agent: 'prior-auth',  status: 'PA Required',    sv: 'warning', time: '09:41:16' },
  { id: 'RX-00484', patient: 'Robert C.', drug: 'Atorvastatin 20mg',  prescriber: 'Dr. Lee',   agent: 'drug',        status: 'Interaction ⚠',  sv: 'error',   time: '09:41:20' },
  { id: 'RX-00481', patient: 'Sarah M.',  drug: 'Lisinopril 10mg',    prescriber: 'Dr. Shah',  agent: 'eligibility', status: 'Verifying',       sv: 'info',    time: '09:41:22' },
  { id: 'RX-00482', patient: 'James K.',  drug: 'Metformin 500mg',    prescriber: 'Dr. Patel', agent: 'pharmacy',    status: 'Routing',         sv: 'success', time: '09:41:17' },
  { id: 'RX-00485', patient: 'Maria L.',  drug: 'Sertraline 50mg',    prescriber: 'Dr. Shah',  agent: 'dispensed',   status: 'Dispensed ✓',    sv: 'success', time: '09:38:55' },
  { id: 'RX-00480', patient: 'Paul M.',   drug: 'Amoxicillin 500mg',  prescriber: 'Dr. Kim',   agent: 'dispensed',   status: 'Dispensed ✓',    sv: 'success', time: '09:31:01' },
  { id: 'RX-00479', patient: 'Linda W.',  drug: 'Adalimumab 40mg',    prescriber: 'Dr. Shah',  agent: 'pharmacy',    status: 'In Fill',         sv: 'info',    time: '09:12:44' },
];

const badgeStylesOrders = {
  success: { background: 'rgba(0,168,107,.12)', color: '#2ecc71', border: '1px solid rgba(0,168,107,.25)' },
  warning: { background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '1px solid rgba(245,158,11,.25)' },
  error:   { background: 'rgba(229,57,53,.12)',  color: '#f87171', border: '1px solid rgba(229,57,53,.25)' },
  info:    { background: 'rgba(25,116,210,.12)', color: '#60a5fa', border: '1px solid rgba(25,116,210,.25)' },
};

function OrdersTable({ onNavigate }) {
  const [statusFilter, setStatusFilter] = React.useState('All Status');
  const [agentFilter, setAgentFilter] = React.useState('All Agents');
  const [search, setSearch] = React.useState('');

  const filtered = allOrders.filter(o => {
    if (statusFilter !== 'All Status' && !o.status.toLowerCase().includes(statusFilter.toLowerCase())) return false;
    if (agentFilter !== 'All Agents' && o.agent !== agentFilter.toLowerCase()) return false;
    if (search && !o.id.includes(search) && !o.patient.toLowerCase().includes(search.toLowerCase()) && !o.drug.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  const selStyle = { background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#8B95B5', padding: '5px 9px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', cursor: 'pointer', outline: 'none' };

  return (
    <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
      <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>All Orders</span>
        <span style={{ background: 'rgba(255,255,255,.05)', color: '#505878', border: '1px solid rgba(255,255,255,.07)', fontSize: 9.5, fontWeight: 700, padding: '2px 7px', borderRadius: 10 }}>342 Active</span>
        <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: '#FF612B', color: '#fff', border: 'none', cursor: 'pointer', fontFamily: 'inherit', marginLeft: 4 }}>+ New eRx</button>
      </div>
      <div style={{ display: 'flex', gap: 8, padding: '10px 14px', borderBottom: '1px solid rgba(255,255,255,.07)', flexWrap: 'wrap', alignItems: 'center' }}>
        <select style={selStyle} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          {['All Status','PA Required','Verifying','Routing','Dispensed ✓','In Fill','Interaction ⚠'].map(s => <option key={s}>{s}</option>)}
        </select>
        <select style={selStyle} value={agentFilter} onChange={e => setAgentFilter(e.target.value)}>
          {['All Agents','patient','drug','eligibility','prior-auth','pharmacy','dispensed'].map(s => <option key={s}>{s}</option>)}
        </select>
        <select style={selStyle}><option>Today</option><option>Last 7 days</option><option>Last 30 days</option></select>
        <input value={search} onChange={e => setSearch(e.target.value)}
          placeholder="Search order ID, patient, drug…"
          style={{ background: '#141826', border: '1px solid rgba(255,255,255,.07)', color: '#F1F3FA', padding: '5px 11px', borderRadius: 4, fontSize: 11, fontFamily: 'inherit', outline: 'none', flex: 1 }} />
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr style={{ background: '#141826' }}>
            {['Order ID','Patient','Drug','Prescriber','Current Agent','Status','Updated'].map(h => (
              <th key={h} style={{ padding: '8px 11px', textAlign: 'left', fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.05em', color: '#505878', borderBottom: '1px solid rgba(255,255,255,.07)' }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {filtered.map(o => (
            <tr key={o.id} onClick={() => onNavigate('orders2')}
              style={{ cursor: 'pointer', transition: 'all .16s' }}
              onMouseEnter={e => { e.currentTarget.style.background = '#202840'; Array.from(e.currentTarget.cells).forEach(c => c.style.color = '#F1F3FA'); }}
              onMouseLeave={e => { e.currentTarget.style.background = 'transparent'; Array.from(e.currentTarget.cells).forEach(c => c.style.color = '#8B95B5'); }}
            >
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#505878', borderBottom: '1px solid rgba(255,255,255,.04)', fontFamily: 'monospace' }}>{o.id}</td>
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>{o.patient}</td>
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>{o.drug}</td>
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>{o.prescriber}</td>
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>
                <span style={{ fontFamily: 'monospace', fontSize: 9, background: 'rgba(0,123,138,.12)', color: '#007B8A', padding: '1px 6px', borderRadius: 3, border: '1px solid rgba(0,123,138,.3)', fontWeight: 700 }}>{o.agent}</span>
              </td>
              <td style={{ padding: '9px 11px', fontSize: 11, color: '#8B95B5', borderBottom: '1px solid rgba(255,255,255,.04)' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', padding: '2px 7px', borderRadius: 10, fontSize: 9.5, fontWeight: 700, ...badgeStylesOrders[o.sv] }}>{o.status}</span>
              </td>
              <td style={{ padding: '9px 11px', fontSize: 10, color: '#505878', borderBottom: '1px solid rgba(255,255,255,.04)', fontFamily: 'monospace' }}>{o.time}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

Object.assign(window, { OrdersTable });
