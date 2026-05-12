import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { api } from '../api';
import ErrorState from '../components/ErrorState';

const AUTH_TYPES = [
  {
    value: 'oauth_client_credentials',
    label: 'OAuth 2.0 — Client Credentials',
    description: 'Machine-to-machine. Recommended for automated scanning.',
  },
  {
    value: 'oauth_password',
    label: 'OAuth 2.0 — Password Grant',
    description: 'User credentials + OAuth app. Supports MFA-exempt service accounts.',
  },
  {
    value: 'basic',
    label: 'Basic Authentication',
    description: 'Username and password. No OAuth app required.',
  },
  {
    value: 'bearer_token',
    label: 'Bearer Token',
    description: 'Pre-obtained access token or personal access token (PAT).',
  },
];

const AUTH_BADGE = {
  oauth_client_credentials: { label: 'OAuth CC', cls: 'bg-blue-500/10 text-blue-300 border-blue-500/20' },
  oauth_password: { label: 'OAuth PW', cls: 'bg-purple-500/10 text-purple-300 border-purple-500/20' },
  basic: { label: 'Basic', cls: 'bg-yellow-500/10 text-yellow-300 border-yellow-500/20' },
  bearer_token: { label: 'Bearer', cls: 'bg-teal-500/10 text-teal-300 border-teal-500/20' },
};

const EMPTY_FORM = {
  label: '',
  instance_url: '',
  auth_type: 'oauth_client_credentials',
  client_id: '',
  client_secret: '',
  username: '',
  password: '',
  bearer_token: '',
};

