// DomainViews.jsx — All 7 domain screens: Patient, Provider, Prescriber, Drug, Sig, Pharmacy, Eligibility

// ── Shared primitives ────────────────────────────────────────────────────────

function DsBadge({ children, v = 'neutral' }) {
  const variants = {
    success: { background: 'rgba(0,168,107,.12)', color: '#2ecc71', border: '1px solid rgba(0,168,107,.25)' },
    warning: { background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '1px solid rgba(245,158,11,.25)' },
    error:   { background: 'rgba(229,57,53,.12)',  color: '#f87171', border: '1px solid rgba(229,57,53,.25)' },
    info:    { background: 'rgba(25,116,210,.12)', color: '#60a5fa', border: '1px solid rgba(25,116,210,.25)' },
    neutral: { background: 'rgba(255,255,255,.05)', color: '#505878', border: '1px solid rgba(255,255,255,.07)' },
    orange:  { background: 'rgba(255,97,43,.12)', color: '#FF612B', border: '1px solid rgba(255,97,43,.25)' },
    teal:    { background: 'rgba(0,123,138,.12)', color: '#007B8A', border: '1px solid rgba(0,123,138,.25)' },
  };
  return <span style={{ display:'inline-flex',alignItems:'center',padding:'2px 7px',borderRadius:10,fontSize:9.5,fontWeight:700,...variants[v] }}>{children}</span>;
}

function DsMcp({ children }) {
  return <span style={{ fontFamily:"'JetBrains Mono',monospace",fontSize:9,fontWeight:700,background:'rgba(0,123,138,.12)',color:'#007B8A',padding:'1px 6px',borderRadius:3,border:'1px solid rgba(0,123,138,.3)',letterSpacing:'.02em',display:'inline-block' }}>{children}</span>;
}

function DsPanel({ children, style }) {
  return <div style={{ background:'#1A2035',border:'1px solid rgba(255,255,255,.07)',borderRadius:12,boxShadow:'0 1px 3px rgba(0,0,0,.5),0 4px 20px rgba(0,0,0,.3)',overflow:'hidden',...style }}>{children}</div>;
}

function DsPh({ title, right }) {
  return (
    <div style={{ padding:'11px 15px',borderBottom:'1px solid rgba(255,255,255,.07)',display:'flex',alignItems:'center',gap:8 }}>
      <span style={{ fontSize:12,fontWeight:700,color:'#F1F3FA',flex:1 }}>{title}</span>
      {right}
    </div>
  );
}

function DsField({ label, value, mono }) {
  return (
    <div>
      <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:3 }}>{label}</div>
      <div style={{ fontSize:11,color:'#F1F3FA',fontFamily:mono?"'JetBrains Mono',monospace":'inherit' }}>{value}</div>
    </div>
  );
}

function DsGrid({ cols=2, children, gap='10px 16px' }) {
  return <div style={{ display:'grid',gridTemplateColumns:`repeat(${cols},1fr)`,gap }}>{children}</div>;
}

function DsCheckRow({ label, detail, ok=true }) {
  return (
    <div style={{ display:'flex',alignItems:'center',gap:10,padding:'8px 10px',background:ok?'rgba(0,168,107,.12)':'rgba(229,57,53,.12)',border:`1px solid ${ok?'rgba(0,168,107,.25)':'rgba(229,57,53,.25)'}`,borderRadius:4,marginBottom:6 }}>
      <span style={{ color:ok?'#00A86B':'#E53935',fontSize:14,flexShrink:0 }}>{ok?'✓':'✗'}</span>
      <div>
        <div style={{ fontSize:11,fontWeight:700,color:'#F1F3FA' }}>{label}</div>
        {detail && <div style={{ fontSize:10,color:'#8B95B5',marginTop:2 }}>{detail}</div>}
      </div>
    </div>
  );
}

const fiStyle = { background:'#141826',border:'1px solid rgba(255,255,255,.07)',color:'#F1F3FA',padding:'7px 10px',borderRadius:4,fontSize:11,fontFamily:'inherit',outline:'none',width:'100%' };
const selStyle = { background:'#141826',border:'1px solid rgba(255,255,255,.07)',color:'#8B95B5',padding:'5px 9px',borderRadius:4,fontSize:11,fontFamily:'inherit',cursor:'pointer',outline:'none' };
const btnSm = (extra={}) => ({ padding:'4px 9px',fontSize:10,fontWeight:600,borderRadius:4,border:'none',cursor:'pointer',fontFamily:'inherit',transition:'all .16s',...extra });

