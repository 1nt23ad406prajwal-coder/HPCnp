import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Activity } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { extractErrorMessage } from '../services/api'

export default function RegisterPage() {
  const [searchParams] = useSearchParams()
  const initialRole = searchParams.get('role') === 'doctor' ? 'doctor' : 'user'
  const [form, setForm] = useState({
    full_name: '',
    username: '',
    email: '',
    password: '',
    role: initialRole,
    department: 'Endocrinology',
  })
  const [submitting, setSubmitting] = useState(false)
  const { register } = useAuth()
  const { addToast } = useToast()
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (form.password.length < 6) {
      addToast('Password must be at least 6 characters.', 'error')
      return
    }
    setSubmitting(true)
    try {
      const created = await register(form)
      addToast('Account created and signed in.', 'success')
      navigate(created.role === 'doctor' ? '/consultations' : '/predict')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Registration failed.'), 'error')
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
          <p className="text-sm text-slate-600 mt-1">Staff Account Registration</p>
        </div>

        <div className="card p-6 sm:p-8 shadow-md">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                className="input-field"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Username</label>
              <input
                type="text"
                className="input-field"
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                className="input-field"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Role</label>
              <select
                className="input-field"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="user">User</option>
                <option value="doctor">Doctor</option>
              </select>
            </div>
            {form.role === 'doctor' && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                <input
                  type="text"
                  className="input-field"
                  value={form.department}
                  onChange={(e) => setForm({ ...form, department: e.target.value })}
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
              <input
                type="password"
                className="input-field"
                minLength={6}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                required
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? 'Creating Account...' : 'Create Account'}
            </button>
          </form>

          <p className="text-center text-xs text-slate-600 mt-4">
            Already registered?{' '}
            <Link to="/login" className="text-medical-600 font-semibold hover:underline">
              Sign In
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
