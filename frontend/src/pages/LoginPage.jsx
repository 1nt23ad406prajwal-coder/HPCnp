import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Activity, Lock, Stethoscope, User } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { extractErrorMessage } from '../services/api'
import MedicalDisclaimer from '../components/MedicalDisclaimer'

const PORTALS = {
  user: {
    title: 'User Login Portal',
    subtitle: 'Upload your health details, check diabetes risk, get reduction advice & doctor referrals',
    demoLabel: 'Fill Demo User',
    demoUser: 'user_demo',
    demoPass: 'UserPass123!',
  },
  doctor: {
    title: 'Doctor Login Portal',
    subtitle: 'Review escalated high-risk cases, manage datasets/models & HPC benchmarks',
    demoLabel: 'Fill Demo Doctor',
    demoUser: 'dr_sharma',
    demoPass: 'DoctorPass123!',
  },
}

export default function LoginPage() {
  const { portalType } = useParams()
  const [portal, setPortal] = useState(portalType === 'doctor' ? 'doctor' : 'user')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const { login } = useAuth()
  const { addToast } = useToast()
  const navigate = useNavigate()

  useEffect(() => {
    if (portalType === 'doctor' || portalType === 'user') {
      setPortal(portalType)
    }
  }, [portalType])

  const cfg = PORTALS[portal]

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      addToast('Please enter both username/email and password.', 'error')
      return
    }
    setSubmitting(true)
    try {
      const signedIn = await login({
        username: username.trim(),
        password,
        expected_role: portal,
      })
      addToast(`Signed in as ${signedIn.role}.`, 'success')
      navigate(signedIn.role === 'doctor' ? '/consultations' : '/predict')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Login failed.'), 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-100 via-medical-50 to-slate-100 flex flex-col justify-center items-center p-4">
      <div className="max-w-md w-full space-y-5">
        <div className="text-center">
          <Link to="/" className="inline-flex items-center gap-2 text-navy-900 font-bold text-2xl">
            <Activity className="w-7 h-7 text-medical-600" />
            GlucoHPC
          </Link>
          <p className="text-sm font-semibold text-navy-900 mt-1">{cfg.title}</p>
          <p className="text-xs text-slate-600 mt-0.5">{cfg.subtitle}</p>
        </div>

        <div className="card p-6 sm:p-7 shadow-md space-y-5">
          <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-slate-100 border border-slate-200">
            <button
              type="button"
              onClick={() => {
                setPortal('user')
                setUsername('')
                setPassword('')
              }}
              className={`flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-bold transition ${
                portal === 'user'
                  ? 'bg-medical-600 text-white shadow-sm'
                  : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              <User className="w-3.5 h-3.5" /> User Login
            </button>
            <button
              type="button"
              onClick={() => {
                setPortal('doctor')
                setUsername('')
                setPassword('')
              }}
              className={`flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-bold transition ${
                portal === 'doctor'
                  ? 'bg-navy-900 text-white shadow-sm'
                  : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              <Stethoscope className="w-3.5 h-3.5" /> Doctor Login
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Username or Email
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  className="input-field pl-9"
                  placeholder={portal === 'doctor' ? 'Doctor username or email' : 'Your username or email'}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="password"
                  className="input-field pl-9"
                  placeholder="Enter password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className={portal === 'doctor' ? 'btn-navy w-full' : 'btn-primary w-full'}
            >
              {submitting ? 'Signing in...' : `Sign In to ${portal === 'doctor' ? 'Doctor' : 'User'} Portal`}
            </button>
          </form>

          <div className="pt-3 border-t border-slate-200 flex items-center justify-between gap-2">
            <span className="text-xs text-slate-500">Demo {portal} credentials:</span>
            <button
              type="button"
              onClick={() => {
                setUsername(cfg.demoUser)
                setPassword(cfg.demoPass)
              }}
              className="px-3 py-1.5 rounded-lg border border-slate-200 hover:border-medical-500 hover:bg-medical-50 text-xs font-semibold text-slate-700 transition"
            >
              {cfg.demoLabel}
            </button>
          </div>

          <p className="text-center text-xs text-slate-600">
            New {portal === 'doctor' ? 'doctor' : 'user'}?{' '}
            <Link
              to={`/register?role=${portal}`}
              className="text-medical-600 font-semibold hover:underline"
            >
              Create a {portal === 'doctor' ? 'Doctor' : 'User'} account
            </Link>
          </p>
        </div>

        <MedicalDisclaimer compact />
      </div>
    </div>
  )
}
