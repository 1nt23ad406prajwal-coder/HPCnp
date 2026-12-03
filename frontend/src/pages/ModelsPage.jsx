import { useCallback, useEffect, useState } from 'react'
import { BrainCircuit, CheckCircle2, Play } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import ModelComparisonChart from '../charts/ModelComparisonChart'
import api, { extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

const ALGO_OPTIONS = [
  { key: 'logistic_regression', label: 'Logistic Regression' },
  { key: 'decision_tree', label: 'Decision Tree' },
  { key: 'random_forest', label: 'Random Forest' },
  { key: 'svm', label: 'Support Vector Machine' },
  { key: 'knn', label: 'K-Nearest Neighbors' },
  { key: 'gradient_boosting', label: 'Gradient Boosting' },
]

export default function ModelsPage() {
  const [models, setModels] = useState([])
  const [datasets, setDatasets] = useState([])
  const [selectedDatasetId, setSelectedDatasetId] = useState('')
  const [selectedAlgos, setSelectedAlgos] = useState(ALGO_OPTIONS.map((a) => a.key))
  const [calibrate, setCalibrate] = useState(true)
  const [loading, setLoading] = useState(true)
  const [training, setTraining] = useState(false)
  const { addToast } = useToast()

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [mRes, dRes] = await Promise.all([api.get('/models'), api.get('/datasets')])
      setModels(mRes.data.models || [])
      const dsList = dRes.data.datasets || []
      setDatasets(dsList)
      if (!selectedDatasetId && dsList.length > 0) {
        const active = dsList.find((d) => d.is_active) || dsList[0]
        setSelectedDatasetId(String(active.id))
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load models.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast, selectedDatasetId])

  useEffect(() => {
    loadData()
  }, [loadData])

  const toggleAlgo = (key) => {
    setSelectedAlgos((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    )
  }

  const handleTrain = async () => {
    if (!selectedDatasetId) {
      addToast('Select a configured dataset first.', 'error')
      return
    }
    if (selectedAlgos.length === 0) {
      addToast('Select at least one algorithm.', 'error')
      return
    }
    setTraining(true)
    try {
      const res = await api.post('/models/train', {
        dataset_id: Number(selectedDatasetId),
        algorithms: selectedAlgos,
        calibrate,
        auto_activate_best: true,
      })
      addToast(res.data.message || 'Training completed!', 'success')
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Model training failed.'), 'error')
    } finally {
      setTraining(false)
    }
  }

  const handleActivate = async (modelId) => {
    try {
      await api.post(`/models/${modelId}/activate`)
      addToast('Active model version updated.', 'success')
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to activate model.'), 'error')
    }
  }

  return (
    <Layout
      title="ML Model Registry & Training"
      subtitle="Train, evaluate, version, and switch active classification pipelines"
    >
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5 space-y-4">
          <h3 className="font-bold text-navy-900 flex items-center gap-2">
            <BrainCircuit className="w-4 h-4 text-medical-600" /> Train New Model Versions
          </h3>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Training Dataset</label>
            <select
              className="input-field text-xs"
              value={selectedDatasetId}
              onChange={(e) => setSelectedDatasetId(e.target.value)}
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} (v{d.version}) {d.is_active ? '— Active' : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Algorithms to Train
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
              {ALGO_OPTIONS.map((a) => (
                <label
                  key={a.key}
                  className="flex items-center gap-2 text-xs p-2 rounded-lg border border-slate-200 cursor-pointer hover:bg-slate-50"
                >
                  <input
                    type="checkbox"
                    checked={selectedAlgos.includes(a.key)}
                    onChange={() => toggleAlgo(a.key)}
                  />
                  <span>{a.label}</span>
                </label>
              ))}
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={calibrate}
              onChange={(e) => setCalibrate(e.target.checked)}
            />
            Apply probability calibration (CalibratedClassifierCV) when sample size permits
          </label>
          <button onClick={handleTrain} disabled={training} className="btn-primary w-full">
            <Play className="w-4 h-4" />
            {training ? 'Training & Evaluating Models...' : 'Train Selected Models'}
          </button>
        </div>

        <div className="card p-5 lg:col-span-7">
          <h3 className="font-bold text-navy-900 mb-3">Trained Model Metrics Comparison</h3>
          <ModelComparisonChart models={models.slice(0, 8)} />
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="font-bold text-navy-900">Versioned Model Registry ({models.length})</h3>
          <span className="text-xs text-slate-500">Previous model versions are preserved</span>
        </div>
        {loading ? (
          <LoadingSpinner label="Loading model registry..." />
        ) : models.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No models trained yet. Select a configured dataset and click Train Selected Models.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Model / Version</th>
                  <th className="px-4 py-3">Dataset / Target</th>
                  <th className="px-4 py-3">Accuracy</th>
                  <th className="px-4 py-3">Precision</th>
                  <th className="px-4 py-3">Recall</th>
                  <th className="px-4 py-3">F1-Score</th>
                  <th className="px-4 py-3">ROC-AUC</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {models.map((m) => (
                  <tr key={m.id} className={m.is_active ? 'bg-medical-50/40' : 'hover:bg-slate-50'}>
                    <td className="px-4 py-3">
                      <p className="font-bold text-navy-900">{m.name}</p>
                      <p className="font-mono text-[11px] text-slate-500">
                        {m.model_uid} • {m.version}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium">{m.dataset_name}</p>
                      <p className="text-slate-500">
                        Target: {m.target_column} ({m.feature_columns?.length} features)
                      </p>
                    </td>
                    <td className="px-4 py-3 font-semibold">{m.metrics?.accuracy ?? '—'}</td>
                    <td className="px-4 py-3">{m.metrics?.precision ?? '—'}</td>
                    <td className="px-4 py-3">{m.metrics?.recall ?? '—'}</td>
                    <td className="px-4 py-3 font-semibold text-medical-700">{m.metrics?.f1_score ?? '—'}</td>
                    <td className="px-4 py-3">{m.metrics?.roc_auc ?? '—'}</td>
                    <td className="px-4 py-3">
                      {m.is_active ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                          <CheckCircle2 className="w-3 h-3" /> Active
                        </span>
                      ) : (
                        <span className="text-slate-400">Archived</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {!m.is_active && (
                        <button
                          onClick={() => handleActivate(m.id)}
                          className="btn-secondary text-xs py-1 px-2.5"
                        >
                          Activate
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
    </Layout>
  )
}