export default function Connections() {
  const qc = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const { data: connections = [], isLoading, isError, error } = useQuery({
    queryKey: ['connections'],
    queryFn: api.connections.list,
  });

  const createMut = useMutation({
    mutationFn: api.connections.create,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['connections'] });
      setShowModal(false);
      setForm(EMPTY_FORM);
      toast.success('Connection added');
    },
    onError: (e) => toast.error(e.response?.data?.detail || 'Failed to add connection'),
  });

  const deleteMut = useMutation({
    mutationFn: api.connections.delete,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['connections'] }); toast.success('Connection removed'); },
    onError: () => toast.error('Failed to delete connection'),
  });

  const verifyMut = useMutation({
    mutationFn: api.connections.verify,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['connections'] }); toast.success('Connection verified'); },
    onError: () => toast.error('Verification failed'),
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    // Only send fields relevant to the selected auth type
    const payload = { label: form.label, instance_url: form.instance_url, auth_type: form.auth_type };
    if (['oauth_client_credentials', 'oauth_password'].includes(form.auth_type)) {
      payload.client_id = form.client_id;
      payload.client_secret = form.client_secret;
    }
    if (['oauth_password', 'basic'].includes(form.auth_type)) {
      payload.username = form.username;
      payload.password = form.password;
    }
    if (form.auth_type === 'bearer_token') {
      payload.bearer_token = form.bearer_token;
    }
    createMut.mutate(payload);
  };

  const set = (key, val) => setForm(f => ({ ...f, [key]: val }));

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center justify-between px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <div>
          <h1 className="text-lg font-bold">Connections</h1>
          <p className="text-xs text-muted mt-0.5">Manage ServiceNow instances registered for scanning</p>
        </div>
        <button onClick={() => setShowModal(true)} className="px-4 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors">
          + Add Connection
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-7">
        {isLoading ? (
          <div className="text-muted text-sm">Loading...</div>
        ) : isError ? (
          <ErrorState message={error?.message} />
        ) : connections.length === 0 ? (
          <div className="text-center py-20">
            <div className="text-4xl mb-3 opacity-30">⚡</div>
            <p className="text-muted text-sm">No connections yet. Add a ServiceNow instance to get started.</p>
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {connections.map(conn => {
              const badge = AUTH_BADGE[conn.auth_type] || AUTH_BADGE.basic;
              return (
                <div key={conn.id} className="bg-card rounded-xl p-5 border border-white/[0.06] hover:border-accent/40 transition-colors">
                  <div className="flex items-start justify-between mb-3">
                    <div className="w-9 h-9 bg-accent/20 rounded-lg flex items-center justify-center">
                      <svg className="w-4 h-4 text-accent" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <circle cx="12" cy="12" r="3"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14M4.93 4.93a10 10 0 0 0 0 14.14"/>
                      </svg>
                    </div>
                    <div className="flex gap-1.5">
                      <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${badge.cls}`}>{badge.label}</span>
                      <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 border border-green-500/20">Active</span>
                    </div>
                  </div>
                  <div className="font-bold text-sm mb-1">{conn.label}</div>
                  <div className="text-xs text-muted mb-1">{conn.instance_url?.replace('https://', '')}</div>
                  {conn.username && <div className="text-xs text-muted/60 mb-1">User: {conn.username}</div>}
                  <div className="text-xs text-muted/60 mb-4">
                    {conn.last_verified_at ? `Verified ${new Date(conn.last_verified_at).toLocaleDateString()}` : 'Not yet verified'}
                  </div>
                  <div className="flex gap-2 pt-3 border-t border-white/[0.06]">
                    <button
                      onClick={() => verifyMut.mutate(conn.id)}
                      disabled={verifyMut.isPending}
                      className="flex-1 text-xs font-semibold py-1.5 rounded-lg border border-accent/40 text-accent hover:bg-accent/10 transition-colors disabled:opacity-50"
                    >
                      Verify
                    </button>
                    <button
                      onClick={() => { if (window.confirm(`Remove ${conn.label}?`)) deleteMut.mutate(conn.id); }}
                      className="flex-1 text-xs font-semibold py-1.5 rounded-lg border border-red-500/30 text-red-400 hover:bg-red-500/10 transition-colors"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setShowModal(false)}>
          <div className="bg-card rounded-2xl p-6 w-full max-w-md mx-4 border border-white/[0.08]" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold mb-5">Add Connection</h2>
            <form onSubmit={handleSubmit} className="space-y-4">

              {/* Label + Instance URL — always shown */}
              <Field label="Label" placeholder="Acme Production" value={form.label} onChange={v => set('label', v)} />
              <Field label="Instance URL" placeholder="https://acme.service-now.com" value={form.instance_url} onChange={v => set('instance_url', v)} />

              {/* Auth Type Selector */}
              <div>
                <label className="block text-xs font-semibold text-muted mb-1.5">Authentication Method</label>
                <div className="space-y-2">
                  {AUTH_TYPES.map(at => (
                    <label key={at.value} className={`flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${
                      form.auth_type === at.value
                        ? 'border-accent/60 bg-accent/5'
                        : 'border-white/[0.08] hover:border-white/20'
                    }`}>
                      <input
                        type="radio"
                        name="auth_type"
                        value={at.value}
                        checked={form.auth_type === at.value}
                        onChange={() => set('auth_type', at.value)}
                        className="mt-0.5 accent-accent"
                      />
                      <div>
                        <div className="text-xs font-semibold text-white">{at.label}</div>
                        <div className="text-xs text-muted mt-0.5">{at.description}</div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>

              {/* OAuth fields */}
              {['oauth_client_credentials', 'oauth_password'].includes(form.auth_type) && (
                <>
                  <Field label="Client ID" placeholder="OAuth client ID" value={form.client_id} onChange={v => set('client_id', v)} />
                  <Field label="Client Secret" placeholder="OAuth client secret" type="password" value={form.client_secret} onChange={v => set('client_secret', v)} />
                </>
              )}

              {/* Username + Password */}
              {['oauth_password', 'basic'].includes(form.auth_type) && (
                <>
                  <Field label="Username" placeholder="service.account@example.com" value={form.username} onChange={v => set('username', v)} />
                  <Field label="Password" placeholder="Account password" type="password" value={form.password} onChange={v => set('password', v)} />
                </>
              )}

              {/* Bearer Token */}
              {form.auth_type === 'bearer_token' && (
                <Field label="Bearer Token" placeholder="Paste access token or PAT" type="password" value={form.bearer_token} onChange={v => set('bearer_token', v)} />
              )}

              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="flex-1 py-2 rounded-lg text-sm font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">
                  Cancel
                </button>
                <button type="submit" disabled={createMut.isPending} className="flex-1 py-2 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
                  {createMut.isPending ? 'Connecting...' : 'Add Connection'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function Field({ label, placeholder, value, onChange, type = 'text' }) {
  return (
    <div>
      <label className="block text-xs font-semibold text-muted mb-1.5">{label}</label>
      <input
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={e => onChange(e.target.value)}
        required
        className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors"
      />
    </div>
  );
}
