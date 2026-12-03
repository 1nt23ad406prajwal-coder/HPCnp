import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  BrainCircuit,
  Building2,
  Cpu,
  Database,
  FileSpreadsheet,
  FlaskConical,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import MedicalDisclaimer from './MedicalDisclaimer'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['user', 'doctor'] },
  { to: '/patients', label: 'Patients / Profiles', icon: Users, roles: ['user', 'doctor'] },
  { to: '/lab-reports', label: 'Lab Reports', icon: FlaskConical, roles: ['user', 'doctor'] },
  { to: '/datasets', label: 'Datasets', icon: Database, roles: ['doctor'] },
  { to: '/models', label: 'ML Models', icon: BrainCircuit, roles: ['doctor'] },
  { to: '/predict', label: 'Risk Prediction', icon: Activity, roles: ['user', 'doctor'] },
  { to: '/consultations', label: 'Consultations', icon: Stethoscope, roles: ['doctor'] },
  { to: '/predictions', label: 'Prediction History', icon: History, roles: ['user', 'doctor'] },
  { to: '/hpc', label: 'HPC Benchmarks', icon: Cpu, roles: ['doctor'] },
  { to: '/analytics', label: 'Analytics', icon: BarChart3, roles: ['user', 'doctor'] },
  { to: '/hospital', label: 'Hospital & Doctors', icon: Building2, roles: ['doctor'] },
]

export default function Layout({ children, title, subtitle }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    const role = user?.role === 'doctor' ? 'doctor' : 'user'
    await logout()
    navigate(`/login/${role}`)
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-navy-900 text-slate-200">
      <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-medical-600 flex items-center justify-center text-white shadow">
            <FileSpreadsheet className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold text-white leading-tight">GlucoHPC</h1>
            <p className="text-[11px] text-medical-200/80">Diabetes Risk AI</p>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden text-slate-400 hover:text-white"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.filter((item) => !item.roles || item.roles.includes(user?.role)).map(
          ({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-medical-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-white/10 hover:text-white'
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-white/10 bg-navy-800/70">
        <div className="flex items-center gap-2.5 mb-3">
          <div className="w-8 h-8 rounded-full bg-medical-600/30 border border-medical-500/40 flex items-center justify-center text-medical-200 text-xs font-bold uppercase">
            {(user?.full_name || user?.username || 'U').slice(0, 2)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name || user?.username}</p>
            <p className="text-[11px] text-medical-200 flex items-center gap-1 capitalize">
              <ShieldCheck className="w-3 h-3" />
              {(user?.role || '').replace('_', ' ')}
            </p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-white/10 hover:bg-rose-600/80 text-xs font-medium text-white transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-slate-900/50" onClick={() => setSidebarOpen(false)} />
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200 px-4 sm:px-6 py-3.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <h2 className="text-lg font-bold text-navy-900 truncate">{title}</h2>
              {subtitle && <p className="text-xs text-slate-500 truncate">{subtitle}</p>}
            </div>
          </div>
          <div className="flex items-center gap-2.5 shrink-0">
            <span className="hidden md:inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
              Clinical AI &amp; HPC Live
            </span>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-600 hover:text-white text-rose-700 text-xs font-semibold transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" />
              Logout
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 space-y-5 max-w-7xl w-full mx-auto">
          <MedicalDisclaimer compact />
          {children}
        </main>
      </div>
    </div>
  )
}
