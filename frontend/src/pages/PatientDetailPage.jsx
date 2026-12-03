import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, FlaskConical, Activity } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import api, { downloadPredictionReportPdf, extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function PatientDetailPage() {
  const { id } = useParams()
  const [patient, setPatient] = useState(null)
  const [loading, setLoading] = useState(true)
  const { addToast } = useToast()

  useEffect(() => {
    api
      .get(`/patients/${id}`)
      .then((res) => setPatient(res.data.patient))
      .catch((err) => addToast(extractErrorMessage(err, 'Failed to load patient profile.'), 'error'))
      .finally(() => setLoading(false))
  }, [id, addToast])

  if (loading) {
    return (
      <Layout title="Patient Profile">
        <LoadingSpinner label="Loading patient history..." />
      </Layout>
    )
  }

  if (!patient) {
    return (
      <Layout title="Patient Profile">
        <div className="card p-6 text-center text-slate-500">Patient not found or access denied.</div>
      </Layout>
    )
  }

  return (
    <Layout title={patient.full_name} subtitle={`Patient ID: ${patient.patient_uid}`}>
      <div className="flex items-center justify-between">
        <Link to="/patients" className="btn-secondary text-xs py-2">
          <ArrowLeft className="w-4 h-4" /> Back to Patients
        </Link>
        <div className="flex gap-2">
          <Link to={`/lab-reports?patient_id=${patient.id}`} className="btn-secondary text-xs py-2">
            <FlaskConical className="w-4 h-4" /> Add Lab Report
          </Link>
          <Link to={`/predict?patient_id=${patient.id}`} className="btn-primary text-xs py-2">
            <Activity className="w-4 h-4" /> Run Prediction
          </Link>
        </div>
      </div>

      <div className="card p-5 grid sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
        <div>
          <p className="text-xs text-slate-500">Patient UID</p>
          <p className="font-mono font-semibold text-navy-900">{patient.patient_uid}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Demographics</p>
          <p className="font-medium">Age {patient.age ?? 'N/A'} • {patient.gender || 'N/A'}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Assigned Doctor</p>
          <p className="font-medium">{patient.assigned_doctor_name || 'Unassigned'}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Hospital</p>
          <p className="font-medium">{patient.hospital_name || 'Demo Center'}</p>
        </div>
        <div className="sm:col-span-2 lg:col-span-4 pt-2 border-t border-slate-100">
          <p className="text-xs text-slate-500">Medical History</p>
          <p className="text-slate-700 mt-0.5">{patient.medical_history || 'No medical history recorded.'}</p>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="card p-5 space-y-3">
          <h3 className="font-bold text-navy-900">Associated Laboratory Reports</h3>
          {(patient.lab_reports || []).length === 0 ? (
            <p className="text-sm text-slate-400 py-4">No lab reports recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {patient.lab_reports.map((rep) => (
                <div key={rep.id} className="p-3.5 rounded-lg border border-slate-200 bg-slate-50/70 space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="font-bold text-navy-900">{rep.test_name}</span>
                    <span className="font-mono text-slate-500">{rep.report_uid}</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(rep.parameters || {}).map(([k, v]) => (
                      <span key={k} className="px-2 py-0.5 rounded bg-white border border-slate-200 text-xs">
                        <span className="text-slate-500">{k}:</span>{' '}
                        <span className="font-semibold text-navy-900">{v}</span>
                      </span>
                    ))}
                  </div>
                  <p className="text-[11px] text-slate-500">Date: {rep.test_date?.slice(0, 10)}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5 space-y-3">
          <h3 className="font-bold text-navy-900">Prediction History</h3>
          {(patient.predictions || []).length === 0 ? (
            <p className="text-sm text-slate-400 py-4">No predictions recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {patient.predictions.map((pred) => (
                <div key={pred.id} className="p-3.5 rounded-lg border border-slate-200 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-navy-900">{pred.risk_category}</p>
                    <p className="text-xs text-slate-500">
                      {pred.prediction_uid} • {pred.model_name} ({pred.model_version})
                    </p>
                    <p className="text-[11px] text-slate-400">{pred.created_at?.slice(0, 19)}</p>
                  </div>
                  <button
                    onClick={() => downloadPredictionReportPdf(pred.id, pred.prediction_uid)}
                    className="btn-secondary text-xs py-1.5 px-3"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Layout>
  )
}
