import { AlertTriangle } from 'lucide-react'

export default function MedicalDisclaimer({ compact = false }) {
  return (
    <div
      className={`rounded-xl border border-amber-200 bg-amber-50/90 text-amber-950 ${
        compact ? 'px-3.5 py-2 text-xs' : 'p-4 text-sm'
      } flex items-start gap-2.5`}
    >
      <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
      <div>
        <span className="font-semibold">Clinical AI Decision Support:</span>{' '}
        Predictions assist diabetes risk screening and physician review. They are{' '}
        <span className="font-semibold">not</span> a standalone diagnosis and must
        not replace laboratory testing, clinical interpretation, or professional medical advice.
      </div>
    </div>
  )
}
