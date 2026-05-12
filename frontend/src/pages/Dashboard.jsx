import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Legend, PieChart, Pie, Cell,
} from 'recharts';
import { api } from '../api';
import StatCard from '../components/StatCard';

const SEV_COLORS = {
  critical: '#ef4444',
  high:     '#f97316',
  medium:   '#eab308',
  low:      '#22c55e',
};

// ── Delta badge ───────────────────────────────────────────────────────────────

function Delta({ current, previous }) {
  if (previous == null || current == null) return null;
  const diff = current - previous;
  if (diff === 0) return <span className="text-[10px] text-white/25 ml-1">—</span>;
  const up = diff > 0;
  return (
    <span className={`text-[10px] font-bold ml-1 ${up ? 'text-red-400' : 'text-green-400'}`}>
      {up ? '↑' : '↓'}{Math.abs(diff)}
    </span>
  );
}

// ── Trend chart ───────────────────────────────────────────────────────────────

const RANGE_OPTIONS = [
  { label: '7d',  days: 7  },
  { label: '30d', days: 30 },
  { label: '90d', days: 90 },
];

function formatTickLabel(iso) {
  const d = new Date(iso);
  const now = new Date();
  const sameDay =
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate();
  if (sameDay) return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function TrendChart({ connections, reports }) {
  const [days, setDays]     = useState(30);
  const [connId, setConnId] = useState('');

  const cutoff = Date.now() - days * 86400_000;

  const chartData = [...reports]
    .filter(r => new Date(r.created_at).getTime() >= cutoff)
    .filter(r => !connId || r.connection_id === connId)
    .sort((a, b) => new Date(a.created_at) - new Date(b.created_at))
    .map(r => ({
      ts:       r.created_at,
      label:    r.label,
      critical: r.critical  || 0,
      high:     r.high      || 0,
      medium:   r.medium    || 0,
      low:      r.low       || 0,
    }));

  return (
    <div className="bg-card rounded-xl overflow-hidden mb-5">
      <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
        <div>
          <h2 className="text-sm font-bold">Finding Trends</h2>
          <p className="text-xs text-muted mt-0.5">Per scan · customer findings only</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={connId}
            onChange={e => setConnId(e.target.value)}
            className="bg-surface border border-white/[0.1] rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-accent transition-colors"
          >
            <option value="">All Instances</option>
            {connections.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>

          <div className="flex rounded-lg overflow-hidden border border-white/[0.1]">
            {RANGE_OPTIONS.map(opt => (
              <button
                key={opt.days}
                onClick={() => setDays(opt.days)}
                className={`px-3 py-1.5 text-xs font-semibold transition-colors ${
                  days === opt.days ? 'bg-accent text-white' : 'bg-surface text-muted hover:text-white'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="p-5">
        {chartData.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-muted text-xs">No scans in this range</div>
        ) : (
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
              <defs>
                {Object.entries(SEV_COLORS).map(([k, c]) => (
                  <linearGradient key={k} id={`grad_${k}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor={c} stopOpacity={0.25} />
                    <stop offset="95%" stopColor={c} stopOpacity={0} />
                  </linearGradient>
                ))}
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
              <XAxis
                dataKey="ts"
                tick={{ fill: '#6b7280', fontSize: 10 }}
                tickFormatter={formatTickLabel}
                minTickGap={40}
              />
              <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} allowDecimals={false} />
              <Tooltip
                contentStyle={{ background: '#0f2137', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 8, fontSize: 12 }}
                labelFormatter={ts => `${new Date(ts).toLocaleString()} · ${chartData.find(d => d.ts === ts)?.label ?? ''}`}
              />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 10 }} />
              <Area type="monotone" dataKey="critical" stroke={SEV_COLORS.critical} fill="url(#grad_critical)" strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: SEV_COLORS.critical }} activeDot={{ r: 5 }} />
              <Area type="monotone" dataKey="high"     stroke={SEV_COLORS.high}     fill="url(#grad_high)"     strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: SEV_COLORS.high     }} activeDot={{ r: 5 }} />
              <Area type="monotone" dataKey="medium"   stroke={SEV_COLORS.medium}   fill="url(#grad_medium)"   strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: SEV_COLORS.medium   }} activeDot={{ r: 5 }} />
              <Area type="monotone" dataKey="low"      stroke={SEV_COLORS.low}      fill="url(#grad_low)"      strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: SEV_COLORS.low      }} activeDot={{ r: 5 }} />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}

