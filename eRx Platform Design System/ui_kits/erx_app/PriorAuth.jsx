// PriorAuth.jsx — Prior Auth Kanban tracker screen

const paColumns = [
  {
    id: 'submitted', label: 'Submitted', count: 12,
    style: { borderColor: 'rgba(25,116,210,.3)', color: '#60a5fa', background: 'rgba(25,116,210,.12)' },
    cards: [
      { drug: 'Humira 40mg',    patient: 'Aisha T.',  payer: 'Aetna · Express Scripts',  meta: { badge: 'info', label: '2h ago' }, paId: 'PA#29481', clickable: true },
      { drug: 'Keytruda 200mg', patient: 'Marcus W.', payer: 'UnitedHealth · OptumRx',   meta: { badge: 'info', label: '4h ago' } },
      { drug: 'Dupixent 300mg', patient: 'Lisa P.',   payer: 'BCBS · Caremark',          meta: { badge: 'info', label: '6h ago' } },
    ],
  },
  {
    id: 'pending', label: 'Pending Info', count: 18,
    style: { borderColor: 'rgba(245,158,11,.3)', color: '#fbbf24', background: 'rgba(245,158,11,.12)' },
    cards: [
      { drug: 'Enbrel 50mg', patient: 'Robert C.', payer: 'UHC · OptumRx',  meta: { badge: 'warning', label: '⏱ 24h' }, note: 'Step therapy docs needed', borderWarn: false },
      { drug: 'Ozempic 1mg', patient: 'James K.',  payer: 'Cigna · ESI',     meta: { badge: 'error',   label: '⏱ 70h' }, borderWarn: true },
    ],
  },
  {
    id: 'approved', label: 'Approved', count: 11,
    style: { borderColor: 'rgba(0,168,107,.3)', color: '#2ecc71', background: 'rgba(0,168,107,.12)' },
    cards: [
      { drug: 'Keytruda 200mg', patient: 'Maria L.',  payer: 'BCBS · Caremark', meta: { badge: 'success', label: '✓ Auto-approved' } },
      { drug: 'Stelara 45mg',   patient: 'Daniel R.', payer: 'Aetna',            meta: { badge: 'success', label: '✓ 180 days' } },
    ],
  },
  {
    id: 'denied', label: 'Denied / Appeal', count: 6,
    style: { borderColor: 'rgba(229,57,53,.3)', color: '#f87171', background: 'rgba(229,57,53,.12)' },
    cards: [
      { drug: 'Ozempic 2mg', patient: 'Sandra K.', payer: 'UHC',   appealActions: true, borderWarn: true },
      { drug: 'Humira 40mg', patient: 'Paul M.',   payer: 'Cigna',  meta: { badge: 'orange', label: 'P2P Scheduled' }, borderWarn: true },
    ],
  },
];

const badgeStyles = {
  success: { background: 'rgba(0,168,107,.12)', color: '#2ecc71', border: '1px solid rgba(0,168,107,.25)' },
  warning: { background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '1px solid rgba(245,158,11,.25)' },
  error:   { background: 'rgba(229,57,53,.12)',  color: '#f87171', border: '1px solid rgba(229,57,53,.25)' },
  info:    { background: 'rgba(25,116,210,.12)', color: '#60a5fa', border: '1px solid rgba(25,116,210,.25)' },
  orange:  { background: 'rgba(255,97,43,.12)', color: '#FF612B', border: '1px solid rgba(255,97,43,.25)' },
};

function KbBadge({ variant, label }) {
  return <span style={{ display: 'inline-flex', alignItems: 'center', padding: '2px 6px', borderRadius: 10, fontSize: 8, fontWeight: 700, ...badgeStyles[variant] }}>{label}</span>;
}

