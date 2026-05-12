const COLORS = {
  critical: 'bg-red-500/20 text-red-400 border border-red-500/30',
  high: 'bg-orange-500/20 text-orange-400 border border-orange-500/30',
  medium: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
  low: 'bg-green-500/20 text-green-400 border border-green-500/30',
  info: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
};

export default function SeverityBadge({ severity, muted = false }) {
  const cls = muted
    ? 'bg-white/[0.04] text-white/25 border border-white/[0.06]'
    : (COLORS[severity] || COLORS.info);
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold uppercase tracking-wide ${cls}`}>
      {severity}
    </span>
  );
}