// ── PATIENT ──────────────────────────────────────────────────────────────────
function PatientDomain({ onNavigate }) {
  const [selected, setSelected] = React.useState(0);
  const patients = [
    { name:'Smith, Sarah A.', dob:'1982-04-12', mbi:'1EG4-TE5-MK72', status:'Active',   allergy:'Pen (1)',  sv:'error',   sel:true  },
    { name:'Smith, Sarah B.', dob:'1982-04-12', mbi:'2AB1-CD3-NP91', status:'Active',   allergy:'None',     sv:'neutral'          },
    { name:'Smith, James R.', dob:'1975-11-03', mbi:'3XZ9-FG2-QR44', status:'Inactive', allergy:'NSAID (2)',sv:'warning'          },
  ];
  const pat = patients[selected];
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Patient Search" right={<DsMcp>patient › patient_search</DsMcp>} />
        <div style={{ display:'flex',gap:8,padding:'10px 14px',borderBottom:'1px solid rgba(255,255,255,.07)',alignItems:'center' }}>
          <input defaultValue="Smith" style={{ ...fiStyle,flex:1 }} />
          <button style={{ ...btnSm({ background:'#FF612B',color:'#fff',marginLeft:4 }) }}>Search</button>
        </div>
        <table style={{ width:'100%',borderCollapse:'collapse' }}>
          <thead><tr style={{ background:'#141826' }}>
            {['Name','DOB','MBI','Status','Allergies'].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
          </tr></thead>
          <tbody>
            {patients.map((p,i)=>(
              <tr key={i} onClick={()=>setSelected(i)} style={{ cursor:'pointer',background:selected===i?'#26304D':'transparent',transition:'all .16s' }}
                onMouseEnter={e=>{ if(selected!==i) e.currentTarget.style.background='#202840'; }}
                onMouseLeave={e=>{ if(selected!==i) e.currentTarget.style.background='transparent'; }}>
                <td style={{ padding:'9px 11px',fontSize:11,color:'#F1F3FA',borderBottom:'1px solid rgba(255,255,255,.04)' }}>{p.name}</td>
                <td style={{ padding:'9px 11px',fontSize:11,color:'#505878',borderBottom:'1px solid rgba(255,255,255,.04)',fontFamily:'monospace' }}>{p.dob}</td>
                <td style={{ padding:'9px 11px',fontSize:11,color:'#505878',borderBottom:'1px solid rgba(255,255,255,.04)',fontFamily:'monospace' }}>{p.mbi}</td>
                <td style={{ padding:'9px 11px',fontSize:11,borderBottom:'1px solid rgba(255,255,255,.04)' }}><DsBadge v={p.status==='Active'?'success':'neutral'}>{p.status}</DsBadge></td>
                <td style={{ padding:'9px 11px',fontSize:11,borderBottom:'1px solid rgba(255,255,255,.04)' }}><DsBadge v={p.sv}>{p.allergy}</DsBadge></td>
              </tr>
            ))}
          </tbody>
        </table>
      </DsPanel>

      <DsPanel>
        <DsPh title={`${pat.name} — Patient Detail`} right={<DsBadge v={pat.status==='Active'?'success':'neutral'}>{pat.status}</DsBadge>} />
        <div style={{ padding:'12px 15px',borderBottom:'1px solid rgba(255,255,255,.07)' }}>
          <DsGrid cols={2}>
            <DsField label="MBI" value={pat.mbi} mono />
            <DsField label="DOB / Gender" value={`${pat.dob} · F`} />
            <DsField label="Insurance" value="BlueCross PPO" />
            <DsField label="Member ID" value="BCB-88412" mono />
            <DsField label="Address" value="123 Main St, Atlanta GA 30301" />
            <DsField label="Phone" value="••• ••• 4821 (encrypted)" />
          </DsGrid>
        </div>
        <div style={{ padding:'12px 15px',borderBottom:'1px solid rgba(255,255,255,.07)' }}>
          <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:8,display:'flex',alignItems:'center',gap:6 }}>
            Allergies <DsBadge v="error">1 Severe</DsBadge>
          </div>
          <div style={{ background:'rgba(229,57,53,.12)',border:'1px solid rgba(229,57,53,.3)',borderRadius:8,padding:'10px 12px' }}>
            <div style={{ fontSize:11,fontWeight:700,color:'#E53935' }}>⚠ Penicillin — Severe (Anaphylaxis)</div>
            <div style={{ fontSize:10,color:'#8B95B5',marginTop:3 }}>Onset: 2005-03-15 · Documented by Dr. Shah</div>
          </div>
        </div>
        <div style={{ padding:'10px 14px',display:'flex',gap:6 }}>
          <button style={{ ...btnSm({ background:'#202840',color:'#8B95B5' }) }}>Edit</button>
          <button onClick={()=>onNavigate('orders')} style={{ ...btnSm({ background:'#202840',color:'#8B95B5' }) }}>View Orders</button>
          <button style={{ ...btnSm({ background:'transparent',color:'#1974D2',border:'1px solid rgba(25,116,210,.4)' }) }}>Audit Log</button>
        </div>
      </DsPanel>
    </div>
  );
}

