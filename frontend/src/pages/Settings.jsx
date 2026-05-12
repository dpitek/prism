import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { api } from '../api';
import ErrorState from '../components/ErrorState';

export default function Settings() {
  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <h1 className="text-lg font-bold">Settings</h1>
        <p className="text-xs text-muted mt-0.5">API keys and access management</p>
      </div>
      <div className="flex-1 overflow-y-auto p-7 space-y-8">
        <APIKeysSection />
      </div>
    </div>
  );
}

function APIKeysSection() {
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [newKey, setNewKey] = useState(null);
  const [form, setForm] = useState({ name: '', role: 'admin' });

  const { data: keys = [], isLoading, isError, error } = useQuery({
    queryKey: ['api-keys'],
    queryFn: api.keys.list,
  });

  const createMut = useMutation({
    mutationFn: api.keys.create,
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ['api-keys'] });
      setShowCreate(false);
      setForm({ name: '', role: 'admin' });
      setNewKey(data.key);
    },
    onError: (e) => toast.error(e.response?.data?.detail || 'Failed to create key'),
  });

  const revokeMut = useMutation({
    mutationFn: api.keys.revoke,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['api-keys'] }); toast.success('Key revoked'); },
    onError: () => toast.error('Failed to revoke key'),
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-sm font-bold">API Keys</h2>
          <p className="text-xs text-muted mt-0.5">Named keys for programmatic access. Full key shown once at creation.</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-accent text-white hover:bg-accent/90 transition-colors">
          + New Key
        </button>
      </div>

      {/* One-time key reveal */}
      {newKey && (
        <div className="mb-4 p-4 rounded-xl border border-green-500/30 bg-green-500/5">
          <div className="text-xs font-semibold text-green-400 mb-2">⚠ Copy this key now — it will not be shown again</div>
          <div className="flex items-center gap-2">
            <code className="flex-1 text-xs font-mono text-white/90 bg-surface px-3 py-2 rounded-lg break-all">{newKey}</code>
            <button
              onClick={() => { navigator.clipboard.writeText(newKey); toast.success('Copied'); }}
              className="text-xs font-semibold text-accent hover:text-accent/80 flex-shrink-0"
            >
              Copy
            </button>
          </div>
          <button onClick={() => setNewKey(null)} className="text-xs text-muted mt-2 hover:text-white">Dismiss</button>
        </div>
      )}

      {isLoading ? (
        <div className="text-muted text-sm">Loading...</div>
      ) : isError ? (
        <ErrorState message={error?.message} />
      ) : (
        <div className="bg-card rounded-xl overflow-hidden">
          {keys.length === 0 ? (
            <div className="text-center py-12 text-muted text-sm">No API keys yet. The environment key is always active.</div>
          ) : (
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/[0.06]">
                  {['Name', 'Prefix', 'Role', 'Created', 'Last Used', 'Actions'].map(h => (
                    <th key={h} className="px-4 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-wide">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {keys.map(k => (
                  <tr key={k.id} className="border-b border-white/[0.04] hover:bg-white/[0.02]">
                    <td className="px-4 py-3 text-sm font-semibold">{k.name}</td>
                    <td className="px-4 py-3 text-xs font-mono text-muted">{k.key_prefix}…</td>
                    <td className="px-4 py-3">
                      <span className={`text-xs px-2 py-0.5 rounded border font-medium ${
                        k.role === 'admin'
                          ? 'bg-blue-500/10 text-blue-300 border-blue-500/20'
                          : 'bg-gray-500/10 text-gray-300 border-gray-500/20'
                      }`}>{k.role}</span>
                    </td>
                    <td className="px-4 py-3 text-xs text-muted">{new Date(k.created_at).toLocaleDateString()}</td>
                    <td className="px-4 py-3 text-xs text-muted">{k.last_used_at ? new Date(k.last_used_at).toLocaleDateString() : '—'}</td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => { if (window.confirm(`Revoke "${k.name}"?`)) revokeMut.mutate(k.id); }}
                        className="text-xs font-semibold text-red-400 hover:text-red-300"
                      >
                        Revoke
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setShowCreate(false)}>
          <div className="bg-card rounded-2xl p-6 w-full max-w-sm mx-4 border border-white/[0.08]" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold mb-5">Create API Key</h2>
            <form onSubmit={e => { e.preventDefault(); createMut.mutate(form); }} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Name</label>
                <input
                  value={form.name}
                  onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                  placeholder="CI Pipeline / Monitoring"
                  required
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Role</label>
                <select
                  value={form.role}
                  onChange={e => setForm(f => ({ ...f, role: e.target.value }))}
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent transition-colors"
                >
                  <option value="admin">Admin — full access</option>
                  <option value="read">Read — view only</option>
                </select>
              </div>
              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => setShowCreate(false)} className="flex-1 py-2 rounded-lg text-sm font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">Cancel</button>
                <button type="submit" disabled={createMut.isPending} className="flex-1 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
                  {createMut.isPending ? 'Creating...' : 'Create Key'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
