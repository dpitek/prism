import { NavLink, useNavigate } from 'react-router-dom';

const NAV = [
  {
    label: 'Main',
    items: [
      { to: '/', label: 'Dashboard', icon: <DashIcon /> },
      { to: '/connections', label: 'Connections', icon: <ConnIcon /> },
      { to: '/scans', label: 'Scans', icon: <ScanIcon /> },
      { to: '/reports', label: 'Reports', icon: <ReportIcon /> },
    ],
  },
  {
    label: 'Config',
    items: [
      { to: '/rules', label: 'Analyzer Rules', icon: <RulesIcon /> },
      { to: '/settings', label: 'Settings', icon: <SettingsIcon /> },
    ],
  },
];

export default function Layout({ children }) {
  const navigate = useNavigate();
  const username = localStorage.getItem('prism_user') || 'admin';

  const handleLogout = () => {
    localStorage.removeItem('prism_token');
    localStorage.removeItem('prism_user');
    navigate('/login');
  };

  return (
    <div className="flex h-screen overflow-hidden">
      <aside className="w-[220px] min-w-[220px] bg-sidebar flex flex-col overflow-y-auto print:hidden">
        <div className="px-5 py-[22px] border-b border-white/[0.07] flex items-center gap-2.5">
          <div className="w-8 h-8 bg-accent rounded-lg flex items-center justify-center flex-shrink-0">
            <svg className="w-4 h-4 fill-white" viewBox="0 0 24 24">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="white" strokeWidth="2" fill="none" />
            </svg>
          </div>
          <div>
            <div className="text-white font-bold text-[15px] tracking-[-0.2px]">Prism</div>
            <div className="text-white/40 text-[10px] font-medium tracking-[0.4px] uppercase">Platform Intelligence</div>
          </div>
        </div>

        {NAV.map(section => (
          <div key={section.label} className="px-3 pt-[18px] pb-1.5">
            <div className="text-white/30 text-[10px] font-semibold tracking-[0.8px] uppercase px-2 pb-2">
              {section.label}
            </div>
            {section.items.map(item => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-2.5 py-2.5 rounded-lg mb-0.5 text-sm font-medium transition-all duration-150 no-underline ${
                    isActive
                      ? 'bg-accent/[0.18] text-accent'
                      : 'text-white/60 hover:bg-white/[0.06] hover:text-white/90'
                  }`
                }
              >
                <span className="w-4 h-4 flex-shrink-0 opacity-80">{item.icon}</span>
                {item.label}
              </NavLink>
            ))}
          </div>
        ))}

        <div className="mt-auto px-3 py-4 border-t border-white/[0.07]">
          <div className="flex items-center gap-2.5 px-2.5 py-2 rounded-lg">
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-xs font-bold flex-shrink-0 uppercase">
              {username.charAt(0)}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-white/80 text-[13px] font-medium truncate">{username}</div>
              <div className="text-white/35 text-[11px]">v1.0-alpha</div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="w-7 h-7 flex items-center justify-center rounded-md text-white/30 hover:text-white/70 hover:bg-white/[0.06] transition flex-shrink-0"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 flex flex-col overflow-hidden bg-surface">
        {children}
      </main>
    </div>
  );
}

function DashIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /></svg>;
}
function ConnIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><circle cx="12" cy="12" r="3" /><path d="M19.07 4.93a10 10 0 0 1 0 14.14M4.93 4.93a10 10 0 0 0 0 14.14" /></svg>;
}
function ScanIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><circle cx="11" cy="11" r="8" /><path d="M21 21l-4.35-4.35" /></svg>;
}
function ReportIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /></svg>;
}
function RulesIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" /></svg>;
}
function SettingsIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-full h-full"><path d="M12 20h9" /><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" /></svg>;
}
