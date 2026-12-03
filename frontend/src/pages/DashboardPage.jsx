import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, BrainCircuit, Cpu, FlaskConical, Users } from 'lucide-react'
import Layout from '../components/Layout'
import StatCard from '../components/StatCard'
import LoadingSpinner from '../components/LoadingSpinner'
import RiskDistributionChart from '../charts/RiskDistributionChart'
import ModelComparisonChart from '../charts/ModelComparisonChart'
import api, { extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function DashboardPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const { addToast } = useToast()

  useEffect(() => {
    api
      .get('/dashboard')
      .then((res) => setData(res.data))
      .catch((err) => addToast(extractErrorMessage(err, 'Failed to load dashboard.'), 'error'))
      .finally(() => setLoading(false))
  }, [addToast])

  if (loading) {
    return (
      <Layout title="Clinical AI Dashboard" subtitle="Live database metrics and model telemetry">
        <LoadingSpinner label="Loading live dashboard data..." />
      </Layout>
    )
  }

  const totals = data?.totals || {}
  const activeModel = data?.active_model
  const hpc = data?.latest_hpc_benchmark

  return (
    <Layout title="Clinical AI Dashboard" subtitle="Live database metrics, ML evaluation & HPC telemetry">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Registered Patients"
          value={totals.patients ?? 0}
          subtitle="Authorized scope"
          icon={Users}
          accent="blue"
        />
        <StatCard
          title="Laboratory Reports"
          value={totals.lab_reports ?? 0}
          subtitle="Recorded blood panels"
          icon={FlaskConical}
          accent="navy"
        />
        <StatCard
          title="Prediction Records"
          value={totals.predictions ?? 0}
          subtitle={activeModel ? `Active: ${activeModel.name}` : 'No active model'}
          icon={Activity}
          accent="emerald"
        />
        <StatCard
          title="Latest HPC Speedup"
          value={hpc ? `${hpc.speedup}x` : 'N/A'}
          subtitle={
            hpc
              ? `${hpc.total_records} recs / ${hpc.worker_count} workers`
              : 'Run a benchmark in HPC tab'
          }
          icon={Cpu}
          accent="amber"
        />
      </div>

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-bold text-navy-900">Risk Category Distribution</h3>
              <p className="text-xs text-slate-500">Calculated from stored prediction records</p>
            </div>
          </div>
          <RiskDistributionChart distribution={data?.risk_distribution || []} />
        </div>

        <div className="card p-5 lg:col-span-7">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-bold text-navy-900">ML Model Performance Comparison</h3>
              <p className="text-xs text-slate-500">Held-out test set evaluation metrics</p>
            </div>
            <Link to="/models" className="text-xs font-semibold text-medical-600 hover:underline">
              Manage Models
            </Link>
          </div>
          <ModelComparisonChart models={data?.model_performance_summary || []} />
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-bold text-navy-900">Recent Patient Activity</h3>
            <Link to="/patients" className="text-xs font-semibold text-medical-600 hover:underline">
              View All
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {(data?.recent_patients || []).length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">No patients registered yet.</p>
            ) : (
              data.recent_patients.map((p) => (
                <div key={p.id} className="py-3 flex items-center justify-between gap-3">
                  <div>
                    <Link
                      to={`/patients/${p.id}`}
                      className="text-sm font-semibold text-navy-900 hover:text-medical-600"
                    >
                      {p.full_name}
                    </Link>
                    <p className="text-xs text-slate-500">
                      {p.patient_uid} • {p.gender || 'N/A'} • Age {p.age ?? 'N/A'}
                    </p>
                  </div>
                  <span className="text-xs text-slate-500">
                    {p.lab_reports_count} labs / {p.predictions_count} preds
                  </span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-bold text-navy-900">Recent Predictions</h3>
            <Link to="/predictions" className="text-xs font-semibold text-medical-600 hover:underline">
              Full History
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {(data?.recent_predictions || []).length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">
                No predictions run yet.{' '}
                <Link to="/predict" className="text-medical-600 font-semibold hover:underline">
                  Run a prediction
                </Link>
              </p>
            ) : (
              data.recent_predictions.map((pred) => (
                <div key={pred.id} className="py-3 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-navy-900">
                      {pred.patient_name || pred.patient_uid}
                    </p>
                    <p className="text-xs text-slate-500">
                      {pred.prediction_uid} • {pred.model_name} ({pred.model_version})
                    </p>
                  </div>
                  <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-medical-50 text-medical-700 border border-medical-200">
                    {pred.risk_category}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <div className="card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-gradient-to-r from-navy-900 to-navy-800 text-white">
        <div className="flex items-start gap-3">
          <BrainCircuit className="w-6 h-6 text-medical-200 shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-bold">
              Active Dataset: {data?.active_dataset?.name || 'None selected'}
            </p>
            <p className="text-xs text-slate-300 mt-0.5">
              Active Model: {activeModel ? `${activeModel.name} (${activeModel.version})` : 'None'} •{' '}
              Target: {activeModel?.target_column || 'N/A'}
            </p>
          </div>
        </div>
        <div className="flex gap-2 shrink-0">
          <Link to="/datasets" className="btn-secondary text-xs py-2">
            Manage Datasets
          </Link>
          <Link to="/predict" className="btn-primary text-xs py-2">
            New Prediction
          </Link>
        </div>
      </div>
    </Layout>
  )
}
