import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate, Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { api } from '../api';

const PRESETS = [
  { label: 'Hourly',  value: '0 * * * *' },
  { label: 'Daily (6am)',  value: '0 6 * * *' },
  { label: 'Weekly (Mon 6am)', value: '0 6 * * 1' },
  { label: 'Monthly (1st)', value: '0 6 1 * *' },
  { label: 'Custom', value: 'custom' },
];

export default function Scans() {
  const [tab, setTab] = useState('run');
  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <h1 className="text-lg font-bold">Scans</h1>
        <p className="text-xs text-muted mt-0.5">Run platform analysis or configure recurring schedules</p>
      </div>
      <div className="flex gap-1 px-7 pt-4 border-b border-white/[0.06] flex-shrink-0">
        {[['run', 'Run Scan'], ['schedules', 'Schedules']].map(([key, label]) => (
          <button key={key} onClick={() => setTab(key)}
            className={`px-4 py-2 text-sm font-semibold rounded-t-lg transition-colors ${
              tab === key ? 'bg-card text-white border border-b-0 border-white/[0.08]' : 'text-muted hover:text-white'
            }`}>{label}
          </button>
        ))}
      </div>
      <div className="flex-1 overflow-y-auto p-7">
        {tab === 'run' ? <RunTab /> : <SchedulesTab />}
      </div>
    </div>
  );
}

