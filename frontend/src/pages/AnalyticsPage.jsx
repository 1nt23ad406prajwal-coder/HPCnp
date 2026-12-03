import { useEffect, useState } from 'react'
import Layout from '../components/Layout'
import LoadingSpinner from '../components/LoadingSpinner'
import ModelComparisonChart from '../charts/ModelComparisonChart'
import RocCurveChart from '../charts/RocCurveChart'
import FeatureImportanceChart from '../charts/FeatureImportanceChart'
import RiskDistributionChart from '../charts/RiskDistributionChart'
import api, { extractErrorMessage } from '../services/api'
import { useToast } from '../hooks/useToast'

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState(null)
  const [loading, setLoading] = useState(true)
  const { addToast } = useToast()

  useEffect(() => {
    api
      .get('/analytics')
      .then((res) => setAnalytics(res.data))
      .catch((err) => addToast(extractErrorMessage(err, 'Failed to load analytics.'), 'error'))
      .finally(() => setLoading(false))
  }, [addToast])

  if (loading) {
    return (
      <Layout title="Hospital & ML Analytics" subtitle="Real evaluation metrics, ROC curve & feature importance">
        <LoadingSpinner label="Calculating analytics..." />
      </Layout>
    )
  }

  const activeModel = analytics?.active_model
  const cm = activeModel?.metrics?.confusion_matrix || []
  const ds = analytics?.dataset_statistics

  return (
    <Layout title="Hospital & ML Analytics" subtitle="Actual model evaluation metrics and dataset statistics">
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="card p-5 lg:col-span-7">
          <h3 className="font-bold text-navy-900 mb-3">Model Performance Comparison</h3>
          <ModelComparisonChart models={analytics?.models || []} />
        </div>
        <div className="card p-5 lg:col-span-5">
          <h3 className="font-bold text-navy-900 mb-3">Prediction Risk Distribution</h3>
          <RiskDistributionChart
            distribution={analytics?.prediction_distribution?.by_risk_category || []}
          />
        </div>
      </div>

      {activeModel && (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="card p-5 lg:col-span-5">
            <h3 className="font-bold text-navy-900 mb-1">
              ROC Curve — {activeModel.name} ({activeModel.version})
            </h3>
            <p className="text-xs text-slate-500 mb-3">
              ROC-AUC: {activeModel.metrics?.roc_auc ?? 'N/A'} • F1: {activeModel.metrics?.f1_score}
            </p>
            <RocCurveChart rocCurve={activeModel.metrics?.roc_curve} />
          </div>

          <div className="card p-5 lg:col-span-4">
            <h3 className="font-bold text-navy-900 mb-1">Global Feature Importance</h3>
            <p className="text-xs text-slate-500 mb-3">Active model feature weights / permutation</p>
            <FeatureImportanceChart items={activeModel.metrics?.feature_importance || []} />
          </div>

          <div className="card p-5 lg:col-span-3 space-y-3">
            <h3 className="font-bold text-navy-900">Confusion Matrix</h3>
            <p className="text-xs text-slate-500">Rows = Actual • Cols = Predicted</p>
            {cm.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-center text-xs border border-slate-200">
                  <tbody>
                    {cm.map((row, rIdx) => (
                      <tr key={rIdx}>
                        {row.map((cell, cIdx) => (
                          <td
                            key={cIdx}
                            className={`p-3 border border-slate-200 font-bold ${
                              rIdx === cIdx
                                ? 'bg-medical-100 text-navy-900'
                                : 'bg-slate-50 text-slate-600'
                            }`}
                          >
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-slate-400">Not available.</p>
            )}
            <div className="text-xs text-slate-600 space-y-1 pt-2 border-t border-slate-100">
              <p>Accuracy: <strong>{activeModel.metrics?.accuracy}</strong></p>
              <p>Precision: <strong>{activeModel.metrics?.precision}</strong></p>
              <p>Recall: <strong>{activeModel.metrics?.recall}</strong></p>
              <p>CV Mean F1: <strong>{activeModel.metrics?.cv_mean_f1 ?? 'N/A'}</strong></p>
            </div>
          </div>
        </div>
      )}

      {ds && (
        <div className="card p-5">
          <h3 className="font-bold text-navy-900 mb-2">Active Dataset Statistics: {ds.name}</h3>
          <div className="grid sm:grid-cols-4 gap-4 text-xs">
            <div className="p-3 rounded-lg bg-slate-50">
              <p className="text-slate-500">Records</p>
              <p className="text-lg font-bold text-navy-900">{ds.num_rows}</p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50">
              <p className="text-slate-500">Columns</p>
              <p className="text-lg font-bold text-navy-900">{ds.num_columns}</p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50">
              <p className="text-slate-500">Target Column</p>
              <p className="text-lg font-bold text-navy-900">{ds.current_configuration?.target_column || 'Unconfigured'}</p>
            </div>
            <div className="p-3 rounded-lg bg-slate-50">
              <p className="text-slate-500">Missing Cells</p>
              <p className="text-lg font-bold text-navy-900">{ds.validation_report?.missing_values_total ?? 0}</p>
            </div>
          </div>
        </div>
      )}
    </Layout>
  )
}
