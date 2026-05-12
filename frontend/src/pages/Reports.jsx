import { useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { api } from '../api';
import ErrorState from '../components/ErrorState';
import SeverityBadge from '../components/SeverityBadge';
import StatCard from '../components/StatCard';

const SEV_ORDER = ['critical', 'high', 'medium', 'low', 'info'];

// Persist the last-used author name across sessions
function useAuthor() {
  const [author, setAuthor] = useState(
    () => localStorage.getItem('prism_author') || ''
  );
  const save = (v) => { setAuthor(v); localStorage.setItem('prism_author', v); };
  return [author, save];
}

function relativeTime(iso) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString();
}

// ─── Note entry (read mode) ──────────────────────────────────────────────────

function NoteEntry({ note, scanId, onEdited }) {
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState(note.content);
  const [showHistory, setShowHistory] = useState(false);
  const [author, saveAuthor] = useAuthor();
  const isEdited = note.version > 1;

  const editMut = useMutation({
    mutationFn: (data) => api.notes.edit(scanId, note.thread_id, data),
    onSuccess: () => { setEditing(false); onEdited(); toast.success('Note updated'); },
    onError: () => toast.error('Failed to update note'),
  });

  const handleEdit = (e) => {
    e.preventDefault();
    if (!editContent.trim()) return;
    editMut.mutate({ content: editContent.trim(), author });
  };

  return (
    <div className="bg-surface rounded-lg px-4 py-3 border border-white/[0.06] group">
      <div className="flex items-start gap-3">
        {/* Author avatar */}
        <div className="w-7 h-7 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-[10px] font-bold flex-shrink-0 mt-0.5">
          {note.author.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase()}
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <span className="text-xs font-semibold text-white/80">{note.author}</span>
            <span className="text-white/30 text-[10px]">·</span>
            <span className="text-[10px] text-white/40" title={new Date(note.created_at).toLocaleString()}>
              {relativeTime(note.created_at)}
            </span>
            {isEdited && (
              <>
                <span className="text-white/30 text-[10px]">·</span>
                <button
                  onClick={() => setShowHistory(h => !h)}
                  className="text-[10px] text-white/40 hover:text-accent transition-colors"
                >
                  edited v{note.version} {showHistory ? '▲' : '▼'}
                </button>
              </>
            )}
          </div>

          {editing ? (
            <form onSubmit={handleEdit} className="space-y-2">
              <textarea
                value={editContent}
                onChange={e => setEditContent(e.target.value)}
                rows={3}
                autoFocus
                className="w-full bg-card border border-white/[0.12] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-accent transition-colors resize-y"
              />
              <div className="flex gap-2">
                <button type="submit" disabled={editMut.isPending}
                  className="px-3 py-1 rounded-lg text-xs font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
                  {editMut.isPending ? 'Saving…' : 'Save'}
                </button>
                <button type="button" onClick={() => { setEditing(false); setEditContent(note.content); }}
                  className="px-3 py-1 rounded-lg text-xs font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <p className="text-sm text-white/80 whitespace-pre-wrap leading-relaxed">{note.content}</p>
          )}

          {/* History trail */}
          {showHistory && note.history?.length > 0 && (
            <div className="mt-2 pl-3 border-l border-white/[0.08] space-y-2">
              {[...note.history].reverse().map(h => (
                <div key={h.id} className="text-[11px] text-white/40">
                  <span className="font-semibold text-white/50">{h.author}</span>
                  {' · '}
                  <span title={new Date(h.created_at).toLocaleString()}>{relativeTime(h.created_at)}</span>
                  {' · v'}{h.version}
                  <p className="mt-0.5 text-white/30 line-clamp-2">{h.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Edit button — shows on hover */}
        {!editing && (
          <button
            onClick={() => { setEditing(true); setEditContent(note.content); }}
            className="opacity-0 group-hover:opacity-100 transition-opacity text-[10px] text-muted hover:text-white px-2 py-0.5 rounded border border-white/[0.08] hover:border-white/20 flex-shrink-0"
          >
            Edit
          </button>
        )}
      </div>
    </div>
  );
}

// ─── Add note form ───────────────────────────────────────────────────────────

function AddNoteForm({ scanId, noteType, findingIndex, findingTitle, onCreated, compact = false }) {
  const [open, setOpen] = useState(false);
  const [content, setContent] = useState('');
  const [author, saveAuthor] = useAuthor();

  const createMut = useMutation({
    mutationFn: (data) => api.notes.create(scanId, data),
    onSuccess: () => {
      setContent('');
      setOpen(false);
      onCreated();
      toast.success('Note added');
    },
    onError: () => toast.error('Failed to add note'),
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!content.trim()) return;
    createMut.mutate({
      content: content.trim(),
      author,
      note_type: noteType,
      finding_index: findingIndex ?? null,
      finding_title: findingTitle ?? '',
    });
  };

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className={`text-xs font-semibold text-muted hover:text-accent transition-colors flex items-center gap-1 ${compact ? '' : 'mt-1'}`}
      >
        <span>+</span> Add note
      </button>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-2 mt-2">
      <textarea
        value={content}
        onChange={e => setContent(e.target.value)}
        placeholder={noteType === 'finding' ? 'Analyst note on this finding…' : 'Scan-level note or observation…'}
        rows={compact ? 3 : 4}
        autoFocus
        className="w-full bg-surface border border-white/[0.1] rounded-lg px-3 py-2 text-sm text-white placeholder-muted focus:outline-none focus:border-accent transition-colors resize-y"
      />
      <div className="flex items-center gap-2 flex-wrap">
        <input
          value={author}
          onChange={e => saveAuthor(e.target.value)}
          placeholder="Your name (saved locally)"
          className="bg-surface border border-white/[0.1] rounded-lg px-2.5 py-1.5 text-xs text-white placeholder-muted focus:outline-none focus:border-accent transition-colors w-36"
        />
        <button type="submit" disabled={createMut.isPending || !content.trim()}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-accent text-white hover:bg-accent/90 transition-colors disabled:opacity-50">
          {createMut.isPending ? 'Saving…' : 'Save note'}
        </button>
        <button type="button" onClick={() => { setOpen(false); setContent(''); }}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">
          Cancel
        </button>
      </div>
    </form>
  );
}

// ─── Scan-level notes panel ──────────────────────────────────────────────────

function ScanNotesPanel({ scanId, notes, onMutated }) {
  const scanNotes = (notes || []).filter(n => n.note_type === 'scan');

  return (
    <div className="bg-card rounded-xl p-5 mb-6">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-muted">
          Analyst Notes {scanNotes.length > 0 && <span className="text-white/50 normal-case tracking-normal font-normal">({scanNotes.length})</span>}
        </h2>
      </div>

      <div className="space-y-2">
        {scanNotes.map(note => (
          <NoteEntry key={note.thread_id} note={note} scanId={scanId} onEdited={onMutated} />
        ))}
      </div>

      <div className={scanNotes.length > 0 ? 'mt-3' : ''}>
        <AddNoteForm
          scanId={scanId}
          noteType="scan"
          onCreated={onMutated}
        />
      </div>
    </div>
  );
}

// ─── Report list view ────────────────────────────────────────────────────────

function ReportList() {
  const [activeConn, setActiveConn] = useState('');
  const { data: connections = [] } = useQuery({ queryKey: ['connections'], queryFn: api.connections.list });
  const { data: reports = [], isLoading, isError, error } = useQuery({
    queryKey: ['reports', activeConn],
    queryFn: () => api.reports.list(activeConn || undefined),
  });
  const { data: trends = [] } = useQuery({
    queryKey: ['trends', activeConn],
    queryFn: () => api.reports.trends(activeConn ? { connection_id: activeConn, days: 60 } : { days: 60 }),
  });

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center justify-between px-7 py-4 border-b border-white/[0.06] flex-shrink-0">
        <div>
          <h1 className="text-lg font-bold">Reports</h1>
          <p className="text-xs text-muted mt-0.5">All scan results and findings</p>
        </div>
        <select value={activeConn} onChange={e => setActiveConn(e.target.value)}
          className="bg-surface border border-white/[0.1] rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-accent transition-colors">
          <option value="">All Instances</option>
          {connections.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select>
      </div>

      <div className="flex-1 overflow-y-auto p-7">
        {trends.length > 1 && (
          <div className="bg-card rounded-xl p-5 mb-6">
            <h2 className="text-xs font-semibold uppercase tracking-widest text-muted mb-4">Finding Trends — Last 60 Days</h2>
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={trends} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                <defs>
                  {[['critical','#ef4444'],['high','#f97316'],['medium','#eab308'],['low','#22c55e']].map(([k,c]) => (
                    <linearGradient key={k} id={`g_${k}`} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={c} stopOpacity={0.3} />
                      <stop offset="95%" stopColor={c} stopOpacity={0} />
                    </linearGradient>
                  ))}
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 10 }} />
                <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#1a2e45', border: '1px solid rgba(255,255,255,0.08)', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11, paddingTop: 8 }} />
                <Area type="monotone" dataKey="critical" stroke="#ef4444" fill="url(#g_critical)" strokeWidth={2} />
                <Area type="monotone" dataKey="high" stroke="#f97316" fill="url(#g_high)" strokeWidth={2} />
                <Area type="monotone" dataKey="medium" stroke="#eab308" fill="url(#g_medium)" strokeWidth={2} />
                <Area type="monotone" dataKey="low" stroke="#22c55e" fill="url(#g_low)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}

        {isLoading ? (
          <div className="text-muted text-sm">Loading...</div>
        ) : isError ? (
          <ErrorState message={error?.message} />
        ) : reports.length === 0 ? (
          <div className="text-center py-20 text-muted text-sm">No reports yet. <Link to="/scans" className="text-accent no-underline">Run a scan →</Link></div>
        ) : (
          <div className="bg-card rounded-xl overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/[0.06]">
                  {['Instance', 'Critical', 'High', 'Medium', 'Low', 'Total', 'Date', 'Actions'].map(h => (
                    <th key={h} className="px-4 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-wide">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {reports.map(r => (
                  <tr key={r.id} className="border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors">
                    <td className="px-4 py-3"><div className="text-sm font-semibold">{r.label}</div><div className="text-xs text-muted">{r.instance_url?.replace('https://', '')}</div></td>
                    <td className="px-4 py-3 text-sm font-bold text-red-400">{r.critical || 0}</td>
                    <td className="px-4 py-3 text-sm font-bold text-orange-400">{r.high || 0}</td>
                    <td className="px-4 py-3 text-sm font-bold text-yellow-400">{r.medium || 0}</td>
                    <td className="px-4 py-3 text-sm font-bold text-green-400">{r.low || 0}</td>
                    <td className="px-4 py-3 text-sm font-bold">{r.total_findings || 0}</td>
                    <td className="px-4 py-3 text-xs text-muted">{new Date(r.created_at).toLocaleDateString()}</td>
                    <td className="px-4 py-3">
                      <Link to={`/reports/${r.id}`} className="text-xs text-accent font-semibold no-underline hover:text-accent/80 mr-3">View</Link>
                      <DownloadMdButton scanId={r.id} label={r.label} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function DownloadMdButton({ scanId, label }) {
  const [loading, setLoading] = useState(false);
  const download = async () => {
    setLoading(true);
    try {
      const md = await api.reports.markdown(scanId);
      const blob = new Blob([md], { type: 'text/markdown' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `prism-report-${label.replace(/\s+/g, '-').toLowerCase()}-${scanId.slice(0, 8)}.md`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error('Failed to download report');
    } finally {
      setLoading(false);
    }
  };
  return (
    <button onClick={download} disabled={loading} className="text-xs text-muted font-semibold hover:text-white transition-colors disabled:opacity-50">
      {loading ? '...' : 'MD'}
    </button>
  );
}

// ─── Platform baseline section (collapsed by default) ────────────────────────

function PlatformBaselineSection({ findings }) {
  const [expanded, setExpanded] = useState(false);
  if (!findings.length) return null;

  const totalRecords = findings.reduce((sum, f) => sum + (f.count || 0), 0);

  return (
    <div className="mb-5">
      <button
        onClick={() => setExpanded(e => !e)}
        className="w-full flex items-center justify-between px-4 py-3 bg-card rounded-xl border border-white/[0.04] hover:border-white/[0.08] transition-colors group"
      >
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold uppercase tracking-widest text-white/30">Platform Baseline</span>
          <span className="text-[10px] px-2 py-0.5 rounded-full bg-white/[0.05] text-white/40 border border-white/[0.06] font-medium">
            {findings.length} finding{findings.length !== 1 ? 's' : ''} · {totalRecords} records — OOB only
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-white/20 group-hover:text-white/40 transition-colors">
            ServiceNow ships these — informational only
          </span>
          <span className="text-white/30 text-xs">{expanded ? '▲' : '▼'}</span>
        </div>
      </button>

      {expanded && (
        <div className="mt-2 bg-card/50 rounded-xl overflow-hidden border border-white/[0.04]">
          {findings.map((finding, i) => (
            <div key={i} className="border-b border-white/[0.04] last:border-b-0 px-5 py-3">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex-shrink-0">
                  <SeverityBadge severity={finding.severity} muted />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-xs font-semibold text-white/40 mb-0.5">{finding.title}</div>
                  <div className="text-[11px] text-white/25 line-clamp-2">{finding.description}</div>
                </div>
                <span className="text-[10px] text-white/25 flex-shrink-0 mt-0.5">{finding.count} records</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Report detail view ──────────────────────────────────────────────────────

function ReportDetail({ scanId }) {
  const qc = useQueryClient();

  const { data: report, isLoading } = useQuery({
    queryKey: ['report', scanId],
    queryFn: () => api.reports.get(scanId),
  });

  const { data: notes = [] } = useQuery({
    queryKey: ['notes', scanId],
    queryFn: () => api.notes.list(scanId, true),
    enabled: !!scanId,
  });

  const invalidateNotes = useCallback(() => {
    qc.invalidateQueries({ queryKey: ['notes', scanId] });
  }, [qc, scanId]);

  const handlePrint = () => window.print();

  const handleDownloadMd = async () => {
    if (!report) return;
    try {
      const md = await api.reports.markdown(scanId);
      const blob = new Blob([md], { type: 'text/markdown' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `prism-report-${report.label.replace(/\s+/g, '-').toLowerCase()}-${scanId.slice(0, 8)}.md`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error('Failed to download');
    }
  };

  if (isLoading) return <div className="flex-1 flex items-center justify-center text-muted text-sm">Loading report...</div>;
  if (!report) return <div className="flex-1 flex items-center justify-center text-red-400 text-sm">Report not found</div>;

  // Two-tier split
  const customerFindings = [];
  const platformFindings = [];
  for (const [i, f] of (report.findings || []).entries()) {
    if (f.origin === 'platform') {
      platformFindings.push(f);
    } else {
      customerFindings.push({ finding: f, index: i });
    }
  }

  const customerGrouped = {};
  for (const { finding, index } of customerFindings) {
    if (!customerGrouped[finding.severity]) customerGrouped[finding.severity] = [];
    customerGrouped[finding.severity].push({ finding, index });
  }

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center justify-between px-7 py-4 border-b border-white/[0.06] flex-shrink-0 print:hidden">
        <div>
          <div className="flex items-center gap-2 mb-0.5">
            <Link to="/reports" className="text-xs text-muted no-underline hover:text-white">Reports</Link>
            <span className="text-muted text-xs">/</span>
            <span className="text-xs text-white">{report.label}</span>
          </div>
          <h1 className="text-lg font-bold">{report.label}</h1>
          <p className="text-xs text-muted mt-0.5">{report.instance_url} · {new Date(report.created_at).toLocaleString()}</p>
        </div>
        <div className="flex gap-2">
          <button onClick={handleDownloadMd} className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-white/[0.1] text-muted hover:text-white transition-colors">↓ MD</button>
          <button onClick={handlePrint} className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-accent text-white hover:bg-accent/90 transition-colors">⎙ PDF</button>
        </div>
      </div>

      <div className="hidden print:block px-8 py-6">
        <h1 className="text-2xl font-bold">Prism Platform Analysis Report</h1>
        <p className="text-sm text-gray-600 mt-1">{report.instance_url} · {new Date(report.created_at).toLocaleString()}</p>
      </div>

      <div className="flex-1 overflow-y-auto p-7 print:overflow-visible print:p-8">
        {/* Stats row — customer findings only */}
        <div className="grid grid-cols-4 gap-4 mb-1">
          <StatCard title="Critical" value={<span className="text-red-400">{report.critical}</span>} iconBg="bg-red-500/20" />
          <StatCard title="High" value={<span className="text-orange-400">{report.high}</span>} iconBg="bg-orange-500/20" />
          <StatCard title="Medium" value={<span className="text-yellow-400">{report.medium}</span>} iconBg="bg-yellow-500/20" />
          <StatCard title="Low" value={<span className="text-green-400">{report.low}</span>} iconBg="bg-green-500/20" />
        </div>
        <p className="text-[10px] text-white/20 mb-5 px-1">Customer customizations only · platform baseline shown separately below</p>

        {/* Scan-level notes */}
        <ScanNotesPanel scanId={scanId} notes={notes} onMutated={invalidateNotes} />

        {/* Customer findings section header */}
        {customerFindings.length > 0 && (
          <div className="flex items-center gap-2 mb-3 px-1">
            <h2 className="text-xs font-semibold uppercase tracking-widest text-white/50">Customer Findings</h2>
            <span className="text-[10px] text-white/30">{customerFindings.length} total</span>
          </div>
        )}

        {/* Customer findings grouped by severity */}
        {SEV_ORDER.map(sev => {
          const items = customerGrouped[sev];
          if (!items?.length) return null;
          return (
            <div key={sev} className="mb-5">
              <h2 className="text-xs font-semibold uppercase tracking-widest text-muted mb-2 px-1">{sev}</h2>
              <div className="bg-card rounded-xl overflow-hidden">
                {items.map(({ finding, index }) => (
                  <FindingRow
                    key={index}
                    finding={finding}
                    findingIndex={index}
                    scanId={scanId}
                    notes={notes.filter(n => n.note_type === 'finding' && n.finding_index === index)}
                    onNoteMutated={invalidateNotes}
                  />
                ))}
              </div>
            </div>
          );
        })}

        {customerFindings.length === 0 && (
          <div className="bg-card rounded-xl px-5 py-8 text-center text-muted text-sm mb-5">
            No customer-origin findings detected
          </div>
        )}

        {/* Platform baseline — collapsed, muted */}
        <PlatformBaselineSection findings={platformFindings} />
      </div>
    </div>
  );
}

// ─── Individual finding row ──────────────────────────────────────────────────

function FindingRow({ finding, findingIndex, scanId, notes = [], onNoteMutated }) {
  const [expanded, setExpanded] = useState(false);
  const preview = finding.affected_records?.slice(0, 5) || [];
  const hasMore = (finding.count || 0) > 5;
  const noteCount = notes.length;

  return (
    <div className="border-b border-white/[0.05] last:border-b-0">
      <div className="flex items-start gap-3 px-5 py-4 cursor-pointer hover:bg-white/[0.02] transition-colors"
        onClick={() => setExpanded(e => !e)}>
        <div className="mt-1 flex-shrink-0"><SeverityBadge severity={finding.severity} /></div>
        <div className="flex-1 min-w-0">
          <div className="text-sm font-semibold mb-0.5">{finding.title}</div>
          <div className="text-xs text-muted">{finding.description}</div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          {noteCount > 0 && (
            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-accent/20 text-accent border border-accent/30 font-semibold">
              {noteCount} note{noteCount !== 1 ? 's' : ''}
            </span>
          )}
          <div className="text-muted text-xs">{expanded ? '▲' : '▼'}</div>
        </div>
      </div>

      {expanded && (
        <div className="px-5 pb-5 pt-0 ml-[88px] space-y-3">
          {finding.remediation && (
            <div>
              <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Remediation</div>
              <div className="text-sm text-white/80">{finding.remediation}</div>
            </div>
          )}
          {finding.fix_steps?.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Fix Steps</div>
              <ol className="space-y-1.5">
                {finding.fix_steps.map((step, i) => (
                  <li key={i} className="text-sm text-white/80 flex gap-2">
                    <span className="text-accent font-bold flex-shrink-0 w-4">{i + 1}.</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
          {finding.reference_url && (
            <div>
              <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Reference</div>
              <a href={finding.reference_url} target="_blank" rel="noopener noreferrer"
                className="text-xs text-accent hover:text-accent/80 break-all">{finding.reference_url}</a>
            </div>
          )}
          {finding.ai_products_blocked?.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">AI Products Blocked</div>
              <div className="flex flex-wrap gap-1.5">
                {finding.ai_products_blocked.map(p => (
                  <span key={p} className="text-xs px-2 py-0.5 rounded bg-red-500/10 text-red-300 border border-red-500/20">{p}</span>
                ))}
              </div>
            </div>
          )}
          {preview.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-1">Affected Records ({finding.count})</div>
              <div className="space-y-1">
                {preview.map((r, i) => <div key={i} className="text-xs font-mono bg-surface px-2 py-1 rounded text-white/70">{r}</div>)}
                {hasMore && <div className="text-xs text-muted italic">+{finding.count - 5} more</div>}
              </div>
            </div>
          )}

          {/* Finding-level notes */}
          <div className="pt-2 border-t border-white/[0.06]">
            <div className="text-xs font-semibold text-muted uppercase tracking-wide mb-2">Notes</div>
            <div className="space-y-2">
              {notes.map(note => (
                <NoteEntry key={note.thread_id} note={note} scanId={scanId} onEdited={onNoteMutated} />
              ))}
            </div>
            <AddNoteForm
              scanId={scanId}
              noteType="finding"
              findingIndex={findingIndex}
              findingTitle={finding.title}
              onCreated={onNoteMutated}
              compact
            />
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Page root ───────────────────────────────────────────────────────────────

export default function Reports() {
  const { scanId } = useParams();
  return scanId ? <ReportDetail scanId={scanId} /> : <ReportList />;
}
