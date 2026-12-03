import { useCallback, useEffect, useState } from 'react'
import { Building2, Shield, Stethoscope } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import api, { extractErrorMessage } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'

export default function HospitalAdminPage() {
  const [hospitals, setHospitals] = useState([])
  const [doctors, setDoctors] = useState([])
  const [users, setUsers] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [loading, setLoading] = useState(true)

  const [docForm, setDocForm] = useState({ full_name: '', department: 'Endocrinology', specialization: '' })
  const { user } = useAuth()
  const { addToast } = useToast()
  const isAdmin = user?.role === 'administrator'

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const reqs = [api.get('/hospitals'), api.get('/doctors')]
      if (isAdmin) {
        reqs.push(api.get('/users'), api.get('/audit-logs?limit=40'))
      }
      const res = await Promise.all(reqs)
      setHospitals(res[0].data.hospitals || [])
      setDoctors(res[1].data.doctors || [])
      if (isAdmin) {
        setUsers(res[2].data.users || [])
        setAuditLogs(res[3].data.audit_logs || [])
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load hospital administration data.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [isAdmin, addToast])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleAddDoctor = async (e) => {
    e.preventDefault()
    try {
      await api.post('/doctors', {
        ...docForm,
        hospital_id: hospitals[0]?.id,
      })
      addToast('Doctor profile created.', 'success')
      setDocForm({ full_name: '', department: 'Endocrinology', specialization: '' })
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to add doctor.'), 'error')
    }
  }

  const handleRoleChange = async (userId, role) => {
    try {
      await api.put(`/users/${userId}/role`, { role })
      addToast('User role updated.', 'success')
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to update role.'), 'error')
    }
  }

  return (
    <Layout title="Hospital & Role Management" subtitle="Hospital profile, doctors, RBAC accounts & audit logs">
      {loading ? (
        <LoadingSpinner label="Loading hospital administration..." />
      ) : (
        <div className="space-y-5">
          <div className="grid lg:grid-cols-2 gap-5">
            <div className="card p-5 space-y-3">
              <h3 className="font-bold text-navy-900 flex items-center gap-2">
                <Building2 className="w-4 h-4 text-medical-600" /> Hospital Profile
              </h3>
              {hospitals.map((h) => (
                <div key={h.id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm space-y-1">
                  <p className="font-bold text-navy-900">{h.name}</p>
                  <p className="text-xs font-mono text-medical-700">{h.hospital_code}</p>
                  <p className="text-xs text-slate-600">{h.address}</p>
                  <p className="text-xs text-slate-500">
                    {h.contact_email} • {h.contact_phone}
                  </p>
                </div>
              ))}
            </div>

            <div className="card p-5 space-y-3">
              <h3 className="font-bold text-navy-900 flex items-center gap-2">
                <Stethoscope className="w-4 h-4 text-medical-600" /> Doctors Directory ({doctors.length})
              </h3>
              <div className="space-y-2 max-h-52 overflow-y-auto">
                {doctors.map((d) => (
                  <div key={d.id} className="p-3 rounded-lg border border-slate-200 flex justify-between text-xs">
                    <div>
                      <p className="font-bold text-navy-900">{d.full_name}</p>
                      <p className="text-slate-500">{d.department} • {d.specialization || 'General'}</p>
                    </div>
                    <span className="font-mono text-medical-700">{d.doctor_code}</span>
                  </div>
                ))}
              </div>
              {isAdmin && (
                <form onSubmit={handleAddDoctor} className="pt-3 border-t border-slate-100 grid grid-cols-3 gap-2">
                  <input
                    type="text"
                    placeholder="Doctor name"
                    className="input-field text-xs"
                    value={docForm.full_name}
                    onChange={(e) => setDocForm({ ...docForm, full_name: e.target.value })}
                    required
                  />
                  <input
                    type="text"
                    placeholder="Department"
                    className="input-field text-xs"
                    value={docForm.department}
                    onChange={(e) => setDocForm({ ...docForm, department: e.target.value })}
                  />
                  <button type="submit" className="btn-primary text-xs py-1.5">
                    Add Doctor
                  </button>
                </form>
              )}
            </div>
          </div>

          {isAdmin && (
            <div className="grid lg:grid-cols-2 gap-5">
              <div className="card p-5 space-y-3">
                <h3 className="font-bold text-navy-900 flex items-center gap-2">
                  <Shield className="w-4 h-4 text-medical-600" /> Staff Accounts &amp; RBAC
                </h3>
                <div className="space-y-2">
                  {users.map((u) => (
                    <div key={u.id} className="p-3 rounded-lg border border-slate-200 flex items-center justify-between gap-2 text-xs">
                      <div>
                        <p className="font-bold text-navy-900">{u.full_name} (@{u.username})</p>
                        <p className="text-slate-500">{u.email}</p>
                      </div>
                      <select
                        className="input-field w-40 text-xs py-1"
                        value={u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      >
                        <option value="administrator">administrator</option>
                        <option value="doctor">doctor</option>
                        <option value="laboratory_staff">laboratory_staff</option>
                      </select>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card p-5 space-y-3">
                <h3 className="font-bold text-navy-900">Recent Audit Logs</h3>
                <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 text-xs">
                  {auditLogs.map((log) => (
                    <div key={log.id} className="py-2 flex items-start justify-between gap-2">
                      <div>
                        <span className="font-semibold text-navy-900">{log.action}</span>{' '}
                        <span className="text-slate-500">
                          by {log.username || 'system'} ({log.resource_type})
                        </span>
                        {log.details && <p className="text-[11px] text-slate-400">{log.details}</p>}
                      </div>
                      <span className="text-[11px] text-slate-400 shrink-0">
                        {log.created_at?.slice(11, 19)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </Layout>
  )
}