// ── PROVIDER ─────────────────────────────────────────────────────────────────
function ProviderDomain() {
  const [schedule, setSchedule] = React.useState('Schedule II');
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Provider Lookup" right={<DsMcp>provider › provider_lookup</DsMcp>} />
        <div style={{ display:'flex',gap:8,padding:'10px 14px',borderBottom:'1px solid rgba(255,255,255,.07)',alignItems:'center' }}>
          <input defaultValue="1234567890" style={{ ...fiStyle,flex:1 }} />
          <select style={selStyle}><option>Individual (Type 1)</option><option>Organization (Type 2)</option></select>
          <button style={{ ...btnSm({ background:'#FF612B',color:'#fff' }) }}>Lookup</button>
        </div>
        <div style={{ padding:14 }}>
          <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8,padding:12,marginBottom:12 }}>
            <div style={{ display:'flex',alignItems:'center',gap:10,marginBottom:10 }}>
              <div style={{ width:40,height:40,borderRadius:'50%',background:'#002677',display:'flex',alignItems:'center',justifyContent:'center',fontWeight:700,fontSize:16,color:'#fff',flexShrink:0 }}>KS</div>
              <div style={{ flex:1 }}>
                <div style={{ fontSize:14,fontWeight:700,color:'#F1F3FA' }}>Dr. Kevin Shah, MD</div>
                <div style={{ fontSize:10,color:'#505878' }}>NPI: 1234567890 · Internal Medicine · 207R00000X</div>
              </div>
              <DsBadge v="success">Active</DsBadge>
            </div>
            <DsGrid cols={2} gap="8px 16px">
              <DsField label="OIG Exclusion" value={<span style={{color:'#00A86B'}}>✓ Clear</span>} />
              <DsField label="NPI Type" value="1 — Individual" />
              <DsField label="Primary Practice" value="Emory Medical Group" />
              <DsField label="Supervision Req." value={<span style={{color:'#00A86B'}}>No — Independent MD</span>} />
            </DsGrid>
          </div>
          <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:8 }}>Affiliations</div>
          <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8,overflow:'hidden' }}>
            <table style={{ width:'100%',borderCollapse:'collapse' }}>
              <thead><tr style={{ background:'#0C0F1A' }}>
                {['Organization','Org NPI','Role','Since','Primary'].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
              </tr></thead>
              <tbody>
                <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>Emory Medical Group</td><td style={{padding:'9px 11px',fontSize:11,color:'#505878',fontFamily:'monospace',borderBottom:'1px solid rgba(255,255,255,.04)'}}>1987654321</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>Attending</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>2019-03-01</td><td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}><DsBadge v="success">Yes</DsBadge></td></tr>
                <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Emory Hospital</td><td style={{padding:'9px 11px',fontSize:11,color:'#505878',fontFamily:'monospace'}}>1876543210</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Attending</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>2019-03-01</td><td style={{padding:'9px 11px'}}><DsBadge v="neutral">No</DsBadge></td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </DsPanel>

      <DsPanel>
        <DsPh title="Supervision Check" right={<DsMcp>provider › requires_supervision</DsMcp>} />
        <div style={{ padding:14,display:'flex',flexDirection:'column',gap:12 }}>
          <DsGrid cols={2} gap="12px">
            <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
              <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Provider NPI</div>
              <input style={fiStyle} defaultValue="9988776655" />
            </div>
            <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
              <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Drug Schedule</div>
              <select style={{ ...fiStyle,cursor:'pointer' }} value={schedule} onChange={e=>setSchedule(e.target.value)}>
                <option>Schedule II</option><option>Schedule III</option><option>Non-controlled</option>
              </select>
            </div>
          </DsGrid>
          <div style={{ background:'rgba(245,158,11,.12)',border:'1px solid rgba(245,158,11,.3)',borderRadius:8,padding:12 }}>
            <div style={{ fontSize:11,fontWeight:700,color:'#F59E0B',marginBottom:6 }}>⚠ Supervision Required</div>
            <div style={{ fontSize:10,color:'#8B95B5',lineHeight:1.6 }}>Provider: Jennifer Lee, PA-C (NPI: 9988776655)<br/>Role: Physician Assistant — {schedule} requires MD co-sign<br/>Supervising MD: Dr. Kevin Shah (NPI: 1234567890)</div>
            <div style={{ marginTop:8,display:'flex',gap:8 }}>
              <button style={{ ...btnSm({ background:'transparent',color:'#1974D2',border:'1px solid rgba(25,116,210,.4)' }) }}>Notify Supervisor</button>
              <button style={{ ...btnSm({ background:'#202840',color:'#8B95B5' }) }}>Override (Admin)</button>
            </div>
          </div>
          <div style={{ fontSize:10,color:'#505878' }}>LangGraph graph will pause at <DsMcp>supervisor_review</DsMcp> node and await co-sign before proceeding to Prescriber validation.</div>
        </div>
      </DsPanel>
    </div>
  );
}

