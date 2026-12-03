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
        <span className="font-semibold">Educational Decision-Support Prototype:</span>{' '}
        Model outputs are for academic and research demonstration only. They are{' '}
        <span className="font-semibold">not</span> confirmed medical diagnoses and must
        not replace laboratory testing, clinical interpretation, or professional medical advice.
      </div>
    </div>
  )
}
