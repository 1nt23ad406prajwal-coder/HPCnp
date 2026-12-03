import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Download,
  ImagePlus,
  Lightbulb,
  Sparkles,
  Stethoscope,
} from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import AuthImage from '../components/AuthImage'
import ShapContributionChart from '../charts/ShapContributionChart'
import api, { downloadPredictionReportPdf, extractErrorMessage } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'

export default function PredictPage() {
  const [searchParams] = useSearchParams()
  const { user } = useAuth()
  const [patients, setPatients] = useState([])
  const [models, setModels] = useState([])
  const [doctors, setDoctors] = useState([])
  const [labReports, setLabReports] = useState([])

  const [selectedPatientId, setSelectedPatientId] = useState(searchParams.get('patient_id') || '')
  const [selectedLabReportId, setSelectedLabReportId] = useState('')
  const [selectedModelId, setSelectedModelId] = useState('')
  const [preferredDoctorId, setPreferredDoctorId] = useState('')

  const [userDetails, setUserDetails] = useState({
    full_name: '',
    age: '',
    gender: 'Female',
    contact_phone: '',
    medical_history: '',
  })

  const [featureValues, setFeatureValues] = useState({})
  const [imageFilename, setImageFilename] = useState('')
  const [uploadingImage, setUploadingImage] = useState(false)
  const [predictionResult, setPredictionResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [escalating, setEscalating] = useState(false)

  const { addToast } = useToast()

  const loadInitial = useCallback(async () => {
    setLoading(true)
    try {
      const [pRes, mRes, dRes] = await Promise.all([
        api.get('/patients'),
        api.get('/models'),
        api.get('/doctors'),
      ])
      const pts = pRes.data.patients || []
      const mdls = mRes.data.models || []
      const docs = dRes.data.doctors || []
      setPatients(pts)
      setModels(mdls)
      setDoctors(docs)

      const chosenPatient =
        pts.find((p) => String(p.id) === String(searchParams.get('patient_id'))) || pts[0]
      if (chosenPatient) {
        setSelectedPatientId(String(chosenPatient.id))
        setUserDetails({
          full_name: chosenPatient.full_name || user?.full_name || '',
          age: chosenPatient.age ?? '',
          gender: chosenPatient.gender || 'Female',
          contact_phone: chosenPatient.contact_phone || '',
          medical_history: chosenPatient.medical_history || '',
        })
      }
      if (docs.length > 0 && !preferredDoctorId) {
        setPreferredDoctorId(String(docs[0].id))
      }
      const active = mdls.find((m) => m.is_active) || mdls[0]
      if (active) {
        setSelectedModelId(String(active.id))
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load prediction setup.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast, preferredDoctorId, searchParams, user?.full_name])

  useEffect(() => {
    loadInitial()
  }, [loadInitial])

  useEffect(() => {
    if (!selectedPatientId) {
      setLabReports([])
      return
    }
    const currentP = patients.find((p) => String(p.id) === String(selectedPatientId))
    if (currentP) {
      setUserDetails({
        full_name: currentP.full_name || '',
        age: currentP.age ?? '',
        gender: currentP.gender || 'Female',
        contact_phone: currentP.contact_phone || '',
        medical_history: currentP.medical_history || '',
      })
    }
    api
      .get('/lab-reports', { params: { patient_id: selectedPatientId } })
      .then((res) => setLabReports(res.data.lab_reports || []))
      .catch(() => setLabReports([]))
  }, [selectedPatientId, patients])

  const selectedModel = models.find((m) => String(m.id) === String(selectedModelId))

  useEffect(() => {
    if (!selectedModel) return
    const initial = {}
    ;(selectedModel.feature_columns || []).forEach((col) => {
      initial[col] = ''
    })
    setFeatureValues(initial)
    setSelectedLabReportId('')
  }, [selectedModelId]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleLoadLabReport = (reportId) => {
    setSelectedLabReportId(reportId)
    if (!reportId || !selectedModel) return
    const rep = labReports.find((r) => String(r.id) === String(reportId))
    if (!rep) return
    const updated = { ...featureValues }
    ;(selectedModel.feature_columns || []).forEach((col) => {
      if (rep.parameters && rep.parameters[col] !== undefined) {
        updated[col] = String(rep.parameters[col])
      }
    })
    setFeatureValues(updated)
  }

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
      addToast('Blood test / report image uploaded.', 'success')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Image upload failed.'), 'error')
    } finally {
      setUploadingImage(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!selectedPatientId || !selectedModel) {
      addToast('Select a profile and trained model.', 'error')
      return
    }
    const missing = (selectedModel.feature_columns || []).filter(
      (col) => featureValues[col] === undefined || featureValues[col] === ''
    )
    if (missing.length > 0) {
      addToast(`Please enter values for all model features: ${missing.join(', ')}`, 'error')
      return
    }

    setSubmitting(true)
    try {
      const res = await api.post('/predict', {
        patient_id: Number(selectedPatientId),
        model_id: Number(selectedModelId),
        lab_report_id: selectedLabReportId ? Number(selectedLabReportId) : null,
        preferred_doctor_id: preferredDoctorId ? Number(preferredDoctorId) : null,
        image_filename: imageFilename || null,
        user_details: userDetails,
        input_parameters: featureValues,
      })
      const pred = res.data.prediction
      setPredictionResult(pred)
      if (pred.escalation_status === 'pending_doctor_review') {
        addToast(
          `Elevated risk detected — automatically referred to ${pred.escalated_doctor_name || 'a Doctor'} for consultation.`,
          'info'
        )
      } else {
        addToast('Risk prediction and reduction advice generated.', 'success')
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Prediction failed.'), 'error')
    } finally {
      setSubmitting(false)
    }
  }

  const handleManualEscalate = async () => {
    if (!predictionResult) return
    setEscalating(true)
    try {
      const res = await api.post(`/predictions/${predictionResult.id}/escalate`, {
        doctor_id: preferredDoctorId ? Number(preferredDoctorId) : null,
      })
      setPredictionResult(res.data.prediction)
      addToast('Sent to Doctor for consultation review.', 'success')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to forward to doctor.'), 'error')
    } finally {
      setEscalating(false)
    }
  }

  if (loading) {
    return (
      <Layout title="Diabetes Risk Prediction & Consultation" subtitle="Upload details, check risk & receive guidance or doctor referral">
        <LoadingSpinner label="Loading models and profile..." />
      </Layout>
    )
  }

  return (
    <Layout
      title="Diabetes Risk Prediction & Consultation"
      subtitle="Upload your details & blood test values — high-risk cases are automatically passed to a Doctor"
    >
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5">
          <h3 className="font-bold text-navy-900 flex items-center gap-2 mb-4">
            <Activity className="w-4 h-4 text-medical-600" /> Upload Details &amp; Lab Parameters
          </h3>

          {!selectedModel ? (
            <p className="text-sm text-rose-600">
              No trained models are available yet. Please contact your Doctor to train a model.
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-3.5">
              {patients.length > 1 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Patient / Profile *
                  </label>
                  <select
                    className="input-field text-xs"
                    value={selectedPatientId}
                    onChange={(e) => setSelectedPatientId(e.target.value)}
                    required
                  >
                    {patients.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.full_name} ({p.patient_uid})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                <p className="text-xs font-bold text-navy-900">1. Personal Health Details</p>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    className="input-field text-xs py-1.5 col-span-2"
                    placeholder="Full Name"
                    value={userDetails.full_name}
                    onChange={(e) => setUserDetails({ ...userDetails, full_name: e.target.value })}
                    required
                  />
                  <input
                    type="number"
                    min={0}
                    max={130}
                    className="input-field text-xs py-1.5"
                    placeholder="Age"
                    value={userDetails.age}
                    onChange={(e) => setUserDetails({ ...userDetails, age: e.target.value })}
                  />
                  <select
                    className="input-field text-xs py-1.5"
                    value={userDetails.gender}
                    onChange={(e) => setUserDetails({ ...userDetails, gender: e.target.value })}
                  >
                    <option value="Female">Female</option>
                    <option value="Male">Male</option>
                    <option value="Other">Other</option>
                  </select>
                  <input
                    type="text"
                    className="input-field text-xs py-1.5 col-span-2"
                    placeholder="Phone (optional)"
                    value={userDetails.contact_phone}
                    onChange={(e) =>
                      setUserDetails({ ...userDetails, contact_phone: e.target.value })
                    }
                  />
                  <textarea
                    rows={2}
                    className="input-field text-xs py-1.5 col-span-2"
                    placeholder="Medical history / symptoms (optional)"
                    value={userDetails.medical_history}
                    onChange={(e) =>
                      setUserDetails({ ...userDetails, medical_history: e.target.value })
                    }
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    2. Trained Model
                  </label>
                  <select
                    className="input-field text-xs"
                    value={selectedModelId}
                    onChange={(e) => setSelectedModelId(e.target.value)}
                  >
                    {models.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} {m.is_active ? '[Active]' : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Consulting Doctor
                  </label>
                  <select
                    className="input-field text-xs"
                    value={preferredDoctorId}
                    onChange={(e) => setPreferredDoctorId(e.target.value)}
                  >
                    {doctors.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.full_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {labReports.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Pre-fill from Saved Lab Report (optional)
                  </label>
                  <select
                    className="input-field text-xs"
                    value={selectedLabReportId}
                    onChange={(e) => handleLoadLabReport(e.target.value)}
                  >
                    <option value="">Enter values below or select saved report...</option>
                    {labReports.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.report_uid} — {r.test_name} ({r.test_date?.slice(0, 10)})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="pt-2 border-t border-slate-100 space-y-2.5">
                <p className="text-xs font-semibold text-slate-700">
                  3. Blood Test Parameters ({selectedModel.feature_columns?.length} required):
                </p>
                {(selectedModel.feature_columns || []).map((col) => {
                  const meta = selectedModel.feature_metadata?.[col] || {}
                  const isNum = meta.data_type !== 'categorical'
                  return (
                    <div key={col}>
                      <div className="flex justify-between text-xs mb-1">
                        <label className="font-medium text-navy-900">{col}</label>
                        {isNum && meta.min_val !== undefined && (
                          <span className="text-[11px] text-slate-400">
                            Ref range: {meta.min_val.toFixed(1)}–{meta.max_val.toFixed(1)}
                          </span>
                        )}
                      </div>
                      <input
                        type={isNum ? 'number' : 'text'}
                        step="any"
                        className="input-field text-xs py-1.5"
                        value={featureValues[col] ?? ''}
                        onChange={(e) =>
                          setFeatureValues({ ...featureValues, [col]: e.target.value })
                        }
                        required
                      />
                    </div>
                  )
                })}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1 flex items-center gap-1.5">
                  <ImagePlus className="w-3.5 h-3.5 text-medical-600" /> 4. Upload Blood Test Image (optional)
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
                      alt="Uploaded blood test scan"
                      className="max-h-36 rounded-lg border border-slate-200 object-contain"
                    />
                  </div>
                )}
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting ? 'Analyzing Risk & Explanations...' : 'Predict Risk & Get Guidance'}
              </button>
            </form>
          )}
        </div>

        <div className="card p-5 lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-navy-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-medical-600" /> Risk Result, Reduction Advice &amp; Doctor Referral
            </h3>
            {predictionResult && (
              <button
                onClick={() =>
                  downloadPredictionReportPdf(predictionResult.id, predictionResult.prediction_uid)
                }
                className="btn-navy text-xs py-1.5"
              >
                <Download className="w-3.5 h-3.5" /> Download PDF Report
              </button>
            )}
          </div>

          {!predictionResult ? (
            <div className="py-16 text-center text-sm text-slate-400">
              Submit your personal details and blood-test parameters to see your estimated diabetes
              risk, how to reduce risk, SHAP factor breakdown, and automatic doctor referral if risk is high.
            </div>
          ) : (
            <div className="space-y-5">
              {/* Doctor Referral / Self-Care Status Banner */}
              {predictionResult.escalation_status === 'pending_doctor_review' && (
                <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 flex items-start gap-3 text-xs text-rose-950">
                  <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-sm">
                      High Risk Detected — Automatically Passed to Doctor
                    </p>
                    <p className="mt-1">
                      Your details, blood-test parameters, and uploaded image have been forwarded to{' '}
                      <strong>{predictionResult.escalated_doctor_name || 'a Doctor'}</strong> (
                      {predictionResult.escalated_doctor_department || 'Clinical Review'}). Once the
                      doctor submits consultation notes, they will appear in your Prediction History.
                    </p>
                  </div>
                </div>
              )}

              {predictionResult.escalation_status === 'reviewed' && (
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 flex items-start gap-3 text-xs text-emerald-950">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-sm">
                      Doctor Consultation Completed ({predictionResult.reviewed_doctor_name})
                    </p>
                    <p className="mt-1">{predictionResult.doctor_notes}</p>
                  </div>
                </div>
              )}

              {predictionResult.escalation_status === 'self_care' && (
                <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200 flex flex-wrap items-center justify-between gap-3 text-xs text-emerald-950">
                  <div className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold">Self-Care &amp; Risk Reduction Guidance</p>
                      <p className="text-emerald-900">
                        Risk is not in the high tier. Follow the reduction steps below, or optionally
                        request a Doctor review anytime.
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={handleManualEscalate}
                    disabled={escalating}
                    className="btn-secondary text-xs py-1.5"
                  >
                    <Stethoscope className="w-3.5 h-3.5" />
                    {escalating ? 'Forwarding...' : 'Send to Doctor Anyway'}
                  </button>
                </div>
              )}

              <div className="grid sm:grid-cols-2 gap-3 p-4 rounded-xl bg-medical-50/70 border border-medical-200">
                <div>
                  <p className="text-xs text-slate-500">Estimated Model Category</p>
                  <p className="text-lg font-bold text-navy-900">{predictionResult.risk_category}</p>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Predicted Class: <strong>{predictionResult.predicted_class}</strong>
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Model &amp; Probability</p>
                  <p className="text-sm font-bold text-navy-900">
                    {predictionResult.model_name} ({predictionResult.model_version})
                  </p>
                  <p className="text-xs text-slate-600 mt-0.5">
                    {predictionResult.is_calibrated && predictionResult.probability !== null
                      ? `Calibrated Probability: ${(predictionResult.probability * 100).toFixed(2)}%`
                      : 'Probability not calibrated for this model'}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {predictionResult.prediction_uid} • {predictionResult.created_at?.slice(0, 19)}
                  </p>
                </div>
              </div>

              {predictionResult.suggestions?.length > 0 && (
                <div className="space-y-2.5">
                  <h4 className="font-bold text-sm text-navy-900 flex items-center gap-1.5">
                    <Lightbulb className="w-4 h-4 text-amber-500" /> How to Reduce Risk &amp; Consultation Advice
                  </h4>
                  <div className="space-y-2">
                    {predictionResult.suggestions.map((sug, idx) => (
                      <div
                        key={idx}
                        className="p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-navy-900">{sug.title}</span>
                          <span className="px-2 py-0.5 rounded-full bg-medical-50 text-medical-700 border border-medical-200 text-[10px] font-semibold">
                            {sug.category}
                          </span>
                        </div>
                        <p className="text-slate-600 leading-relaxed">{sug.detail}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {predictionResult.explanation && (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <div className="flex items-center justify-between">
                    <h4 className="font-bold text-sm text-navy-900">
                      Feature Contributions ({predictionResult.explanation.method})
                    </h4>
                    <span className="text-xs text-slate-500">
                      Red = increases risk score • Blue = decreases
                    </span>
                  </div>
                  <ShapContributionChart
                    contributions={predictionResult.explanation.contributions || []}
                  />
                  <p className="text-xs text-slate-500 italic">
                    {predictionResult.explanation.disclaimer}
                  </p>
                </div>
              )}

              {predictionResult.image_filename && (
                <div className="space-y-2 pt-2 border-t border-slate-100">
                  <h4 className="font-bold text-xs text-navy-900 uppercase tracking-wider">
                    Attached Report Image
                  </h4>
                  <AuthImage
                    filename={predictionResult.image_filename}
                    alt="Attached prediction input image"
                    className="max-h-48 rounded-lg border border-slate-200 object-contain"
                  />
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </Layout>
  )
}
