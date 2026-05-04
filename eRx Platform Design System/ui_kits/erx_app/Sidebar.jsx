// Sidebar.jsx — eRx Platform navigation sidebar
// 232px fixed-width, dark surface, sectioned nav with badges

// Lucide icon renderer — uses the globally loaded lucide UMD build
function LucideIcon({ name, size = 14, color = 'currentColor', strokeWidth = 1.75 }) {
  const ref = React.useRef(null);
  React.useEffect(() => {
    if (ref.current && window.lucide) {
      ref.current.innerHTML = '';
      const svgStr = window.lucide.icons[name];
      if (!svgStr) return;
      // lucide UMD exposes createIcons; we'll render inline via createElement
      const [tag, attrs, children] = svgStr;
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('width', size);
      svg.setAttribute('height', size);
      svg.setAttribute('viewBox', '0 0 24 24');
      svg.setAttribute('fill', 'none');
      svg.setAttribute('stroke', color);
      svg.setAttribute('stroke-width', strokeWidth);
      svg.setAttribute('stroke-linecap', 'round');
      svg.setAttribute('stroke-linejoin', 'round');
      (children || []).forEach(([childTag, childAttrs]) => {
        const el = document.createElementNS('http://www.w3.org/2000/svg', childTag);
        Object.entries(childAttrs || {}).forEach(([k, v]) => el.setAttribute(k, v));
        svg.appendChild(el);
      });
      ref.current.appendChild(svg);
    }
  }, [name, size, color, strokeWidth]);
  return <span ref={ref} style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: size, height: size, flexShrink: 0 }} />;
}

const SidebarData = {
  main: [
    { id: 'dashboard',  icon: 'layout-dashboard',  label: 'Dashboard',         badge: '12',  badgeColor: 'orange' },
    { id: 'orders',     icon: 'clipboard-list',     label: 'Orders',            badge: null },
    { id: 'agents',     icon: 'cpu',                label: 'Agent Monitor',     badge: null },
    { id: 'logs',       icon: 'scroll-text',        label: 'Log Viewer',        badge: null },
  ],
  domains: [
    { id: 'patient',    icon: 'user',               label: 'Patient',           badge: null },
    { id: 'provider',   icon: 'stethoscope',        label: 'Provider',          badge: null },
    { id: 'prescriber', icon: 'shield-check',       label: 'Prescriber',        badge: null },
    { id: 'orders2',    icon: 'file-text',          label: 'Order Detail',      badge: null },
    { id: 'drug',       icon: 'pill',               label: 'Drug & Interactions', badge: '3', badgeColor: 'red' },
    { id: 'sig',        icon: 'pencil-line',        label: 'Sig Parser',        badge: null },
    { id: 'pharmacy',   icon: 'building-2',         label: 'Pharmacy',          badge: null },
    { id: 'eligibility',icon: 'badge-check',        label: 'Eligibility',       badge: null },
    { id: 'priorauth',  icon: 'clock-alert',        label: 'Prior Auth',        badge: '47', badgeColor: 'amber' },
  ],
};

function NavBadge({ count, color }) {
  if (!count) return null;
  const styles = {
    orange: { background: '#FF612B' },
    red:    { background: '#E53935' },
    amber:  { background: '#F59E0B', color: '#1a1a1a' },
  };
  return (
    <span style={{
      ...styles[color] || styles.orange,
      color: styles[color]?.color || '#fff',
      fontSize: 9, fontWeight: 700,
      padding: '1px 5px', borderRadius: 10,
      lineHeight: 1.4,
    }}>{count}</span>
  );
}

