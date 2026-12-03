import './ChartSetup'
import { Bar } from 'react-chartjs-2'

export default function FeatureImportanceChart({ items = [] }) {
  if (!items.length) {
    return (
      <div className="h-60 flex items-center justify-center text-sm text-slate-400">
        No feature importance data available.
      </div>
    )
  }

  const top = items.slice(0, 12)
  const data = {
    labels: top.map((i) => i.feature),
    datasets: [
      {
        label: 'Normalized Importance',
        data: top.map((i) => i.importance),
        backgroundColor: '#2563eb',
        borderRadius: 4,
      },
    ],
  }

  return (
    <div className="h-64">
      <Bar
        data={data}
        options={{
          indexAxis: 'y',
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: { x: { beginAtZero: true } },
        }}
      />
    </div>
  )
}
