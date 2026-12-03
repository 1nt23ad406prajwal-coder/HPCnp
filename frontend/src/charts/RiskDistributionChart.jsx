import './ChartSetup'
import { Doughnut } from 'react-chartjs-2'

const COLORS = ['#1d4ed8', '#0ea5e9', '#f59e0b', '#dc2626', '#0f213d']

export default function RiskDistributionChart({ distribution = [] }) {
  if (!distribution.length) {
    return (
      <div className="h-56 flex items-center justify-center text-sm text-slate-400">
        No prediction records available yet.
      </div>
    )
  }

  const data = {
    labels: distribution.map((d) => d.category || d.label),
    datasets: [
      {
        data: distribution.map((d) => d.count),
        backgroundColor: COLORS.slice(0, distribution.length),
        borderWidth: 2,
        borderColor: '#ffffff',
      },
    ],
  }

  return (
    <div className="h-60">
      <Doughnut
        data={data}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 11 } } } },
        }}
      />
    </div>
  )
}