// ── PRESCRIBER ───────────────────────────────────────────────────────────────
function PrescriberDomain() {
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Prescribing Authority Check" right={<DsMcp>prescriber › get_prescribing_authority</DsMcp>} />
        <div style={{ padding:14,display:'flex',flexDirection:'column',gap:10 }}>
          <DsGrid cols={2} gap="12px">
            {[['NPI','1234567890'],['State','Georgia'],['Drug NDC','10148-0008-01'],['Schedule','Schedule II']].map(([l,v])=>(
              <div key={l} style={{ display:'flex',flexDirection:'column',gap:4 }}>
                <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>{l}</div>
                <input style={{ ...fiStyle,color:l==='Schedule'?'#505878':'#F1F3FA' }} value={v} readOnly={l==='Schedule'} onChange={()=>{}} />
              </div>
            ))}
          </DsGrid>
          <div style={{ display:'flex',flexDirection:'column',gap:6,marginTop:4 }}>
            <DsCheckRow label="DEA Registration" detail="DEA# AB1234563 · GA · Schedules II–V · Expires 2027-06" />
            <DsCheckRow label="State License" detail="GA Medical License #12345 · Active · Expires 2026-12 · No board actions" />
            <DsCheckRow label="EPCS Enrolled" detail="Enrolled since 2021-03-15 · Surescripts verified" />
            <DsCheckRow label="PDMP Clear" detail="No flags for this patient in Georgia PDMP · Checked 09:41:10" />
          </div>
          <div style={{ background:'rgba(0,168,107,.12)',border:'1px solid rgba(0,168,107,.3)',borderRadius:8,padding:'10px 12px',textAlign:'center' }}>
            <div style={{ fontSize:13,fontWeight:700,color:'#00A86B' }}>✓ AUTHORIZED</div>
            <div style={{ fontSize:10,color:'#8B95B5',marginTop:3 }}>Dr. Shah may e-prescribe Schedule II in Georgia</div>
          </div>
        </div>
      </DsPanel>
      <DsPanel>
        <DsPh title="PDMP History" right={<DsMcp>prescriber › pdmp_check</DsMcp>} />
        <div style={{ padding:14 }}>
          <div style={{ fontSize:10,color:'#505878',marginBottom:10 }}>Patient: Aisha T. (hash: 8f2a91) · State: Georgia · Last 12 months</div>
          <table style={{ width:'100%',borderCollapse:'collapse' }}>
            <thead><tr style={{ background:'#141826' }}>
              {['Drug','Schedule','Prescriber','Date','Days Supply'].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
            </tr></thead>
            <tbody>
              <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>Oxycodone 10mg</td><td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}><DsBadge v="error">Sched II</DsBadge></td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>Dr. Shah</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',fontFamily:'monospace',borderBottom:'1px solid rgba(255,255,255,.04)'}}>2025-11-12</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>30</td></tr>
              <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Alprazolam 0.5mg</td><td style={{padding:'9px 11px'}}><DsBadge v="warning">Sched IV</DsBadge></td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Dr. Lee</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',fontFamily:'monospace'}}>2025-09-01</td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>30</td></tr>
            </tbody>
          </table>
          <div style={{ marginTop:10,fontSize:10,color:'#00A86B' }}>✓ No overlapping prescriptions or early refills detected</div>
        </div>
      </DsPanel>
    </div>
  );
}

