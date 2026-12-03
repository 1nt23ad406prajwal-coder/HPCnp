import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, Lock, User } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { extractErrorMessage } from '../services/api'
import MedicalDisclaimer from '../components/MedicalDisclaimer'

const DEMO_ACCOUNTS = [
  { label: 'Admin', username: 'admin', password: 'AdminPass123!' },
  { label: 'Doctor', username: 'dr_sharma', password: 'DoctorPass123!' },
  { label: 'Lab Staff', username: 'lab_tech', password: 'LabPass123!' },
]

export default function LoginPage() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const { login } = useAuth()
  const { addToast } = useToast()
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      addToast('Please enter both username/email and password.', 'error')
      return
    }
    setSubmitting(true)
    try {
      await login({ username: username.trim(), password })
      addToast('Signed in successfully.', 'success')
      navigate('/dashboard')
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
          <p className="text-sm text-slate-600 mt-1">Sign in to the Clinical AI &amp; HPC Portal</p>
        </div>

        <div className="card p-6 sm:p-8 shadow-md space-y-5">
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
                  placeholder="Enter username or email"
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

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="pt-3 border-t border-slate-200">
            <p className="text-xs font-semibold text-slate-500 mb-2">
              Local Demo Credentials (Seeded):
            </p>
            <div className="grid grid-cols-3 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.label}
                  type="button"
                  onClick={() => {
                    setUsername(acc.username)
                    setPassword(acc.password)
                  }}
                  className="px-2 py-1.5 rounded-lg border border-slate-200 hover:border-medical-500 hover:bg-medical-50 text-xs font-medium text-slate-700 transition"
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>

          <p className="text-center text-xs text-slate-600">
            Need a staff account?{' '}
            <Link to="/register" className="text-medical-600 font-semibold hover:underline">
              Register here
            </Link>
          </p>
        </div>

        <MedicalDisclaimer compact />
      </div>
    </div>
  )
}
