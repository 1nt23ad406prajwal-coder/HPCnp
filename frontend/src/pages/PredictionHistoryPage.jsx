import { useCallback, useEffect, useState } from 'react'
import { Download, Search } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import api, { downloadPredictionReportPdf, extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function PredictionHistoryPage() {
  const [predictions, setPredictions] = useState([])
  const [search, setSearch] = useState('')
  const [riskFilter, setRiskFilter] = useState('')
  const [sortBy, setSortBy] = useState('newest')
  const [loading, setLoading] = useState(true)
  const { addToast } = useToast()

  const loadPredictions = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/predictions', {
        params: { search: search || undefined, risk_category: riskFilter || undefined },
      })
      setPredictions(res.data.predictions || [])
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load prediction history.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [search, riskFilter, addToast])

  useEffect(() => {
    loadPredictions()
  }, [loadPredictions])

  const sorted = [...predictions].sort((a, b) => {
    if (sortBy === 'oldest') return new Date(a.created_at) - new Date(b.created_at)
    if (sortBy === 'risk') return (b.probability ?? 0) - (a.probability ?? 0)
    return new Date(b.created_at) - new Date(a.created_at)
  })

  return (
    <Layout title="Prediction History" subtitle="Search, filter & download clinical-style PDF reports">
      <div className="card p-4 flex flex-col sm:flex-row gap-3 justify-between">
        <div className="relative flex-1 max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Search prediction ID, patient, or model..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex gap-2.5">
          <select
            className="input-field text-xs"
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
          >
            <option value="">All Risk Categories</option>
            <option value="high">High</option>
            <option value="moderate">Moderate</option>
            <option value="low">Low</option>
          </select>
          <select
            className="input-field text-xs"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="risk">Highest Probability</option>
          </select>
        </div>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <LoadingSpinner label="Loading prediction history..." />
        ) : sorted.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No prediction records found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Prediction ID</th>
                  <th className="px-4 py-3">Patient</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Model Version</th>
                  <th className="px-4 py-3">Predicted Category</th>
                  <th className="px-4 py-3">Doctor Status &amp; Notes</th>
                  <th className="px-4 py-3 text-right">PDF Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sorted.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-medical-700">{p.prediction_uid}</td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-navy-900">{p.patient_name}</p>
                      <p className="text-slate-500">{p.patient_uid}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{p.created_at?.slice(0, 19)}</td>
                    <td className="px-4 py-3">
                      {p.model_name} ({p.model_version})
                    </td>
                    <td className="px-4 py-3">
                      <span className="px-2.5 py-1 rounded-full bg-medical-50 text-medical-800 border border-medical-200 font-semibold">
                        {p.risk_category}
                      </span>
                    </td>
                    <td className="px-4 py-3 max-w-xs">
                      <span
                        className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          p.escalation_status === 'reviewed'
                            ? 'bg-emerald-100 text-emerald-800'
                            : p.escalation_status === 'pending_doctor_review'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {(p.escalation_status || 'self_care').replace(/_/g, ' ')}
                      </span>
                      {p.escalated_doctor_name && (
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          Doctor: {p.escalated_doctor_name}
                        </p>
                      )}
                      {p.doctor_notes && (
                        <p className="text-[11px] text-emerald-800 mt-0.5 italic">
                          “{p.doctor_notes}”
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => downloadPredictionReportPdf(p.id, p.prediction_uid)}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  )
}