// ── DRUG & INTERACTIONS ───────────────────────────────────────────────────────
function DrugDomain() {
  const interactions = [
    { sev:'MAJOR',    sevStyle:{ background:'rgba(229,57,53,.12)',color:'#E53935',border:'1px solid rgba(229,57,53,.3)' },
      drugs:'Warfarin + Atorvastatin', rx:'RX-00484',
      desc:'Atorvastatin may increase warfarin plasma levels by inhibiting CYP2C9 metabolism, significantly increasing bleeding risk. INR monitoring required.',
      actions:['Notify Prescriber','View Alternatives'] },
    { sev:'MODERATE', sevStyle:{ background:'rgba(245,158,11,.12)',color:'#F59E0B',border:'1px solid rgba(245,158,11,.3)' },
      drugs:'Sertraline + Tramadol', rx:'RX-00487',
      desc:'Concurrent use increases risk of serotonin syndrome. Monitor for: agitation, confusion, rapid heart rate, high BP, dilated pupils.',
      actions:['Acknowledge','View Alternatives'] },
    { sev:'MINOR',    sevStyle:{ background:'rgba(25,116,210,.12)',color:'#60a5fa',border:'1px solid rgba(25,116,210,.3)' },
      drugs:'Metoprolol + Diphenhydramine', rx:'RX-00489',
      desc:'May enhance adverse effects of metoprolol. Monitor BP and heart rate. Clinical significance generally low.',
      actions:['Acknowledge'] },
  ];
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Drug Interaction Alerts" right={<DsBadge v="error">3 Active</DsBadge>} />
        {interactions.map((int,i)=>(
          <div key={i} style={{ padding:'10px 14px',borderBottom:i<interactions.length-1?'1px solid rgba(255,255,255,.04)':'none' }}>
            <div style={{ display:'flex',alignItems:'center',gap:8,marginBottom:6 }}>
              <span style={{ fontSize:10,fontWeight:700,padding:'2px 8px',borderRadius:10,...int.sevStyle }}>{int.sev}</span>
              <span style={{ fontSize:11,fontWeight:600,color:'#F1F3FA',flex:1 }}>{int.drugs}</span>
              <DsMcp>{int.rx}</DsMcp>
            </div>
            <div style={{ fontSize:10,color:'#8B95B5',lineHeight:1.5,marginBottom:8 }}>{int.desc}</div>
            <div style={{ display:'flex',gap:6 }}>
              <button style={{ ...btnSm({ background:'transparent',color:'#1974D2',border:'1px solid rgba(25,116,210,.4)' }) }}>{int.actions[0]}</button>
              {int.actions[1] && <button style={{ ...btnSm({ background:'#202840',color:'#8B95B5' }) }}>{int.actions[1]}</button>}
            </div>
          </div>
        ))}
      </DsPanel>
      <DsPanel>
        <DsPh title="Drug Lookup" right={<DsMcp>drug › lookup_drug</DsMcp>} />
        <div style={{ display:'flex',gap:8,padding:'10px 14px',borderBottom:'1px solid rgba(255,255,255,.07)',alignItems:'center' }}>
          <input defaultValue="Humira" style={{ ...fiStyle,flex:1 }} />
          <button style={{ ...btnSm({ background:'#FF612B',color:'#fff' }) }}>Search</button>
        </div>
        <div style={{ padding:14 }}>
          <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8,padding:12,marginBottom:12 }}>
            <div style={{ fontSize:13,fontWeight:700,color:'#F1F3FA',marginBottom:4 }}>Humira® (adalimumab)</div>
            <div style={{ fontSize:10,color:'#505878',marginBottom:10 }}>NDC: 00074-9374-02 · RxCUI: 2056907 · Manufacturer: AbbVie</div>
            <DsGrid cols={2} gap="8px 16px">
              <DsField label="Form / Strength" value="40mg/0.4mL · SQ injection" />
              <DsField label="DEA Schedule" value={<DsBadge v="neutral">Non-controlled</DsBadge>} />
              <DsField label="Specialty Drug" value={<DsBadge v="warning">Yes — Biologic</DsBadge>} />
              <DsField label="Formulary (Aetna)" value={<DsBadge v="error">Tier 4 — PA Req.</DsBadge>} />
              <DsField label="REMS Program" value="No" />
              <DsField label="Cold Chain" value={<DsBadge v="warning">Required 2°–8°C</DsBadge>} />
            </DsGrid>
          </div>
          <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:8 }}>Therapeutic Alternatives (Tier 2–3)</div>
          <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8,overflow:'hidden' }}>
            <table style={{ width:'100%',borderCollapse:'collapse' }}>
              <thead><tr style={{ background:'#0C0F1A' }}>
                {['Drug','Tier','PA Required'].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
              </tr></thead>
              <tbody>
                <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>Methotrexate 15mg</td><td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}><DsBadge v="success">Tier 2</DsBadge></td><td style={{padding:'9px 11px',fontSize:11,color:'#00A86B',borderBottom:'1px solid rgba(255,255,255,.04)'}}>No</td></tr>
                <tr><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Etanercept 50mg (Enbrel)</td><td style={{padding:'9px 11px'}}><DsBadge v="warning">Tier 3</DsBadge></td><td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>Step therapy</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </DsPanel>
    </div>
  );
}

