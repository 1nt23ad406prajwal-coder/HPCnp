import './ChartSetup'
import { Bar } from 'react-chartjs-2'

export default function HpcBenchmarkChart({ benchmarks = [] }) {
  if (!benchmarks.length) {
    return (
      <div className="h-60 flex items-center justify-center text-sm text-slate-400">
        Run a benchmark to compare sequential and parallel execution times.
      </div>
    )
  }

  const recent = [...benchmarks].slice(0, 8).reverse()
  const data = {
    labels: recent.map((b) => `${b.total_records} recs (${b.worker_count}w)`),
    datasets: [
      {
        label: 'Sequential Time (s)',
        data: recent.map((b) => b.sequential_time_sec),
        backgroundColor: '#94a3b8',
      },
      {
        label: 'Parallel Time (s)',
        data: recent.map((b) => b.parallel_time_sec),
        backgroundColor: '#1d4ed8',
      },
    ],
  }

  return (
    <div className="h-64">
      <Bar
        data={data}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true, title: { display: true, text: 'Seconds' } } },
          plugins: { legend: { position: 'bottom' } },
        }}
      />
    </div>
  )
}
