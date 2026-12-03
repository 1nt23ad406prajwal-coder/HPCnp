import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { FlaskConical, ImagePlus, Plus } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import AuthImage from '../components/AuthImage'
import api, { extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

const STANDARD_PARAMS = [
  { key: 'FastingGlucose_mg_dL', label: 'Blood Glucose (Fasting)', unit: 'mg/dL', ref: '70 - 99 mg/dL' },
  { key: 'HbA1c_pct', label: 'HbA1c', unit: '%', ref: '4.0 - 5.6 %' },
  { key: 'BMI_kg_m2', label: 'BMI', unit: 'kg/m2', ref: '18.5 - 24.9 kg/m2' },
  { key: 'SystolicBP_mmHg', label: 'Blood Pressure (Systolic)', unit: 'mmHg', ref: '< 120 mmHg' },
  { key: 'Insulin_uIU_mL', label: 'Insulin', unit: 'uIU/mL', ref: '16 - 166 uIU/mL' },
  { key: 'Age', label: 'Age', unit: 'years', ref: 'Adult >= 18' },
]

export default function LabReportsPage() {
  const [searchParams] = useSearchParams()
  const [reports, setReports] = useState([])
  const [patients, setPatients] = useState([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  const [patientId, setPatientId] = useState(searchParams.get('patient_id') || '')
  const [testDate, setTestDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [testName, setTestName] = useState('Blood Glucose & Metabolic Panel')
  const [values, setValues] = useState({})
  const [customParamName, setCustomParamName] = useState('')
  const [customParamVal, setCustomParamVal] = useState('')
  const [customParamUnit, setCustomParamUnit] = useState('')
  const [imageFilename, setImageFilename] = useState('')
  const [uploadingImage, setUploadingImage] = useState(false)
  const [notes, setNotes] = useState('')

  const { addToast } = useToast()

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [rRes, pRes] = await Promise.all([api.get('/lab-reports'), api.get('/patients')])
      setReports(rRes.data.lab_reports || [])
      const pts = pRes.data.patients || []
      setPatients(pts)
      if (!patientId && pts.length > 0) {
        setPatientId(String(pts[0].id))
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load lab reports.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast, patientId])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleImageUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('image', file)
    setUploadingImage(true)
    try {
      const res = await api.post('/uploads/image', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setImageFilename(res.data.image_filename)
      addToast('Lab report image attached.', 'success')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Image upload failed.'), 'error')
    } finally {
      setUploadingImage(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!patientId) {
      addToast('Please select a patient.', 'error')
      return
    }
    const parameters = {}
    const units = {}
    const reference_ranges = {}

    STANDARD_PARAMS.forEach((p) => {
      const val = values[p.key]
      if (val !== undefined && val !== '') {
        parameters[p.key] = Number(val)
        units[p.key] = p.unit
        reference_ranges[p.key] = p.ref
      }
    })
    if (customParamName.trim() && customParamVal !== '') {
      const k = customParamName.trim()
      parameters[k] = isNaN(Number(customParamVal)) ? customParamVal : Number(customParamVal)
      if (customParamUnit.trim()) units[k] = customParamUnit.trim()
    }

    if (Object.keys(parameters).length === 0) {
      addToast('Enter at least one measured laboratory value (missing values are never invented).', 'error')
      return
    }

    setSubmitting(true)
    try {
      await api.post('/lab-reports', {
        patient_id: Number(patientId),
        test_date: testDate,
        test_name: testName,
        parameters,
        units,
        reference_ranges,
        image_filename: imageFilename || null,
        notes,
      })
      addToast('Laboratory report saved.', 'success')
      setValues({})
      setCustomParamName('')
      setCustomParamVal('')
      setCustomParamUnit('')
      setImageFilename('')
      setNotes('')
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to save lab report.'), 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Layout title="Laboratory Management" subtitle="Record blood test parameters with units & reference ranges">
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5">
          <h3 className="font-bold text-navy-900 flex items-center gap-2 mb-4">
            <FlaskConical className="w-4 h-4 text-medical-600" />
            New Laboratory Report
          </h3>
          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Patient *</label>
              <select
                className="input-field"
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                required
              >
                <option value="">Select patient...</option>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name} ({p.patient_uid})
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Test Date *</label>
                <input
                  type="date"
                  className="input-field"
                  value={testDate}
                  onChange={(e) => setTestDate(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Test Panel Name *</label>
                <input
                  type="text"
                  className="input-field"
                  value={testName}
                  onChange={(e) => setTestName(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="pt-2 border-t border-slate-100 space-y-2.5">
              <p className="text-xs font-semibold text-slate-600">
                Measured Parameters (leave blank if not tested):
              </p>
              {STANDARD_PARAMS.map((param) => (
                <div key={param.key} className="grid grid-cols-12 gap-2 items-center">
                  <div className="col-span-6">
                    <p className="text-xs font-medium text-navy-900">{param.label}</p>
                    <p className="text-[11px] text-slate-400">Ref: {param.ref}</p>
                  </div>
                  <div className="col-span-4">
                    <input
                      type="number"
                      step="any"
                      className="input-field py-1.5 text-xs"
                      placeholder="Value"
                      value={values[param.key] ?? ''}
                      onChange={(e) => setValues({ ...values, [param.key]: e.target.value })}
                    />
                  </div>
                  <div className="col-span-2 text-xs text-slate-500">{param.unit}</div>
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-slate-100">
              <p className="text-xs font-semibold text-slate-600 mb-1.5">Optional Custom Parameter</p>
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="text"
                  className="input-field text-xs"
                  placeholder="Column name"
                  value={customParamName}
                  onChange={(e) => setCustomParamName(e.target.value)}
                />
                <input
                  type="text"
                  className="input-field text-xs"
                  placeholder="Value"
                  value={customParamVal}
                  onChange={(e) => setCustomParamVal(e.target.value)}
                />
                <input
                  type="text"
                  className="input-field text-xs"
                  placeholder="Unit"
                  value={customParamUnit}
                  onChange={(e) => setCustomParamUnit(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1 flex items-center gap-1.5">
                <ImagePlus className="w-3.5 h-3.5 text-medical-600" /> Upload Lab Report Image (optional)
              </label>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/bmp"
                className="input-field text-xs"
                onChange={handleImageUpload}
                disabled={uploadingImage}
              />
              {uploadingImage && <p className="text-[11px] text-medical-600 mt-1">Uploading image...</p>}
              {imageFilename && (
                <div className="mt-2">
                  <AuthImage
                    filename={imageFilename}
                    alt="Uploaded lab attachment"
                    className="max-h-36 rounded-lg border border-slate-200 object-contain"
                  />
                </div>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Optional Notes</label>
              <textarea
                rows={2}
                className="input-field text-xs"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              <Plus className="w-4 h-4" /> {submitting ? 'Saving...' : 'Save Laboratory Report'}
            </button>
          </form>
        </div>

        <div className="card p-5 lg:col-span-7">
          <h3 className="font-bold text-navy-900 mb-4">Laboratory Report History</h3>
          {loading ? (
            <LoadingSpinner label="Loading laboratory reports..." />
          ) : reports.length === 0 ? (
            <p className="text-sm text-slate-400 py-8 text-center">No laboratory reports yet.</p>
          ) : (
            <div className="space-y-3 max-h-[650px] overflow-y-auto pr-1">
              {reports.map((rep) => (
                <div key={rep.id} className="p-4 rounded-xl border border-slate-200 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-bold text-sm text-navy-900">{rep.patient_name}</span>
                      <span className="text-xs font-mono text-medical-700 ml-2">{rep.report_uid}</span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {rep.test_name} • {rep.test_date?.slice(0, 10)}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(rep.parameters || {}).map(([k, v]) => (
                      <span key={k} className="px-2.5 py-1 rounded-lg bg-medical-50 text-xs border border-medical-100">
                        <span className="text-slate-600">{k}:</span>{' '}
                        <strong className="text-navy-900">
                          {v} {rep.units?.[k] || ''}
                        </strong>
                      </span>
                    ))}
                  </div>
                  {rep.image_filename && (
                    <AuthImage
                      filename={rep.image_filename}
                      alt="Lab report scan"
                      className="max-h-40 rounded-lg border border-slate-200 object-contain"
                    />
                  )}
                  {rep.notes && <p className="text-xs text-slate-500 italic">Note: {rep.notes}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Layout>
  )
}
