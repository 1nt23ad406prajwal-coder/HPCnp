import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Database, RefreshCw, Trash2, Upload } from 'lucide-react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import api, { extractErrorMessage } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState([])
  const [selectedDataset, setSelectedDataset] = useState(null)
  const [loading, setLoading] = useState(true)

  // Upload / replace state
  const [file, setFile] = useState(null)
  const [dsName, setDsName] = useState('')
  const [dsSource, setDsSource] = useState('Manual CSV Upload')
  const [dsVersion, setDsVersion] = useState('1.0')
  const [replaceId, setReplaceId] = useState('')
  const [uploading, setUploading] = useState(false)

  // Column & target configuration state
  const [targetColumn, setTargetColumn] = useState('')
  const [selectedFeatures, setSelectedFeatures] = useState([])
  const [savingConfig, setSavingConfig] = useState(false)

  const { user } = useAuth()
  const { addToast } = useToast()

  const inspectDataset = useCallback(async (id) => {
    try {
      const res = await api.get(`/datasets/${id}`)
      const ds = res.data.dataset
      setSelectedDataset(ds)
      const cfg = ds.current_configuration
      const report = ds.validation_report
      if (cfg) {
        setTargetColumn(cfg.target_column)
        setSelectedFeatures(cfg.feature_columns || [])
      } else if (report) {
        const defaultTarget = report.potential_targets?.[0]?.column || report.columns[report.columns.length - 1]
        setTargetColumn(defaultTarget)
        setSelectedFeatures(report.columns.filter((c) => c !== defaultTarget))
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to inspect dataset.'), 'error')
    }
  }, [addToast])

  const loadDatasets = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/datasets')
      const list = res.data.datasets || []
      setDatasets(list)
      if (list.length > 0) {
        const active = list.find((d) => d.is_active) || list[0]
        await inspectDataset(active.id)
      } else {
        setSelectedDataset(null)
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load datasets.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast, inspectDataset])

  useEffect(() => {
    loadDatasets()
  }, [loadDatasets])

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file) {
      addToast('Please choose a .csv file to upload.', 'error')
      return
    }
    const formData = new FormData()
    formData.append('file', file)
    formData.append('name', dsName || file.name.replace(/\.csv$/i, ''))
    formData.append('source', dsSource)
    formData.append('version', dsVersion)
    if (replaceId) formData.append('replace_dataset_id', replaceId)

    setUploading(true)
    try {
      const res = await api.post('/datasets/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      addToast('CSV uploaded and inspected. Please confirm target & features below.', 'success')
      setFile(null)
      setDsName('')
      setReplaceId('')
      await loadDatasets()
      await inspectDataset(res.data.dataset.id)
    } catch (err) {
      addToast(extractErrorMessage(err, 'Dataset upload failed.'), 'error')
    } finally {
      setUploading(false)
    }
  }

  const toggleFeature = (col) => {
    if (col === targetColumn) return
    setSelectedFeatures((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    )
  }

  const handleSaveConfig = async () => {
    if (!selectedDataset) return
    if (!targetColumn || selectedFeatures.length === 0) {
      addToast('Select a target column and at least one input feature.', 'error')
      return
    }
    setSavingConfig(true)
    try {
      await api.post(`/datasets/${selectedDataset.id}/configure`, {
        target_column: targetColumn,
        feature_columns: selectedFeatures,
        activate: true,
      })
      addToast('Dataset target & feature configuration saved and activated!', 'success')
      await loadDatasets()
      await inspectDataset(selectedDataset.id)
    } catch (err) {
      addToast(extractErrorMessage(err, 'Configuration validation failed.'), 'error')
    } finally {
      setSavingConfig(false)
    }
  }

  const handleActivate = async (id) => {
    try {
      await api.post(`/datasets/${id}/activate`)
      addToast('Active dataset switched.', 'success')
      loadDatasets()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to activate dataset.'), 'error')
    }
  }

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this dataset?')) return
    try {
      await api.delete(`/datasets/${id}`)
      addToast('Dataset deleted.', 'success')
      loadDatasets()
    } catch (err) {
      addToast(extractErrorMessage(err, 'Cannot delete dataset.'), 'error')
    }
  }

  const report = selectedDataset?.validation_report

  return (
    <Layout
      title="Dynamic Dataset Management"
      subtitle="Upload, inspect, configure target/features & replace CSV datasets without code changes"
    >
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5 space-y-4">
          <h3 className="font-bold text-navy-900 flex items-center gap-2">
            <Upload className="w-4 h-4 text-medical-600" /> Upload or Replace CSV Dataset
          </h3>
          <form onSubmit={handleUpload} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">CSV File *</label>
              <input
                type="file"
                accept=".csv"
                className="input-field text-xs"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Dataset Name</label>
                <input
                  type="text"
                  className="input-field text-xs"
                  placeholder="e.g. Pima Diabetes"
                  value={dsName}
                  onChange={(e) => setDsName(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Version</label>
                <input
                  type="text"
                  className="input-field text-xs"
                  value={dsVersion}
                  onChange={(e) => setDsVersion(e.target.value)}
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Dataset Source</label>
              <input
                type="text"
                className="input-field text-xs"
                value={dsSource}
                onChange={(e) => setDsSource(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Replace Existing Dataset (optional)
              </label>
              <select
                className="input-field text-xs"
                value={replaceId}
                onChange={(e) => setReplaceId(e.target.value)}
              >
                <option value="">Add as new dataset</option>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    Replace: {d.name} ({d.dataset_uid})
                  </option>
                ))}
              </select>
            </div>
            <button type="submit" disabled={uploading} className="btn-primary w-full">
              <Upload className="w-4 h-4" /> {uploading ? 'Inspecting CSV...' : 'Upload & Inspect CSV'}
            </button>
          </form>
        </div>

        <div className="card p-5 lg:col-span-7 space-y-3">
          <h3 className="font-bold text-navy-900 flex items-center gap-2">
            <Database className="w-4 h-4 text-medical-600" /> Registered Datasets
          </h3>
          {loading ? (
            <LoadingSpinner label="Loading datasets..." />
          ) : datasets.length === 0 ? (
            <p className="text-sm text-slate-400 py-6 text-center">No datasets uploaded yet.</p>
          ) : (
            <div className="space-y-2.5 max-h-[340px] overflow-y-auto pr-1">
              {datasets.map((ds) => (
                <div
                  key={ds.id}
                  onClick={() => inspectDataset(ds.id)}
                  className={`p-3.5 rounded-xl border cursor-pointer transition flex flex-wrap items-center justify-between gap-2 ${
                    selectedDataset?.id === ds.id
                      ? 'border-medical-500 bg-medical-50/50'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-sm text-navy-900">{ds.name}</span>
                      <span className="text-[11px] font-mono text-slate-500">v{ds.version}</span>
                      {ds.is_active && (
                        <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-800">
                          Active
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {ds.num_rows} rows • {ds.num_columns} cols • {(ds.file_size_bytes / 1024).toFixed(1)} KB • {ds.source}
                    </p>
                  </div>
                  <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                    {!ds.is_active && (
                      <button
                        onClick={() => handleActivate(ds.id)}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        Set Active
                      </button>
                    )}
                    {user?.role === 'administrator' && (
                      <button
                        onClick={() => handleDelete(ds.id)}
                        className="p-1.5 text-slate-400 hover:text-rose-600"
                        title="Delete dataset"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {selectedDataset && report && (
        <div className="space-y-5">
          <div className="card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-navy-900">
                  Validation &amp; Schema Inspection: {selectedDataset.name}
                </h3>
                <p className="text-xs text-slate-500">
                  Numerical: {report.numerical_columns?.length || 0} • Categorical:{' '}
                  {report.categorical_columns?.length || 0} • Missing Cells:{' '}
                  {report.missing_values_total} • Duplicate Rows: {report.duplicate_records}
                </p>
              </div>
              <button
                onClick={() => api.post(`/datasets/${selectedDataset.id}/validate`).then(() => inspectDataset(selectedDataset.id))}
                className="btn-secondary text-xs py-1.5"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Re-Validate
              </button>
            </div>

            {report.warnings?.length > 0 && (
              <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 space-y-1 text-xs text-amber-900">
                {report.warnings.map((w, i) => (
                  <p key={i} className="flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-amber-600 shrink-0" /> {w}
                  </p>
                ))}
              </div>
            )}

            <div className="grid lg:grid-cols-12 gap-5">
              <div className="lg:col-span-5 space-y-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
                <h4 className="font-bold text-sm text-navy-900">Confirm Target &amp; Feature Columns</h4>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Column *</label>
                  <select
                    className="input-field text-xs"
                    value={targetColumn}
                    onChange={(e) => {
                      const newTarget = e.target.value
                      setTargetColumn(newTarget)
                      setSelectedFeatures((prev) => prev.filter((c) => c !== newTarget))
                    }}
                  >
                    {report.columns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Input Features ({selectedFeatures.length} selected)
                  </label>
                  <div className="max-h-48 overflow-y-auto space-y-1 bg-white p-2.5 rounded-lg border border-slate-200">
                    {report.columns
                      .filter((c) => c !== targetColumn)
                      .map((col) => (
                        <label key={col} className="flex items-center gap-2 text-xs py-0.5 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={selectedFeatures.includes(col)}
                            onChange={() => toggleFeature(col)}
                          />
                          <span className="font-medium text-navy-900">{col}</span>
                          <span className="text-slate-400 ml-auto">
                            {report.numerical_columns.includes(col) ? 'num' : 'cat'}
                          </span>
                        </label>
                      ))}
                  </div>
                </div>
                <button
                  onClick={handleSaveConfig}
                  disabled={savingConfig}
                  className="btn-primary w-full text-xs"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {savingConfig ? 'Validating...' : 'Confirm Mapping & Activate Dataset'}
                </button>
              </div>

              <div className="lg:col-span-7 overflow-x-auto">
                <h4 className="font-bold text-sm text-navy-900 mb-2">Column Statistics</h4>
                <table className="w-full text-xs text-left border border-slate-200 rounded-lg overflow-hidden">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Column</th>
                      <th className="px-3 py-2">Type</th>
                      <th className="px-3 py-2">Missing</th>
                      <th className="px-3 py-2">Unique</th>
                      <th className="px-3 py-2">Range / Mean</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.column_details?.map((cd) => (
                      <tr key={cd.name}>
                        <td className="px-3 py-2 font-semibold text-navy-900">{cd.name}</td>
                        <td className="px-3 py-2">{cd.inferred_type}</td>
                        <td className="px-3 py-2">{cd.missing_count} ({cd.missing_pct}%)</td>
                        <td className="px-3 py-2">{cd.unique_count}</td>
                        <td className="px-3 py-2 text-slate-600">
                          {cd.inferred_type === 'numerical' && cd.min !== undefined
                            ? `${cd.min} – ${cd.max} (μ=${cd.mean})`
                            : Object.keys(cd.top_values || {}).slice(0, 3).join(', ')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div className="card p-5">
            <h4 className="font-bold text-sm text-navy-900 mb-3">Dataset Preview (First 10 Rows)</h4>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr>
                    {report.columns.map((col) => (
                      <th key={col} className="px-3 py-2 font-semibold text-slate-700 whitespace-nowrap">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.preview?.map((row, idx) => (
                    <tr key={idx}>
                      {report.columns.map((col) => (
                        <td key={col} className="px-3 py-1.5 whitespace-nowrap text-slate-600">
                          {row[col] === null || row[col] === undefined ? (
                            <span className="text-rose-500 italic">NaN</span>
                          ) : (
                            String(row[col])
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