// ── SIG PARSER ───────────────────────────────────────────────────────────────
function SigDomain() {
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Sig Parser" right={<DsMcp>sig › parse_sig + validate_sig</DsMcp>} />
        <div style={{ padding:14,display:'flex',flexDirection:'column',gap:12 }}>
          <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
            <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Free-text Sig Input</div>
            <input style={fiStyle} defaultValue="Take 1 tablet by mouth twice daily with food for 30 days" />
          </div>
          <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
            <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Drug NDC (context)</div>
            <input style={fiStyle} defaultValue="00093-0058-01 (Metformin 500mg)" />
          </div>
          <div style={{ background:'rgba(0,168,107,.12)',border:'1px solid rgba(0,168,107,.3)',borderRadius:8,padding:12 }}>
            <div style={{ fontSize:11,fontWeight:700,color:'#00A86B',marginBottom:8 }}>✓ Valid — Parsed Successfully</div>
            <DsGrid cols={2} gap="8px 16px">
              <DsField label="Dose Qty / Unit" value="1 TAB" mono />
              <DsField label="Route" value="PO (by mouth)" mono />
              <DsField label="Frequency" value="BID (twice daily)" mono />
              <DsField label="Duration" value="30 days" mono />
              <DsField label="Special Instruction" value="with food" />
              <DsField label="Max Dose/Day" value="1000mg · Limit: 2550mg ✓" />
            </DsGrid>
          </div>
          <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
            <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Patient Label (English)</div>
            <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:4,padding:'8px 10px',fontSize:11,color:'#F1F3FA' }}>Take 1 tablet by mouth 2 times a day with food for 30 days.</div>
          </div>
          <div style={{ display:'flex',flexDirection:'column',gap:4 }}>
            <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>Patient Label (Español)</div>
            <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:4,padding:'8px 10px',fontSize:11,color:'#F1F3FA' }}>Tome 1 tableta por la boca 2 veces al día con comida por 30 días.</div>
          </div>
        </div>
      </DsPanel>
      <DsPanel>
        <DsPh title="Sig Validation Failures" right={<DsBadge v="error">2 Errors</DsBadge>} />
        <div style={{ padding:12,display:'flex',flexDirection:'column',gap:8 }}>
          <div style={{ background:'rgba(229,57,53,.12)',border:'1px solid rgba(229,57,53,.3)',borderRadius:8,padding:'10px 12px' }}>
            <div style={{ fontSize:11,fontWeight:700,color:'#E53935',marginBottom:4 }}>AMBIGUOUS_SIG — RX-00491</div>
            <div style={{ fontSize:10,color:'#8B95B5',lineHeight:1.5 }}>Input: "take as directed" — insufficient for structured sig. Prescriber clarification required.</div>
          </div>
          <div style={{ background:'rgba(245,158,11,.12)',border:'1px solid rgba(245,158,11,.3)',borderRadius:8,padding:'10px 12px' }}>
            <div style={{ fontSize:11,fontWeight:700,color:'#F59E0B',marginBottom:4 }}>ROUTE_MISMATCH — RX-00492</div>
            <div style={{ fontSize:10,color:'#8B95B5',lineHeight:1.5 }}>Drug form: Tablet. Sig specifies route=SQ (subcutaneous). Route mismatch for oral solid dosage form.</div>
          </div>
          <div style={{ marginTop:4,padding:'10px 12px',background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8 }}>
            <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:6 }}>Sig Stats — Last 24h</div>
            <div style={{ display:'flex',gap:16 }}>
              <div><div style={{ fontSize:20,fontWeight:800,color:'#F1F3FA' }}>1,081</div><div style={{ fontSize:9.5,color:'#505878' }}>Parsed</div></div>
              <div><div style={{ fontSize:20,fontWeight:800,color:'#2ecc71' }}>1,076</div><div style={{ fontSize:9.5,color:'#505878' }}>Valid</div></div>
              <div><div style={{ fontSize:20,fontWeight:800,color:'#f87171' }}>2</div><div style={{ fontSize:9.5,color:'#505878' }}>Error</div></div>
              <div><div style={{ fontSize:20,fontWeight:800,color:'#fbbf24' }}>3</div><div style={{ fontSize:9.5,color:'#505878' }}>Warn</div></div>
            </div>
          </div>
        </div>
      </DsPanel>
    </div>
  );
}

