import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, Clock, Send, Stethoscope } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import AuthImage from '../components/AuthImage'
import api, { downloadPredictionReportPdf, extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function DoctorConsultationsPage() {
  const [consultations, setConsultations] = useState([])
  const [loading, setLoading] = useState(true)
  const [notesById, setNotesById] = useState({})
  const [submittingId, setSubmittingId] = useState(null)
  const { addToast } = useToast()

  const loadConsultations = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/consultations')
      setConsultations(res.data.consultations || [])
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load escalated consultations.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast])

  useEffect(() => {
    loadConsultations()
  }, [loadConsultations])

  const handleSubmitReview = async (predId) => {
    const notes = (notesById[predId] || '').trim()
    if (!notes) {
      addToast('Please enter your consultation notes before submitting.', 'error')
      return
    }
    setSubmittingId(predId)
    try {
      await api.post(`/predictions/${predId}/review`, { doctor_notes: notes })
      addToast('Consultation notes sent to the user.', 'success')
      loadConsultations()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to submit review.'), 'error')
    } finally {
      setSubmittingId(null)
    }
  }

  return (
    <Layout
      title="Doctor Consultation Queue"
      subtitle="High-risk predictions automatically forwarded from users for doctor review"
    >
      {loading ? (
        <LoadingSpinner label="Loading escalated user cases..." />
      ) : consultations.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">
          No escalated high-risk cases pending right now. When a user prediction indicates elevated
          risk (or requests review), it appears here automatically.
        </div>
      ) : (
        <div className="space-y-4">
          {consultations.map((c) => {
            const isPending = c.escalation_status === 'pending_doctor_review'
            return (
              <div
                key={c.id}
                className={`card p-5 space-y-4 border-l-4 ${
                  isPending ? 'border-l-rose-500' : 'border-l-emerald-500'
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Stethoscope className="w-4 h-4 text-medical-600" />
                      <h3 className="font-bold text-navy-900">
                        {c.patient_name} ({c.patient_uid})
                      </h3>
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          isPending
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}
                      >
                        {isPending ? (
                          <>
                            <Clock className="w-3 h-3" /> Pending Doctor Review
                          </>
                        ) : (
                          <>
                            <CheckCircle2 className="w-3 h-3" /> Reviewed
                          </>
                        )}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {c.prediction_uid} • {c.risk_category}
                      {c.is_calibrated && c.probability !== null
                        ? ` (${(c.probability * 100).toFixed(1)}% probability)`
                        : ''}{' '}
                      • Model: {c.model_name} ({c.model_version})
                    </p>
                  </div>
                  <button
                    onClick={() => downloadPredictionReportPdf(c.id, c.prediction_uid)}
                    className="btn-secondary text-xs py-1.5"
                  >
                    Download PDF
                  </button>
                </div>

                <div className="flex flex-wrap gap-2">
                  {Object.entries(c.input_parameters || {}).map(([k, v]) => (
                    <span
                      key={k}
                      className="px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-xs"
                    >
                      <span className="text-slate-500">{k}:</span>{' '}
                      <strong className="text-navy-900">{v}</strong>
                    </span>
                  ))}
                </div>

                {c.image_filename && (
                  <div>
                    <p className="text-xs font-semibold text-slate-600 mb-1">
                      User Uploaded Lab Report Image:
                    </p>
                    <AuthImage
                      filename={c.image_filename}
                      alt="User uploaded report"
                      className="max-h-44 rounded-lg border border-slate-200 object-contain"
                    />
                  </div>
                )}

                {c.doctor_notes ? (
                  <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-950">
                    <p className="font-bold">Doctor Consultation Response ({c.reviewed_doctor_name}):</p>
                    <p className="mt-1">{c.doctor_notes}</p>
                  </div>
                ) : (
                  <div className="flex flex-col sm:flex-row gap-2 pt-2 border-t border-slate-100">
                    <textarea
                      rows={2}
                      className="input-field text-xs flex-1"
                      placeholder="Write clinical consultation notes, confirmatory tests to order, and follow-up guidance for this user..."
                      value={notesById[c.id] || ''}
                      onChange={(e) => setNotesById({ ...notesById, [c.id]: e.target.value })}
                    />
                    <button
                      onClick={() => handleSubmitReview(c.id)}
                      disabled={submittingId === c.id}
                      className="btn-primary text-xs shrink-0 self-end"
                    >
                      <Send className="w-3.5 h-3.5" />
                      {submittingId === c.id ? 'Sending...' : 'Send Consultation'}
                    </button>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </Layout>
  )
}