function KbCard({ card, onSelect }) {
  return (
    <div onClick={() => card.clickable && onSelect(card)}
      style={{
        background: '#141826', borderRadius: 8, padding: '10px', cursor: 'pointer',
        border: `1px solid ${card.borderWarn ? 'rgba(229,57,53,.3)' : 'rgba(255,255,255,.07)'}`,
        transition: 'all .16s cubic-bezier(.4,0,.2,1)',
      }}
      onMouseEnter={e => { e.currentTarget.style.background = '#202840'; e.currentTarget.style.borderColor = 'rgba(255,255,255,.12)'; }}
      onMouseLeave={e => { e.currentTarget.style.background = '#141826'; e.currentTarget.style.borderColor = card.borderWarn ? 'rgba(229,57,53,.3)' : 'rgba(255,255,255,.07)'; }}
    >
      <div style={{ fontSize: 11, fontWeight: 700, color: '#F1F3FA' }}>{card.drug}</div>
      <div style={{ fontSize: 10, color: '#8B95B5', marginTop: 2 }}>{card.patient}</div>
      <div style={{ fontSize: 9, color: '#505878' }}>{card.payer}</div>
      {card.note && <div style={{ fontSize: 9, color: '#505878', marginTop: 4 }}>{card.note}</div>}
      <div style={{ display: 'flex', gap: 6, marginTop: 6, alignItems: 'center', flexWrap: 'wrap' }}>
        {card.meta && <KbBadge variant={card.meta.badge} label={card.meta.label} />}
        {card.paId && <span style={{ fontFamily: 'monospace', fontSize: 8, background: 'rgba(0,123,138,.12)', color: '#007B8A', padding: '1px 5px', borderRadius: 3, border: '1px solid rgba(0,123,138,.3)', fontWeight: 700 }}>{card.paId}</span>}
        {card.appealActions && <>
          <button style={{ padding: '2px 6px', fontSize: 8, fontWeight: 600, borderRadius: 4, background: 'rgba(229,57,53,.12)', color: '#E53935', border: '1px solid rgba(229,57,53,.3)', cursor: 'pointer', fontFamily: 'inherit' }}>Appeal</button>
          <button style={{ padding: '2px 6px', fontSize: 8, fontWeight: 600, borderRadius: 4, background: 'transparent', color: '#1974D2', border: '1px solid rgba(25,116,210,.4)', cursor: 'pointer', fontFamily: 'inherit' }}>P2P</button>
        </>}
      </div>
    </div>
  );
}

function PriorAuth({ onNavigate }) {
  const [selectedPA, setSelectedPA] = React.useState(null);

  return (
    <div style={{ background: '#1A2035', border: '1px solid rgba(255,255,255,.07)', borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)', overflow: 'hidden' }}>
      {/* Header */}
      <div style={{ padding: '11px 15px', borderBottom: '1px solid rgba(255,255,255,.07)', display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>Prior Auth Tracker</span>
        <span style={{ display: 'inline-flex', alignItems: 'center', padding: '2px 7px', borderRadius: 10, fontSize: 9.5, fontWeight: 700, background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '1px solid rgba(245,158,11,.25)' }}>47 Active</span>
        <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: '#202840', color: '#8B95B5', border: 'none', cursor: 'pointer', fontFamily: 'inherit', marginLeft: 4 }}>Export</button>
        <button style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: '#FF612B', color: '#fff', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>+ New PA</button>
      </div>

      {/* Kanban */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 10, padding: 12 }}>
        {paColumns.map(col => (
          <div key={col.id} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', padding: '6px 10px', borderRadius: 4, border: '1px solid', ...col.style }}>
              {col.label} ({col.count})
            </div>
            {col.cards.map((card, i) => (
              <KbCard key={i} card={card} onSelect={setSelectedPA} />
            ))}
          </div>
        ))}
      </div>

      {/* PA detail inline */}
      {selectedPA && (
        <div style={{ borderTop: '1px solid rgba(255,255,255,.07)', padding: 14, background: '#141826' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: '#F1F3FA', flex: 1 }}>PA#29481 — {selectedPA.drug} · {selectedPA.patient} · Aetna</div>
            <span style={{ display: 'inline-flex', padding: '2px 7px', borderRadius: 10, fontSize: 9.5, fontWeight: 700, background: 'rgba(25,116,210,.12)', color: '#60a5fa', border: '1px solid rgba(25,116,210,.25)' }}>Submitted</span>
            <button onClick={() => setSelectedPA(null)} style={{ padding: '4px 9px', fontSize: 10, fontWeight: 600, borderRadius: 4, background: '#202840', color: '#8B95B5', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>Close</button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: '12px 16px' }}>
            {[
              ['Criteria', 'Biologic — Tier 5 PA required per Aetna formulary'],
              ['Step Therapy', 'MTX × 6 months (failure documented)'],
              ['Auto-Approval', <span style={{ color: '#E53935' }}>Not eligible — Tier 5 biologic</span>],
              ['Submitted', '2026-04-30 09:41 via CoverMyMeds'],
              ['Expected Decision', '72 business hours'],
              ['Payer Reference', <span style={{ fontFamily: 'monospace', fontSize: 10 }}>ATN-2026-884211</span>],
            ].map(([k, v], i) => (
              <div key={i}>
                <div style={{ fontSize: 9.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', color: '#505878', marginBottom: 3 }}>{k}</div>
                <div style={{ fontSize: 11, color: '#F1F3FA' }}>{v}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

Object.assign(window, { PriorAuth });
