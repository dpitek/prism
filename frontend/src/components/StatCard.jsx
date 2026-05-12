export default function StatCard({ title, value, sub, iconBg, icon }) {
  return (
    <div className="bg-card rounded-xl p-5 flex items-center gap-4">
      {icon && (
        <div className={`w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0 ${iconBg || 'bg-accent/20'}`}>
          {icon}
        </div>
      )}
      <div>
        <div className="text-2xl font-extrabold leading-none mb-1">{value}</div>
        <div className="text-sm text-muted font-medium">{title}</div>
        {sub && <div className="text-xs text-muted/70 mt-1">{sub}</div>}
      </div>
    </div>
  );
}
