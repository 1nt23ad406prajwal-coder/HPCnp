import './ChartSetup'
import { Bar } from 'react-chartjs-2'

export default function ShapContributionChart({ contributions = [] }) {
  if (!contributions.length) {
    return (
      <div className="h-56 flex items-center justify-center text-sm text-slate-400">
        No feature attribution data available.
      </div>
    )
  }

  const top = contributions.slice(0, 10)
  const data = {
    labels: top.map((c) => `${c.feature} (${c.input_value})`),
    datasets: [
      {
        label: 'Feature Contribution',
        data: top.map((c) => c.contribution),
        backgroundColor: top.map((c) => (c.contribution >= 0 ? '#dc2626' : '#0284c7')),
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
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (ctx) =>
                  `${ctx.parsed.x >= 0 ? '+' : ''}${ctx.parsed.x.toFixed(4)} (${
                    ctx.parsed.x >= 0 ? 'increases' : 'decreases'
                  } risk score)`,
              },
            },
          },
        }}
      />
    </div>
  )
}