function NavItem({ item, active, onClick }) {
  return (
    <button onClick={() => onClick(item.id)} style={{
      display: 'flex', alignItems: 'center', gap: 9,
      padding: '7px 10px', margin: '1px 6px',
      borderRadius: 4, cursor: 'pointer',
      color: active ? '#FF612B' : '#8B95B5',
      background: active ? '#26304D' : 'transparent',
      border: 'none', width: 'calc(100% - 12px)', textAlign: 'left',
      fontFamily: "'Inter', system-ui, sans-serif", fontSize: 12,
      fontWeight: 500, transition: 'all .16s cubic-bezier(.4,0,.2,1)',
    }}
    onMouseEnter={e => { if (!active) { e.currentTarget.style.background = '#202840'; e.currentTarget.style.color = '#F1F3FA'; }}}
    onMouseLeave={e => { if (!active) { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = '#8B95B5'; }}}
    >
      <LucideIcon name={item.icon} size={15} color={active ? '#FF612B' : 'currentColor'} />
      <span style={{ flex: 1 }}>{item.label}</span>
      {item.badge && <NavBadge count={item.badge} color={item.badgeColor} />}
    </button>
  );
}

function SectionLabel({ children }) {
  return (
    <div style={{
      padding: '0 12px 5px', fontSize: 9, fontWeight: 700,
      letterSpacing: '.08em', textTransform: 'uppercase', color: '#2E3452',
    }}>{children}</div>
  );
}

function Sidebar({ activePage, onNavigate }) {
  return (
    <nav style={{
      width: 232, minWidth: 232,
      background: '#141826',
      borderRight: '1px solid rgba(255,255,255,.07)',
      display: 'flex', flexDirection: 'column',
      overflowY: 'auto', overflowX: 'hidden',
      height: '100vh',
    }}>
      {/* Brand */}
      <div style={{
        padding: '16px 14px 14px',
        borderBottom: '1px solid rgba(255,255,255,.07)',
        display: 'flex', alignItems: 'center', gap: 10,
      }}>
        <div style={{
          width: 30, height: 30, borderRadius: 7,
          background: '#FF612B',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          flexShrink: 0,
        }}>
          <LucideIcon name="activity" size={16} color="#fff" strokeWidth={2.5} />
        </div>
        <div>
          <div style={{ fontSize: 13, fontWeight: 700, color: '#F1F3FA' }}>eRx Platform</div>
          <div style={{ fontSize: 9, color: '#505878', marginTop: 1 }}>MCP · LangGraph · MongoDB</div>
        </div>
      </div>

      {/* Main section */}
      <div style={{ padding: '10px 0 2px' }}>
        <SectionLabel>Main</SectionLabel>
        {SidebarData.main.map(item => (
          <NavItem key={item.id} item={item} active={activePage === item.id} onClick={onNavigate} />
        ))}
      </div>

      {/* Domains section */}
      <div style={{ padding: '10px 0 2px' }}>
        <SectionLabel>Domains</SectionLabel>
        {SidebarData.domains.map(item => (
          <NavItem key={item.id} item={item} active={activePage === item.id} onClick={onNavigate} />
        ))}
      </div>

      {/* Footer */}
      <div style={{ marginTop: 'auto', padding: '10px 6px 10px', borderTop: '1px solid rgba(255,255,255,.07)' }}>
        <button style={{
          display: 'flex', alignItems: 'center', gap: 9,
          padding: '7px 10px', margin: '1px 6px', borderRadius: 4,
          color: '#505878', background: 'none', border: 'none',
          width: 'calc(100% - 12px)', cursor: 'pointer',
          fontFamily: "'Inter', system-ui, sans-serif", fontSize: 12, fontWeight: 500,
        }}>
          <LucideIcon name="settings" size={15} color="currentColor" />
          <span>Settings</span>
        </button>
        <div style={{ padding: '8px 10px', fontSize: 9, color: '#2E3452', display: 'flex', gap: 4, alignItems: 'center', flexWrap: 'wrap' }}>
          <span>Orchestrator</span>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#00A86B', boxShadow: '0 0 4px #00A86B', display: 'inline-block' }}></span>
          <span>Online · MongoDB</span>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#00A86B', boxShadow: '0 0 4px #00A86B', display: 'inline-block' }}></span>
          <span>Connected</span>
        </div>
      </div>
    </nav>
  );
}

Object.assign(window, { Sidebar, LucideIcon });