// ── Instance health snapshot ──────────────────────────────────────────────────

function InstanceHealthWidget({ connections, reports }) {
  // Latest scan per connection
  const latestByConn = {};
  for (const r of reports) {
    if (!latestByConn[r.connection_id]) latestByConn[r.connection_id] = r;
  }
  // Previous scan per connection (for delta)
  const prevByConn = {};
  for (const r of reports) {
    if (latestByConn[r.connection_id]?.id === r.id) continue;
    if (!prevByConn[r.connection_id]) prevByConn[r.connection_id] = r;
  }

  const rows = connections.map(c => ({
    conn: c,
    latest: latestByConn[c.id],
    prev:   prevByConn[c.id],
  })).filter(r => r.latest);

  if (!rows.length) {
    return (
      <div className="bg-card rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-white/[0.06]">
          <h2 className="text-sm font-bold">Instance Health</h2>
        </div>
        <div className="text-muted text-sm text-center py-10">No scan data yet</div>
      </div>
    );
  }

  return (
    <div className="bg-card rounded-xl overflow-hidden">
      <div className="px-5 py-4 border-b border-white/[0.06]">
        <h2 className="text-sm font-bold">Instance Health</h2>
        <p className="text-xs text-muted mt-0.5">Latest scan · vs previous</p>
      </div>
      <div className="divide-y divide-white/[0.04]">
        {rows.map(({ conn, latest, prev }) => {
          const critDelta = prev ? latest.critical - prev.critical : null;
          const totalDelta = prev ? latest.total_findings - prev.total_findings : null;
          const riskColor =
            latest.critical > 0 ? 'bg-red-500' :
            latest.high > 0     ? 'bg-orange-500' :
            latest.medium > 0   ? 'bg-yellow-500' : 'bg-green-500';

          return (
            <Link
              key={conn.id}
              to={`/reports/${latest.id}`}
              className="flex items-center gap-4 px-5 py-3.5 hover:bg-white/[0.02] transition-colors no-underline group"
            >
              {/* Risk indicator dot */}
              <div className={`w-2 h-2 rounded-full flex-shrink-0 ${riskColor}`} />

              {/* Instance name */}
              <div className="flex-1 min-w-0">
                <div className="text-sm font-semibold truncate">{conn.label}</div>
                <div className="text-[10px] text-muted truncate">{conn.instance_url?.replace('https://', '')}</div>
              </div>

              {/* Severity pills */}
              <div className="flex items-center gap-1.5 flex-shrink-0">
                {latest.critical > 0 && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-red-500/20 text-red-400 border border-red-500/30">
                    {latest.critical}C
                  </span>
                )}
                {latest.high > 0 && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-orange-500/20 text-orange-400 border border-orange-500/30">
                    {latest.high}H
                  </span>
                )}
                {latest.medium > 0 && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-yellow-500/20 text-yellow-400 border border-yellow-500/30">
                    {latest.medium}M
                  </span>
                )}
              </div>

              {/* Total + delta */}
              <div className="text-right flex-shrink-0 w-14">
                <div className="text-sm font-bold">
                  {latest.total_findings}
                  {totalDelta !== null && <Delta current={latest.total_findings} previous={prev?.total_findings} />}
                </div>
                <div className="text-[10px] text-muted">findings</div>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

// ── Main dashboard ────────────────────────────────────────────────────────────

export default function Dashboard() {
  const { data: connections = [] } = useQuery({ queryKey: ['connections'], queryFn: api.connections.list });
  const { data: reports = [] }     = useQuery({ queryKey: ['reports'],     queryFn: () => api.reports.list() });
  const { data: rules = [] }       = useQuery({ queryKey: ['rules'],       queryFn: () => api.rules.list() });

  const latest   = reports[0];
  const previous = reports[1];

  const totalCritical = reports.reduce((sum, r) => sum + (r.critical || 0), 0);
  const recent = reports.slice(0, 5);

  // Unique instances that have at least one scan
  const scannedInstances = new Set(reports.map(r => r.connection_id)).size;

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Topbar */}
      <div className="flex items-center justify-between px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <div>
          <h1 className="text-lg font-bold">Dashboard</h1>
          <p className="text-xs text-muted mt-0.5">Platform readiness overview across all connected instances</p>
        </div>
        <Link to="/scans" className="px-4 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors no-underline">
          + New Scan
        </Link>
      </div>

      <div className="flex-1 overflow-y-auto p-7">

        {/* Stat cards */}
        <div className="grid grid-cols-4 gap-4 mb-6">
          <StatCard
            title="Connected Instances"
            value={connections.length}
            sub={`${scannedInstances} scanned`}
            iconBg="bg-accent/20"
            icon={<svg className="w-5 h-5 text-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="3"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14M4.93 4.93a10 10 0 0 0 0 14.14"/></svg>}
          />
          <StatCard
            title="Critical Findings"
            value={
              <span className="text-red-400 flex items-baseline gap-0">
                {latest?.critical ?? 0}
                <Delta current={latest?.critical} previous={previous?.critical} />
              </span>
            }
            sub="Latest scan · vs previous"
            iconBg="bg-red-500/20"
            icon={<svg className="w-5 h-5 text-red-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>}
          />
          <StatCard
            title="Total Findings"
            value={
              <span className="flex items-baseline gap-0">
                {latest?.total_findings ?? 0}
                <Delta current={latest?.total_findings} previous={previous?.total_findings} />
              </span>
            }
            sub="Latest scan · customer only"
            iconBg="bg-green-500/20"
            icon={<svg className="w-5 h-5 text-green-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>}
          />
          <StatCard
            title="Active Rules"
            value={rules.length}
            sub="Across all analyzers"
            iconBg="bg-purple-500/20"
            icon={<svg className="w-5 h-5 text-purple-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>}
          />
        </div>

        {/* Trend chart — full width */}
        <TrendChart connections={connections} reports={reports} />

        {/* Bottom row: recent scans + instance health */}
        <div className="grid grid-cols-[1fr_340px] gap-5">
          {/* Recent scans */}
          <div className="bg-card rounded-xl overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
              <div>
                <h2 className="text-sm font-bold">Recent Scans</h2>
                <p className="text-xs text-muted mt-0.5">Latest results by instance</p>
              </div>
              <Link to="/reports" className="text-xs text-accent font-semibold no-underline hover:text-accent/80">View all →</Link>
            </div>
            {recent.length === 0 ? (
              <div className="text-center py-12 text-muted text-sm">
                No scans yet. <Link to="/scans" className="text-accent no-underline">Run your first scan →</Link>
              </div>
            ) : (
              <table className="w-full">
                <thead>
                  <tr className="border-b border-white/[0.06]">
                    {['Instance', 'Crit', 'High', 'Med', 'Total', 'Date', ''].map(h => (
                      <th key={h} className="px-4 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-wide">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {recent.map((r, i) => {
                    const prev = recent[i + 1];
                    return (
                      <tr key={r.id} className="border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors">
                        <td className="px-4 py-3">
                          <div className="text-sm font-semibold">{r.label}</div>
                          <div className="text-xs text-muted">{r.instance_url?.replace('https://', '')}</div>
                        </td>
                        <td className="px-4 py-2.5 text-sm font-bold text-red-400">
                          {r.critical || 0}
                          {prev && <Delta current={r.critical} previous={prev.critical} />}
                        </td>
                        <td className="px-4 py-2.5 text-sm font-bold text-orange-400">
                          {r.high || 0}
                          {prev && <Delta current={r.high} previous={prev.high} />}
                        </td>
                        <td className="px-4 py-2.5 text-sm font-bold text-yellow-400">
                          {r.medium || 0}
                          {prev && <Delta current={r.medium} previous={prev.medium} />}
                        </td>
                        <td className="px-4 py-2.5 text-sm font-bold">
                          {r.total_findings || 0}
                          {prev && <Delta current={r.total_findings} previous={prev.total_findings} />}
                        </td>
                        <td className="px-4 py-2.5 text-xs text-muted">{new Date(r.created_at).toLocaleDateString()}</td>
                        <td className="px-4 py-2.5">
                          <Link to={`/reports/${r.id}`} className="text-xs text-accent no-underline hover:text-accent/80">View →</Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>

          {/* Instance health widget */}
          <InstanceHealthWidget connections={connections} reports={reports} />
        </div>
      </div>
    </div>
  );
}
