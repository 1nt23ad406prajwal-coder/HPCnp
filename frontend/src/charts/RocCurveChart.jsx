import './ChartSetup'
import { Line } from 'react-chartjs-2'

export default function RocCurveChart({ rocCurve }) {
  const fpr = rocCurve?.fpr || []
  const tpr = rocCurve?.tpr || []
  if (!fpr.length || !tpr.length) {
    return (
      <div className="h-60 flex items-center justify-center text-sm text-slate-400">
        ROC curve is available for binary classification models with probability output.
      </div>
    )
  }

  const data = {
    labels: fpr,
    datasets: [
      {
        label: 'ROC Curve',
        data: fpr.map((x, i) => ({ x, y: tpr[i] })),
        borderColor: '#1d4ed8',
        backgroundColor: 'rgba(29, 78, 216, 0.12)',
        fill: true,
        tension: 0.2,
        pointRadius: 2,
      },
      {
        label: 'Random Baseline',
        data: [
          { x: 0, y: 0 },
          { x: 1, y: 1 },
        ],
        borderColor: '#94a3b8',
        borderDash: [5, 5],
        pointRadius: 0,
      },
    ],
  }

  return (
    <div className="h-60">
      <Line
        data={data}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { type: 'linear', min: 0, max: 1, title: { display: true, text: 'False Positive Rate' } },
            y: { min: 0, max: 1, title: { display: true, text: 'True Positive Rate' } },
          },
          plugins: { legend: { position: 'bottom' } },
        }}
      />
    </div>
  )
}
