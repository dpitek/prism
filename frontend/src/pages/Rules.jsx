import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { api } from '../api';
import ErrorState from '../components/ErrorState';

export default function Rules() {
  const [tab, setTab] = useState('rules');

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center justify-between px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <div>
          <h1 className="text-lg font-bold">Analyzer Rules</h1>
          <p className="text-xs text-muted mt-0.5">Manage rule packs and per-instance overrides</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 px-7 pt-4 border-b border-white/[0.06] flex-shrink-0">
        {[['rules', 'Active Rules'], ['packs', 'Rule Packs']].map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`px-4 py-2 text-sm font-semibold rounded-t-lg transition-colors ${
              tab === key
                ? 'bg-card text-white border border-b-0 border-white/[0.08]'
                : 'text-muted hover:text-white'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-7">
        {tab === 'rules' ? <RulesTab /> : <PacksTab />}
      </div>
    </div>
  );
}

function RulesTab() {
  const qc = useQueryClient();
  const [overrideTarget, setOverrideTarget] = useState(null);
  const [patchText, setPatchText] = useState('{}');
  const [reason, setReason] = useState('');

  const { data: rules = [], isLoading, isError, error: rulesError } = useQuery({ queryKey: ['rules'], queryFn: () => api.rules.list() });

  const overrideMut = useMutation({
    mutationFn: ({ id, data }) => api.rules.setOverride(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['rules'] }); setOverrideTarget(null); toast.success('Override saved'); },
    onError: (e) => toast.error(e.response?.data?.detail || 'Failed to save override'),
  });

  const deleteOverrideMut = useMutation({
    mutationFn: api.rules.deleteOverride,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['rules'] }); toast.success('Override removed'); },
    onError: () => toast.error('Failed to remove override'),
  });

  const handleOverrideSubmit = (e) => {
    e.preventDefault();
    let patch;
    try { patch = JSON.parse(patchText); } catch { toast.error('Invalid JSON in config patch'); return; }
    overrideMut.mutate({ id: overrideTarget.id, data: { config_patch: patch, reason } });
  };

  if (isLoading) return <div className="text-muted text-sm">Loading...</div>;
  if (isError || (!isLoading && rules.length === 0)) return <ErrorState message={rulesError?.message} />;

  return (
    <>
      <div className="bg-card rounded-xl overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-white/[0.06]">
              {['Rule ID', 'Analyzer', 'Check ID', 'Source', 'Locked', 'Actions'].map(h => (
                <th key={h} className="px-4 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-wide">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rules.map(rule => (
              <tr key={rule.id} className="border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors">
                <td className="px-4 py-3 text-sm font-mono text-accent">{rule.id}</td>
                <td className="px-4 py-3 text-sm text-muted">{rule.analyzer}</td>
                <td className="px-4 py-3 text-sm font-mono">{rule.check_id}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded border font-medium ${
                    rule.source === 'servicenow_docs'
                      ? 'bg-blue-500/10 text-blue-300 border-blue-500/20'
                      : rule.source === 'field_validated'
                      ? 'bg-green-500/10 text-green-300 border-green-500/20'
                      : 'bg-gray-500/10 text-gray-300 border-gray-500/20'
                  }`}>
                    {rule.source?.replace('_', ' ')}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {rule.locked ? (
                    <span className="text-xs px-2 py-0.5 rounded border bg-orange-500/10 text-orange-300 border-orange-500/20">Locked</span>
                  ) : (
                    <span className="text-xs text-muted">—</span>
                  )}
                </td>
                <td className="px-4 py-3 flex gap-2">
                  <button
                    onClick={() => { setOverrideTarget(rule); setPatchText(JSON.stringify(JSON.parse(rule.config_json || '{}'), null, 2)); setReason(''); }}
                    className="text-xs font-semibold text-accent hover:text-accent/80 transition-colors"
                  >
                    Override
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Override Modal */}
      {overrideTarget && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setOverrideTarget(null)}>
          <div className="bg-card rounded-2xl p-6 w-full max-w-lg mx-4 border border-white/[0.08]" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold mb-1">Override Rule</h2>
            <p className="text-xs text-muted mb-4 font-mono">{overrideTarget.id}</p>
            <form onSubmit={handleOverrideSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Config Patch (JSON)</label>
                <textarea
                  value={patchText}
                  onChange={e => setPatchText(e.target.value)}
                  rows={8}
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm font-mono text-white focus:outline-none focus:border-accent transition-colors resize-y"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Reason</label>
                <input
                  value={reason}
                  onChange={e => setReason(e.target.value)}
                  placeholder="Why are you overriding this rule?"
                  className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors"
                />
              </div>
              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => setOverrideTarget(null)} className="flex-1 py-2 rounded-lg text-sm font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">
                  Cancel
                </button>
                <button type="submit" disabled={overrideMut.isPending} className="flex-1 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
                  {overrideMut.isPending ? 'Saving...' : 'Save Override'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

function PacksTab() {
  const qc = useQueryClient();
  const [showInstall, setShowInstall] = useState(false);

  const { data: packs = [], isLoading, isError: isPacksError, error: packsError } = useQuery({ queryKey: ['packs'], queryFn: api.rules.listPacks });

  if (isLoading) return <div className="text-muted text-sm">Loading...</div>;
  if (isPacksError || (!isLoading && packs.length === 0)) return <ErrorState message={packsError?.message} />;

  return (
    <>
      <div className="flex justify-end mb-4">
        <button onClick={() => setShowInstall(true)} className="px-4 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors">
          Install Pack
        </button>
      </div>
      <div className="space-y-3">
        {packs.map(pack => (
          <div key={pack.id} className="bg-card rounded-xl p-5 flex items-center justify-between">
            <div>
              <div className="text-sm font-bold">{pack.name}</div>
              <div className="text-xs text-muted mt-0.5">{pack.publisher} · v{pack.version} · {pack.rule_count} rules</div>
            </div>
            <div className="text-xs text-muted">{new Date(pack.published_at).toLocaleDateString()}</div>
          </div>
        ))}
      </div>

      {showInstall && (
        <InstallPackModal
          onClose={() => setShowInstall(false)}
          onSuccess={() => { qc.invalidateQueries({ queryKey: ['packs', 'rules'] }); setShowInstall(false); toast.success('Pack installed'); }}
        />
      )}
    </>
  );
}

function InstallPackModal({ onClose, onSuccess }) {
  const [mode, setMode] = useState('json'); // 'json' | 'url'
  const [packJson, setPackJson] = useState('');
  const [packUrl, setPackUrl] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (mode === 'url') {
        await api.rules.installPackFromUrl(packUrl.trim());
      } else {
        let pack;
        try { pack = JSON.parse(packJson); } catch { toast.error('Invalid JSON'); setLoading(false); return; }
        await api.rules.installPack(pack);
      }
      onSuccess();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Install failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={onClose}>
      <div className="bg-card rounded-2xl p-6 w-full max-w-xl mx-4 border border-white/[0.08]" onClick={e => e.stopPropagation()}>
        <h2 className="text-base font-bold mb-4">Install Rule Pack</h2>

        <div className="flex gap-1 mb-4">
          {[['json', 'Paste JSON'], ['url', 'From URL']].map(([k, l]) => (
            <button key={k} type="button" onClick={() => setMode(k)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition-colors ${mode === k ? 'bg-accent text-white' : 'text-muted hover:text-white border border-white/[0.1]'}`}>
              {l}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'json' ? (
            <div>
              <label className="block text-xs font-semibold text-muted mb-1.5">Pack JSON</label>
              <textarea value={packJson} onChange={e => setPackJson(e.target.value)} rows={12}
                placeholder={'{\n  "pack_id": "...",\n  "version": "1.0.0",\n  ...\n}'}
                className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm font-mono text-white placeholder-muted focus:outline-none focus:border-accent transition-colors resize-y" />
            </div>
          ) : (
            <div>
              <label className="block text-xs font-semibold text-muted mb-1.5">Pack URL</label>
              <input value={packUrl} onChange={e => setPackUrl(e.target.value)}
                placeholder="https://registry.example.com/packs/my-pack-v1.0.0.json" required
                className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors" />
              <p className="text-xs text-muted mt-1">Must return a valid rule pack JSON document.</p>
            </div>
          )}
          <div className="flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-2 rounded-lg text-sm font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">Cancel</button>
            <button type="submit" disabled={loading} className="flex-1 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
              {loading ? 'Installing...' : 'Install'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
