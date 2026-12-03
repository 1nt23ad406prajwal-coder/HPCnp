import { useCallback, useEffect, useState } from 'react'
import { Cpu, Gauge, Info, Play } from 'lucide-react'
import Layout from '../components/Layout'
import StatCard from '../components/StatCard'
import LoadingSpinner from '../components/LoadingSpinner'
import HpcBenchmarkChart from '../charts/HpcBenchmarkChart'
import api, { extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function HpcBenchmarkPage() {
  const [benchmarks, setBenchmarks] = useState([])
  const [models, setModels] = useState([])
  const [cpuCount, setCpuCount] = useState(4)
  const [recordCount, setRecordCount] = useState(1500)
  const [workerCount, setWorkerCount] = useState(4)
  const [modelId, setModelId] = useState('')
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const { addToast } = useToast()

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [hRes, mRes] = await Promise.all([api.get('/hpc/benchmark'), api.get('/models')])
      setBenchmarks(hRes.data.benchmarks || [])
      const cpus = hRes.data.cpu_count || 4
      setCpuCount(cpus)
      setWorkerCount((prev) => Math.min(prev, cpus))
      const mdls = mRes.data.models || []
      setModels(mdls)
      if (!modelId && mdls.length > 0) {
        const active = mdls.find((m) => m.is_active) || mdls[0]
        setModelId(String(active.id))
      }
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load HPC benchmarks.'), 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast, modelId])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleRunBenchmark = async (e) => {
    e.preventDefault()
    setRunning(true)
    try {
      const res = await api.post('/hpc/benchmark', {
        model_id: modelId ? Number(modelId) : undefined,
        record_count: Number(recordCount),
        worker_count: Number(workerCount),
      })
      addToast(
        `Benchmark complete: ${res.data.benchmark.speedup}x speedup (${
          res.data.results_match ? 'outputs verified identical' : 'check output'
        }).`,
        'success'
      )
      loadData()
    } catch (err) {
      addToast(extractErrorMessage(err, 'HPC benchmark failed.'), 'error')
    } finally {
      setRunning(false)
    }
  }

  const latest = benchmarks[0]

  return (
    <Layout
      title="HPC Parallel Processing & Benchmarking"
      subtitle="Local Python Multiprocessing batch inference engine inspired by HPC principles"
    >
      <div className="rounded-xl bg-medical-50 border border-medical-200 p-4 text-xs text-navy-900 flex items-start gap-2.5">
        <Info className="w-4 h-4 text-medical-600 shrink-0 mt-0.5" />
        <div>
          <strong>Honest Architecture Note:</strong> This module executes a local multi-process
          parallel batch engine using Python <code className="font-mono">multiprocessing</code>{' '}
          across {cpuCount} detected logical CPU cores (not a remote supercomputer cluster). On
          small workloads (e.g., &lt; 300 records), Windows process spawn and IPC serialization
          overhead can make parallel execution slower than sequential execution.
        </div>
      </div>

      {latest && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Sequential Time"
            value={`${latest.sequential_time_sec.toFixed(4)}s`}
            subtitle={`${latest.sequential_throughput} rec/sec`}
            icon={Gauge}
            accent="navy"
          />
          <StatCard
            title="Parallel Time"
            value={`${latest.parallel_time_sec.toFixed(4)}s`}
            subtitle={`${latest.parallel_throughput} rec/sec`}
            icon={Cpu}
            accent="blue"
          />
          <StatCard
            title="Speedup"
            value={`${latest.speedup}x`}
            subtitle={`${latest.worker_count} worker processes`}
            icon={Cpu}
            accent="emerald"
          />
          <StatCard
            title="Parallel Efficiency"
            value={`${latest.efficiency_pct}%`}
            subtitle={
              latest.cpu_utilization_pct !== null
                ? `CPU Util: ${latest.cpu_utilization_pct}%`
                : `${latest.total_records} records`
            }
            icon={Gauge}
            accent="amber"
          />
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-5">
          <h3 className="font-bold text-navy-900 mb-4">Run Reproducible HPC Benchmark</h3>
          <form onSubmit={handleRunBenchmark} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Trained Model</label>
              <select
                className="input-field text-xs"
                value={modelId}
                onChange={(e) => setModelId(e.target.value)}
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.version}) {m.is_active ? '[Active]' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Workload Size (Records)
              </label>
              <input
                type="number"
                min={20}
                max={20000}
                className="input-field text-xs"
                value={recordCount}
                onChange={(e) => setRecordCount(e.target.value)}
                required
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Try 100 vs 2,500+ records to observe spawn overhead vs parallel speedup.
              </p>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Worker Processes (Detected CPUs: {cpuCount})
              </label>
              <input
                type="number"
                min={1}
                max={16}
                className="input-field text-xs"
                value={workerCount}
                onChange={(e) => setWorkerCount(e.target.value)}
                required
              />
            </div>
            <button type="submit" disabled={running || !models.length} className="btn-primary w-full">
              <Play className="w-4 h-4" />
              {running ? 'Running Sequential vs Parallel...' : 'Run Benchmark Comparison'}
            </button>
          </form>
        </div>

        <div className="card p-5 lg:col-span-7">
          <h3 className="font-bold text-navy-900 mb-3">Sequential vs Parallel Execution Time</h3>
          <HpcBenchmarkChart benchmarks={benchmarks} />
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200">
          <h3 className="font-bold text-navy-900">Benchmark History</h3>
        </div>
        {loading ? (
          <LoadingSpinner label="Loading benchmark history..." />
        ) : benchmarks.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No benchmarks recorded yet. Run your first comparison above.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Benchmark ID</th>
                  <th className="px-4 py-3">Records</th>
                  <th className="px-4 py-3">Workers</th>
                  <th className="px-4 py-3">Seq Time</th>
                  <th className="px-4 py-3">Par Time</th>
                  <th className="px-4 py-3">Throughput (Seq / Par)</th>
                  <th className="px-4 py-3">Speedup</th>
                  <th className="px-4 py-3">Efficiency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {benchmarks.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-medical-700">{b.benchmark_uid}</td>
                    <td className="px-4 py-3">{b.total_records}</td>
                    <td className="px-4 py-3">{b.worker_count}</td>
                    <td className="px-4 py-3">{b.sequential_time_sec?.toFixed(4)}s</td>
                    <td className="px-4 py-3 font-semibold text-navy-900">{b.parallel_time_sec?.toFixed(4)}s</td>
                    <td className="px-4 py-3">
                      {b.sequential_throughput} / {b.parallel_throughput} rec/s
                    </td>
                    <td className="px-4 py-3 font-bold text-emerald-700">{b.speedup}x</td>
                    <td className="px-4 py-3">{b.efficiency_pct}%</td>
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
