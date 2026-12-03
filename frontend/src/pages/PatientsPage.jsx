import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Edit2, Plus, Search, Trash2, UserPlus } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import api, { extractErrorMessage } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'

const EMPTY_FORM = {
  full_name: '',
  age: '',
  gender: 'Female',
  contact_phone: '',
  contact_email: '',
  address: '',
  medical_history: '',
  assigned_doctor_id: '',
}

export default function PatientsPage() {
  const [patients, setPatients] = useState([])
  const [doctors, setDoctors] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [genderFilter, setGenderFilter] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  const { user } = useAuth()
  const { addToast } = useToast()

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [pRes, dRes] = await Promise.all([
        api.get('/patients', { params: { search: search || undefined, gender: genderFilter || undefined } }),
        api.get('/doctors'),
      ])
      setPatients(pRes.data.patients || [])
      setDoctors(dRes.data.doctors || [])
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load patients.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [search, genderFilter, addToast])

  useEffect(() => {
    loadData()
  }, [loadData])

  const openCreate = () => {
    setEditingId(null)
    setForm(EMPTY_FORM)
    setShowModal(true)
  }

  const openEdit = (p) => {
    setEditingId(p.id)
    setForm({
      full_name: p.full_name || '',
      age: p.age ?? '',
      gender: p.gender || 'Female',
      contact_phone: p.contact_phone || '',
      contact_email: p.contact_email || '',
      address: p.address || '',
      medical_history: p.medical_history || '',
      assigned_doctor_id: p.assigned_doctor_id || '',
    })
    setShowModal(true)
  }

  const handleSave = async (e) => {
    e.preventDefault()
    if (!form.full_name.trim()) {
      addToast('Patient full name is required.', 'error')
      return
    }
    setSaving(true)
    const payload = {
      ...form,
      age: form.age === '' ? null : Number(form.age),
      assigned_doctor_id: form.assigned_doctor_id ? Number(form.assigned_doctor_id) : null,
      is_synthetic: true,
    }
    try {
      if (editingId) {
        await api.put(`/patients/${editingId}`, payload)
        addToast('Patient updated.', 'success')
      } else {
        await api.post('/patients', payload)
        addToast('Patient registered with unique ID.', 'success')
      }
      setShowModal(false)
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to save patient.'), 'error')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (p) => {
    if (!window.confirm(`Delete patient ${p.full_name} (${p.patient_uid})?`)) return
    try {
      await api.delete(`/patients/${p.id}`)
      addToast('Patient deleted.', 'success')
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Delete failed.'), 'error')
    }
  }

  return (
    <Layout title="Patient Management" subtitle="Register synthetic/demo patients, search records & view history">
      <div className="card p-4 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="flex flex-col sm:flex-row gap-2.5 flex-1">
          <div className="relative flex-1 max-w-sm">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              className="input-field pl-9"
              placeholder="Search by name, ID, or email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            className="input-field sm:w-40"
            value={genderFilter}
            onChange={(e) => setGenderFilter(e.target.value)}
          >
            <option value="">All Genders</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
            <option value="other">Other</option>
          </select>
        </div>
        <button onClick={openCreate} className="btn-primary">
          <UserPlus className="w-4 h-4" /> Register Patient
        </button>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <LoadingSpinner label="Loading patients..." />
        ) : patients.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            No matching patients found. Register a new patient to begin.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Patient ID</th>
                  <th className="px-4 py-3">Full Name</th>
                  <th className="px-4 py-3">Age / Gender</th>
                  <th className="px-4 py-3">Assigned Doctor</th>
                  <th className="px-4 py-3">Records</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patients.map((p) => (
                  <tr key={p.id} className="hover:bg-medical-50/40">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-medical-700">
                      <Link to={`/patients/${p.id}`} className="hover:underline">
                        {p.patient_uid}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-medium text-navy-900">
                      <Link to={`/patients/${p.id}`} className="hover:text-medical-600">
                        {p.full_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {p.age ?? 'N/A'} / {p.gender || 'N/A'}
                    </td>
                    <td className="px-4 py-3 text-slate-600">{p.assigned_doctor_name || 'Unassigned'}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {p.lab_reports_count} labs • {p.predictions_count} predictions
                    </td>
                    <td className="px-4 py-3 text-right space-x-2">
                      <Link
                        to={`/patients/${p.id}`}
                        className="text-xs font-semibold text-medical-600 hover:underline"
                      >
                        Profile
                      </Link>
                      <button
                        onClick={() => openEdit(p)}
                        className="p-1.5 text-slate-500 hover:text-medical-600 inline-flex"
                        title="Edit"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      {(user?.role === 'administrator' || user?.role === 'doctor') && (
                        <button
                          onClick={() => handleDelete(p)}
                          className="p-1.5 text-slate-500 hover:text-rose-600 inline-flex"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="card max-w-lg w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <h3 className="text-lg font-bold text-navy-900">
              {editingId ? 'Edit Patient Record' : 'Register New Patient (Demo/Synthetic)'}
            </h3>
            <form onSubmit={handleSave} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
                <input
                  type="text"
                  className="input-field"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Age</label>
                  <input
                    type="number"
                    min={0}
                    max={130}
                    className="input-field"
                    value={form.age}
                    onChange={(e) => setForm({ ...form, age: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Gender</label>
                  <select
                    className="input-field"
                    value={form.gender}
                    onChange={(e) => setForm({ ...form, gender: e.target.value })}
                  >
                    <option value="Female">Female</option>
                    <option value="Male">Male</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Assigned Doctor</label>
                <select
                  className="input-field"
                  value={form.assigned_doctor_id}
                  onChange={(e) => setForm({ ...form, assigned_doctor_id: e.target.value })}
                >
                  <option value="">Unassigned</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.department})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
                  <input
                    type="text"
                    className="input-field"
                    value={form.contact_phone}
                    onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                  <input
                    type="email"
                    className="input-field"
                    value={form.contact_email}
                    onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Medical History Notes</label>
                <textarea
                  rows={3}
                  className="input-field"
                  value={form.medical_history}
                  onChange={(e) => setForm({ ...form, medical_history: e.target.value })}
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  <Plus className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Patient'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </Layout>
  )
}
