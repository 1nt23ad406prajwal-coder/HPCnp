import './ChartSetup'
import { Bar } from 'react-chartjs-2'

export default function ModelComparisonChart({ models = [] }) {
  const valid = models.filter((m) => m.metrics || m.f1_score !== undefined)
  if (!valid.length) {
    return (
      <div className="h-64 flex items-center justify-center text-sm text-slate-400">
        Train models to compare evaluation metrics.
      </div>
    )
  }

  const labels = valid.map((m) => `${m.name} (${m.version})`)
  const getMetric = (m, key) => (m.metrics ? m.metrics[key] : m[key]) ?? 0

  const data = {
    labels,
    datasets: [
      {
        label: 'Accuracy',
        data: valid.map((m) => getMetric(m, 'accuracy')),
        backgroundColor: '#93c5fd',
      },
      {
        label: 'F1-Score',
        data: valid.map((m) => getMetric(m, 'f1_score')),
        backgroundColor: '#1d4ed8',
      },
      {
        label: 'ROC-AUC',
        data: valid.map((m) => getMetric(m, 'roc_auc')),
        backgroundColor: '#0f213d',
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
          scales: {
            y: { beginAtZero: true, max: 1 },
          },
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } },
          },
        }}
      />
    </div>
  )
}