function RunTab() {
  const navigate = useNavigate();
  const [selectedConn, setSelectedConn] = useState('');
  const { data: connections = [] } = useQuery({ queryKey: ['connections'], queryFn: api.connections.list });
  const { data: reports = [] } = useQuery({ queryKey: ['reports'], queryFn: () => api.reports.list() });

  const scanMut = useMutation({
    mutationFn: () => api.scans.run(selectedConn),
    onSuccess: (data) => { toast.success('Scan complete'); navigate(`/reports/${data.scan_id}`); },
    onError: (e) => toast.error(e.response?.data?.detail || 'Scan failed'),
  });

  return (
    <>
      <div className="bg-card rounded-xl p-6 mb-6 max-w-lg">
        <h2 className="text-sm font-bold mb-4">Run New Scan</h2>
        <div className="mb-4">
          <label className="block text-xs font-semibold text-muted mb-1.5">Select Instance</label>
          <select value={selectedConn} onChange={e => setSelectedConn(e.target.value)}
            className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent transition-colors">
            <option value="">-- Choose a connection --</option>
            {connections.map(c => <option key={c.id} value={c.id}>{c.label} ({c.instance_url?.replace('https://', '')})</option>)}
          </select>
        </div>
        {scanMut.isPending ? (
          <div className="flex items-center gap-3 py-3">
            <div className="w-4 h-4 border-2 border-accent border-t-transparent rounded-full animate-spin" />
            <span className="text-sm text-muted">Scanning — this may take up to 30 seconds...</span>
          </div>
        ) : (
          <button onClick={() => scanMut.mutate()} disabled={!selectedConn}
            className="w-full py-2.5 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-40 disabled:cursor-not-allowed">
            Run Scan
          </button>
        )}
        {connections.length === 0 && (
          <p className="text-xs text-muted mt-3">No connections yet. <Link to="/connections" className="text-accent no-underline">Add one first →</Link></p>
        )}
      </div>

      <div className="bg-card rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-white/[0.06]">
          <h2 className="text-sm font-bold">Recent Scans</h2>
        </div>
        {reports.length === 0 ? (
          <div className="text-center py-12 text-muted text-sm">No scans have been run yet.</div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/[0.06]">
                {['Instance', 'Critical', 'High', 'Medium', 'Low', 'Total', 'Date', ''].map(h => (
                  <th key={h} className="px-4 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {reports.slice(0, 10).map(r => (
                <tr key={r.id} className="border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors">
                  <td className="px-4 py-3"><div className="text-sm font-semibold">{r.label}</div><div className="text-xs text-muted">{r.instance_url?.replace('https://', '')}</div></td>
                  <td className="px-4 py-3 text-sm font-bold text-red-400">{r.critical || 0}</td>
                  <td className="px-4 py-3 text-sm font-bold text-orange-400">{r.high || 0}</td>
                  <td className="px-4 py-3 text-sm font-bold text-yellow-400">{r.medium || 0}</td>
                  <td className="px-4 py-3 text-sm font-bold text-green-400">{r.low || 0}</td>
                  <td className="px-4 py-3 text-sm font-bold">{r.total_findings || 0}</td>
                  <td className="px-4 py-3 text-xs text-muted">{new Date(r.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3"><Link to={`/reports/${r.id}`} className="text-xs text-accent no-underline hover:text-accent/80">View →</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

function SchedulesTab() {
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [preset, setPreset] = useState(PRESETS[1].value);
  const [form, setForm] = useState({ connection_id: '', label: '', cron_expression: '0 6 * * *' });

  const { data: connections = [] } = useQuery({ queryKey: ['connections'], queryFn: api.connections.list });
  const { data: schedules = [], isLoading } = useQuery({ queryKey: ['schedules'], queryFn: api.schedules.list });

  const createMut = useMutation({
    mutationFn: api.schedules.create,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['schedules'] }); setShowCreate(false); toast.success('Schedule created'); },
    onError: (e) => toast.error(e.response?.data?.detail || 'Failed to create schedule'),
  });

  const toggleMut = useMutation({
    mutationFn: api.schedules.toggle,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['schedules'] }),
    onError: () => toast.error('Failed to toggle schedule'),
  });

  const deleteMut = useMutation({
    mutationFn: api.schedules.delete,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['schedules'] }); toast.success('Schedule removed'); },
    onError: () => toast.error('Failed to delete schedule'),
  });

  const handlePreset = (val) => {
    setPreset(val);
    if (val !== 'custom') setForm(f => ({ ...f, cron_expression: val }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    createMut.mutate(form);
  };

  if (isLoading) return <div className="text-muted text-sm">Loading...</div>;

  return (
    <>
      <div className="flex justify-end mb-4">
        <button onClick={() => setShowCreate(true)} className="px-4 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors">
          + New Schedule
        </button>
      </div>

      {schedules.length === 0 ? (
        <div className="text-center py-20 text-muted text-sm">No schedules yet. Automate recurring scans to track drift over time.</div>
      ) : (
        <div className="space-y-3">
          {schedules.map(s => {
            const conn = connections.find(c => c.id === s.connection_id);
            return (
              <div key={s.id} className="bg-card rounded-xl p-5 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-sm font-bold">{s.label}</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full border font-semibold ${
                      s.enabled ? 'bg-green-500/10 text-green-400 border-green-500/20' : 'bg-gray-500/10 text-gray-400 border-gray-500/20'
                    }`}>{s.enabled ? 'Active' : 'Paused'}</span>
                  </div>
                  <div className="text-xs text-muted">{conn?.label || s.connection_id} · <code className="font-mono">{s.cron_expression}</code></div>
                  <div className="text-xs text-muted/60 mt-0.5">
                    {s.last_run_at ? `Last run: ${new Date(s.last_run_at).toLocaleString()}` : 'Never run'}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => toggleMut.mutate(s.id)} disabled={toggleMut.isPending}
                    className="text-xs font-semibold px-3 py-1.5 rounded-lg border border-accent/40 text-accent hover:bg-accent/10 transition-colors disabled:opacity-50">
                    {s.enabled ? 'Pause' : 'Resume'}
                  </button>
                  <button onClick={() => { if (window.confirm(`Delete "${s.label}"?`)) deleteMut.mutate(s.id); }}
                    className="text-xs font-semibold px-3 py-1.5 rounded-lg border border-red-500/30 text-red-400 hover:bg-red-500/10 transition-colors">
                    Delete
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setShowCreate(false)}>
          <div className="bg-card rounded-2xl p-6 w-full max-w-md mx-4 border border-white/[0.08]" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold mb-5">New Schedule</h2>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Label</label>
                <input value={form.label} onChange={e => setForm(f => ({ ...f, label: e.target.value }))}
                  placeholder="Weekly Acme Production scan" required
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Instance</label>
                <select value={form.connection_id} onChange={e => setForm(f => ({ ...f, connection_id: e.target.value }))} required
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent transition-colors">
                  <option value="">-- Select connection --</option>
                  {connections.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Frequency</label>
                <div className="grid grid-cols-2 gap-2 mb-2">
                  {PRESETS.map(p => (
                    <button key={p.value} type="button" onClick={() => handlePreset(p.value)}
                      className={`py-2 px-3 rounded-lg text-xs font-semibold border transition-colors ${
                        preset === p.value ? 'border-accent/60 bg-accent/5 text-accent' : 'border-white/[0.08] text-muted hover:text-white'
                      }`}>{p.label}</button>
                  ))}
                </div>
                <input value={form.cron_expression} onChange={e => setForm(f => ({ ...f, cron_expression: e.target.value }))}
                  placeholder="min hour day month weekday" required
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm font-mono text-white placeholder-muted focus:outline-none focus:border-accent transition-colors" />
                <p className="text-xs text-muted mt-1">5-field cron: <code>min hour day month weekday</code></p>
              </div>
              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => setShowCreate(false)} className="flex-1 py-2 rounded-lg text-sm font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">Cancel</button>
                <button type="submit" disabled={createMut.isPending} className="flex-1 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
                  {createMut.isPending ? 'Creating...' : 'Create Schedule'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
