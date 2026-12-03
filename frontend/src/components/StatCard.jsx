export default function StatCard({ title, value, subtitle, icon: Icon, accent = 'blue' }) {
  const accents = {
    blue: 'bg-medical-50 text-medical-600 border-medical-100',
    navy: 'bg-slate-100 text-navy-800 border-slate-200',
    emerald: 'bg-emerald-50 text-emerald-600 border-emerald-100',
    amber: 'bg-amber-50 text-amber-600 border-amber-100',
  }
  return (
    <div className="card p-5 flex items-start justify-between gap-4 hover:shadow-md transition-shadow">
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{title}</p>
        <p className="text-2xl font-bold text-navy-900 mt-1.5 truncate">{value}</p>
        {subtitle && <p className="text-xs text-slate-500 mt-1 truncate">{subtitle}</p>}
      </div>
      {Icon && (
        <div className={`p-3 rounded-xl border shrink-0 ${accents[accent] || accents.blue}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  )
}