// ── PHARMACY ─────────────────────────────────────────────────────────────────
function PharmacyDomain() {
  const [routed, setRouted] = React.useState(null);
  const pharmacies = [
    { name:'CVS Pharmacy #4821',  ncpdp:'0004821', miles:'0.8',   network:'In-Net', specialty:false, sel:true  },
    { name:'Walgreens #8812',     ncpdp:'0008812', miles:'1.2',   network:'In-Net', specialty:false           },
    { name:'Kroger Pharmacy',     ncpdp:'0014521', miles:'2.1',   network:'In-Net', specialty:false           },
    { name:'Accredo Specialty Rx',ncpdp:'0088412', miles:'Remote',network:'In-Net', specialty:true            },
  ];
  const dispense = [
    { id:'RX-00482', pharmacy:'CVS #4821',       routed:'09:41:17', status:'Dispensed ✓', sv:'success' },
    { id:'RX-00485', pharmacy:'Walgreens #8812',  routed:'09:38:44', status:'In Fill',     sv:'info'    },
    { id:'RX-00479', pharmacy:'Accredo',          routed:'2026-04-29',status:'Pending Delivery',sv:'warning'},
    { id:'RX-00471', pharmacy:'CVS #4821',        routed:'2026-04-28',status:'Returned — Stock',sv:'error'},
  ];
  return (
    <div style={{ display:'flex',flexDirection:'column',gap:14 }}>
      <DsPanel>
        <DsPh title="Pharmacy Routing" right={<DsMcp>pharmacy › find_pharmacy · route_prescription</DsMcp>} />
        <div style={{ display:'flex',gap:8,padding:'10px 14px',borderBottom:'1px solid rgba(255,255,255,.07)',alignItems:'center' }}>
          <input defaultValue="30301" style={{ ...fiStyle,maxWidth:100 }} />
          <select style={selStyle}><option>All Pharmacies</option><option>Specialty Only</option><option>24-Hour</option><option>In-Network Only</option></select>
          <button style={{ ...btnSm({ background:'#FF612B',color:'#fff' }) }}>Search</button>
        </div>
        <table style={{ width:'100%',borderCollapse:'collapse' }}>
          <thead><tr style={{ background:'#141826' }}>
            {['Pharmacy','NCPDP','Miles','Network','Specialty',''].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
          </tr></thead>
          <tbody>
            {pharmacies.map((p,i)=>(
              <tr key={i} style={{ background:i===0?'#26304D':'transparent',transition:'all .16s',cursor:'pointer' }}
                onMouseEnter={e=>{ if(i!==0) e.currentTarget.style.background='#202840'; }}
                onMouseLeave={e=>{ if(i!==0) e.currentTarget.style.background='transparent'; }}>
                <td style={{padding:'9px 11px',fontSize:11,color:'#F1F3FA',borderBottom:'1px solid rgba(255,255,255,.04)'}}>{p.name}</td>
                <td style={{padding:'9px 11px',fontSize:11,color:'#505878',fontFamily:'monospace',borderBottom:'1px solid rgba(255,255,255,.04)'}}>{p.ncpdp}</td>
                <td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5',borderBottom:'1px solid rgba(255,255,255,.04)'}}>{p.miles}</td>
                <td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}><DsBadge v="success">{p.network}</DsBadge></td>
                <td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}>{p.specialty?<DsBadge v="orange">Specialty</DsBadge>:<span style={{fontSize:11,color:'#505878'}}>No</span>}</td>
                <td style={{padding:'9px 11px',borderBottom:'1px solid rgba(255,255,255,.04)'}}>
                  {i===0
                    ? <button style={{ ...btnSm({ background:'#FF612B',color:'#fff' }) }} onClick={()=>setRouted(p.name)}>Route</button>
                    : <button style={{ ...btnSm({ background:'transparent',color:'#1974D2',border:'1px solid rgba(25,116,210,.4)' }) }} onClick={()=>setRouted(p.name)}>Route</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ padding:'8px 12px',fontSize:10,color:'#F59E0B',borderTop:'1px solid rgba(255,255,255,.07)' }}>
          ⚠ Humira (biologic) requires specialty pharmacy accreditation. Only Accredo Specialty Rx is eligible for this drug.
        </div>
        {routed && <div style={{ padding:'8px 14px',background:'rgba(0,168,107,.08)',borderTop:'1px solid rgba(0,168,107,.2)',fontSize:10,color:'#00A86B' }}>✓ Routed to {routed}</div>}
      </DsPanel>
      <DsPanel>
        <DsPh title="Dispense Status Tracker" right={<DsMcp>pharmacy › get_dispense_status</DsMcp>} />
        <table style={{ width:'100%',borderCollapse:'collapse' }}>
          <thead><tr style={{ background:'#141826' }}>
            {['Order','Pharmacy','Routed','Status'].map(h=><th key={h} style={{ padding:'8px 11px',textAlign:'left',fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878',borderBottom:'1px solid rgba(255,255,255,.07)' }}>{h}</th>)}
          </tr></thead>
          <tbody>
            {dispense.map((d,i)=>(
              <tr key={i} style={{ borderBottom:i<dispense.length-1?'1px solid rgba(255,255,255,.04)':'none' }}>
                <td style={{padding:'9px 11px',fontSize:11,color:'#505878',fontFamily:'monospace'}}>{d.id}</td>
                <td style={{padding:'9px 11px',fontSize:11,color:'#8B95B5'}}>{d.pharmacy}</td>
                <td style={{padding:'9px 11px',fontSize:11,color:'#505878',fontFamily:'monospace'}}>{d.routed}</td>
                <td style={{padding:'9px 11px'}}><DsBadge v={d.sv}>{d.status}</DsBadge></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ padding:'8px 12px',fontSize:10,color:'#505878',borderTop:'1px solid rgba(255,255,255,.07)' }}>Dispense status polled every 4 hours · MongoDB Change Stream pushes updates to UI</div>
      </DsPanel>
    </div>
  );
}

// ── ELIGIBILITY ───────────────────────────────────────────────────────────────
function EligibilityDomain() {
  const eligRows = [
    { icon:'✓', iconColor:'#00A86B', label:'Coverage Status',      value:<span style={{color:'#00A86B'}}>Covered</span> },
    { icon:'◈', iconColor:'#8B95B5', label:'Formulary Tier',       value:<DsBadge v="error">Tier 4 — Specialty</DsBadge> },
    { icon:'⚠', iconColor:'#F59E0B', label:'Prior Authorization',  value:<span style={{color:'#F59E0B'}}>Required</span> },
    { icon:'◈', iconColor:'#8B95B5', label:'Step Therapy',         value:'MTX or Etanercept first' },
    { icon:'◈', iconColor:'#8B95B5', label:'Patient Copay',        value:'$250 / fill (after PA)' },
    { icon:'◈', iconColor:'#8B95B5', label:'Deductible Remaining', value:'$1,200.00' },
    { icon:'◈', iconColor:'#8B95B5', label:'Quantity Limit',       value:'2 syringes / 28 days' },
    { icon:'✓', iconColor:'#00A86B', label:'Coverage Gap (Part D)',value:<span style={{color:'#00A86B'}}>Not in gap</span> },
    { icon:'◈', iconColor:'#8B95B5', label:'PBM Reference',        value:<span style={{fontFamily:'monospace',fontSize:10}}>ESI-20260430-884211</span> },
    { icon:'◈', iconColor:'#8B95B5', label:'Result TTL',           value:<span style={{color:'#505878'}}>Cached 24h · Expires 2026-05-01 09:41</span> },
  ];
  return (
    <div style={{ display:'grid',gridTemplateColumns:'1fr 1fr',gap:14 }}>
      <DsPanel>
        <DsPh title="Eligibility Check" right={<DsMcp>eligibility › check_eligibility</DsMcp>} />
        <div style={{ padding:14,display:'flex',flexDirection:'column',gap:12 }}>
          <DsGrid cols={2} gap="12px">
            {[['Patient MBI','1EG4-TE5-MK72'],['Drug NDC','00074-9374-02'],['Payer ID','Aetna (B0001)'],['PBM','Express Scripts']].map(([l,v])=>(
              <div key={l} style={{ display:'flex',flexDirection:'column',gap:4 }}>
                <div style={{ fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.05em',color:'#505878' }}>{l}</div>
                <input style={fiStyle} defaultValue={v} />
              </div>
            ))}
          </DsGrid>
          <div>
            {eligRows.map((r,i)=>(
              <div key={i} style={{ display:'flex',alignItems:'center',gap:10,padding:'8px 0',borderBottom:i<eligRows.length-1?'1px solid rgba(255,255,255,.04)':'none' }}>
                <span style={{ width:20,textAlign:'center',fontSize:12,color:r.iconColor,flexShrink:0 }}>{r.icon}</span>
                <span style={{ fontSize:10,color:'#8B95B5',flex:1,fontWeight:600 }}>{r.label}</span>
                <span style={{ fontSize:11,fontWeight:700,color:'#F1F3FA' }}>{r.value}</span>
              </div>
            ))}
          </div>
        </div>
      </DsPanel>
      <DsPanel>
        <DsPh title="Formulary Alternatives" right={<DsMcp>eligibility › get_alternatives</DsMcp>} />
        <div style={{ padding:14 }}>
          <div style={{ fontSize:10,color:'#505878',marginBottom:10 }}>Lower-tier alternatives for Humira 40mg under Aetna formulary</div>
          <div style={{ display:'flex',flexDirection:'column',gap:8 }}>
            <div style={{ background:'rgba(0,168,107,.12)',border:'1px solid rgba(0,168,107,.25)',borderRadius:8,padding:'10px 12px' }}>
              <div style={{ fontSize:11,fontWeight:700,color:'#F1F3FA' }}>Methotrexate 15mg (oral)</div>
              <div style={{ display:'flex',gap:12,marginTop:4,alignItems:'center' }}>
                <DsBadge v="success">Tier 2</DsBadge>
                <span style={{ fontSize:10,color:'#8B95B5' }}>Copay: $15 · No PA</span>
              </div>
            </div>
            <div style={{ background:'rgba(245,158,11,.12)',border:'1px solid rgba(245,158,11,.25)',borderRadius:8,padding:'10px 12px' }}>
              <div style={{ fontSize:11,fontWeight:700,color:'#F1F3FA' }}>Etanercept 50mg (Enbrel)</div>
              <div style={{ display:'flex',gap:12,marginTop:4,alignItems:'center' }}>
                <DsBadge v="warning">Tier 3</DsBadge>
                <span style={{ fontSize:10,color:'#8B95B5' }}>Copay: $80 · Step therapy</span>
              </div>
            </div>
          </div>
          <div style={{ marginTop:14 }}>
            <div style={{ fontSize:9.5,fontWeight:700,textTransform:'uppercase',letterSpacing:'.06em',color:'#505878',marginBottom:8 }}>Coverage Gap Analysis</div>
            <div style={{ background:'#141826',border:'1px solid rgba(255,255,255,.07)',borderRadius:8,padding:12 }}>
              <div style={{ display:'flex',gap:16 }}>
                <div><div style={{ fontSize:20,fontWeight:800,color:'#F1F3FA' }}>$1,200</div><div style={{ fontSize:9.5,color:'#505878' }}>Deductible Remaining</div></div>
                <div><div style={{ fontSize:20,fontWeight:800,color:'#F1F3FA' }}>$250</div><div style={{ fontSize:9.5,color:'#505878' }}>Copay / Fill</div></div>
                <div><div style={{ fontSize:20,fontWeight:800,color:'#2ecc71' }}>No</div><div style={{ fontSize:9.5,color:'#505878' }}>Coverage Gap</div></div>
              </div>
            </div>
          </div>
        </div>
      </DsPanel>
    </div>
  );
}

Object.assign(window, { PatientDomain, ProviderDomain, PrescriberDomain, DrugDomain, SigDomain, PharmacyDomain, EligibilityDomain });
