import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Activity, Download, ImagePlus, Lightbulb, Sparkles } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import AuthImage from '../components/AuthImage'
import ShapContributionChart from '../charts/ShapContributionChart'
import api, { downloadPredictionReportPdf, extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function PredictPage() {
  const [searchParams] = useSearchParams()
  const [patients, setPatients] = useState([])
  const [models, setModels] = useState([])
  const [labReports, setLabReports] = useState([])
  const [selectedPatientId, setSelectedPatientId] = useState(searchParams.get('patient_id') || '')
  const [selectedLabReportId, setSelectedLabReportId] = useState('')
  const [selectedModelId, setSelectedModelId] = useState('')
  const [featureValues, setFeatureValues] = useState({})
  const [imageFilename, setImageFilename] = useState('')
  const [uploadingImage, setUploadingImage] = useState(false)
  const [predictionResult, setPredictionResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  const { addToast } = useToast()

  const loadInitial = useCallback(async () => {
    setLoading(true)
    try {
      const [pRes, mRes] = await Promise.all([api.get('/patients'), api.get('/models')])
      const pts = pRes.data.patients || []
      const mdls = mRes.data.models || []
      setPatients(pts)
      setModels(mdls)

      if (!selectedPatientId && pts.length > 0) {
        setSelectedPatientId(String(pts[0].id))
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
  }, [addToast, selectedPatientId])

  useEffect(() => {
    loadInitial()
  }, [loadInitial])

  useEffect(() => {
    if (!selectedPatientId) {
      setLabReports([])
      return
    }
    api
      .get('/lab-reports', { params: { patient_id: selectedPatientId } })
      .then((res) => setLabReports(res.data.lab_reports || []))
      .catch(() => setLabReports([]))
  }, [selectedPatientId])

  const selectedModel = models.find((m) => String(m.id) === String(selectedModelId))

  // Reset form values cleanly when switching to a model with different features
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
      addToast('Input image uploaded and attached.', 'success')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Image upload failed.'), 'error')
    } finally {
      setUploadingImage(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!selectedPatientId || !selectedModel) {
      addToast('Select both a patient and a trained model.', 'error')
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
        image_filename: imageFilename || null,
        input_parameters: featureValues,
      })
      setPredictionResult(res.data.prediction)
      addToast('Prediction & SHAP explanation generated.', 'success')
    } catch (err) {
      addToast(extractErrorMessage(err, 'Prediction failed.'), 'error')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <Layout title="Diabetes Risk Prediction" subtitle="Dynamic model-driven risk estimation & Explainable AI">
        <LoadingSpinner label="Loading patients and trained models..." />
      </Layout>
    )
  }

  return (
    <Layout
      title="Diabetes Risk Prediction"
      subtitle="Prediction inputs automatically adapt to the selected trained model's feature schema"
    >
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5">
          <h3 className="font-bold text-navy-900 flex items-center gap-2 mb-4">
            <Activity className="w-4 h-4 text-medical-600" /> Configure Prediction Input
          </h3>

          {!selectedModel ? (
            <p className="text-sm text-rose-600">
              No trained models are available yet. Please train a model on the ML Models page first.
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">1. Patient *</label>
                <select
                  className="input-field text-xs"
                  value={selectedPatientId}
                  onChange={(e) => setSelectedPatientId(e.target.value)}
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

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  2. Trained Model *
                </label>
                <select
                  className="input-field text-xs"
                  value={selectedModelId}
                  onChange={(e) => setSelectedModelId(e.target.value)}
                >
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} ({m.version}) — {m.dataset_name} {m.is_active ? '[Active]' : ''}
                    </option>
                  ))}
                </select>
              </div>

              {labReports.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    3. Pre-fill from Lab Report (optional)
                  </label>
                  <select
                    className="input-field text-xs"
                    value={selectedLabReportId}
                    onChange={(e) => handleLoadLabReport(e.target.value)}
                  >
                    <option value="">Enter manually or pick a report...</option>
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
                  4. Model Feature Inputs ({selectedModel.feature_columns?.length} required):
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
                            Train range: {meta.min_val.toFixed(1)}–{meta.max_val.toFixed(1)}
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
                  <ImagePlus className="w-3.5 h-3.5 text-medical-600" /> Upload Blood Test / Report Image (optional)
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
                      alt="Uploaded prediction reference"
                      className="max-h-36 rounded-lg border border-slate-200 object-contain"
                    />
                  </div>
                )}
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting ? 'Running Model & SHAP...' : 'Run Risk Prediction'}
              </button>
            </form>
          )}
        </div>

        <div className="card p-5 lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-navy-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-medical-600" /> Prediction Output &amp; Explainable AI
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
              Submit patient parameters to inspect the model category, calibrated probability (when
              supported), and SHAP feature contribution explanation.
            </div>
          ) : (
            <div className="space-y-5">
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

              {predictionResult.explanation && (
                <div className="space-y-3">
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

              {predictionResult.suggestions?.length > 0 && (
                <div className="space-y-2.5 pt-3 border-t border-slate-100">
                  <h4 className="font-bold text-sm text-navy-900 flex items-center gap-1.5">
                    <Lightbulb className="w-4 h-4 text-amber-500" /> Educational Suggestions &amp; Next Steps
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
            </div>
          )}
        </div>
      </div>
    </Layout>
  )
}
