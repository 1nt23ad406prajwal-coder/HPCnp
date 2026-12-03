import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Cpu,
  Database,
  FileText,
  ShieldCheck,
  Sparkles,
  Stethoscope,
} from 'lucide-react'
import MedicalDisclaimer from '../components/MedicalDisclaimer'
import { useAuth } from '../hooks/useAuth'

const FEATURES = [
  {
    icon: Database,
    title: 'Dynamic Dataset Management',
    desc: 'Upload, inspect, validate, and replace compatible CSV datasets dynamically without modifying source code.',
  },
  {
    icon: BrainCircuit,
    title: 'Multi-Model ML Pipeline',
    desc: 'Train and compare Logistic Regression, Decision Tree, Random Forest, SVM, KNN, and Gradient Boosting with versioned Joblib artifacts.',
  },
  {
    icon: Sparkles,
    title: 'Explainable AI (SHAP)',
    desc: 'Inspect global feature importance and per-patient SHAP feature contributions to understand model sensitivity transparently.',
  },
  {
    icon: Cpu,
    title: 'HPC Parallel Processing',
    desc: 'Benchmark sequential vs Python Multiprocessing parallel batch inference with real speedup, efficiency, and throughput telemetry.',
  },
  {
    icon: Stethoscope,
    title: 'Hospital & Lab Workflows',
    desc: 'Role-based access control for Users and Doctors with strictly isolated personal records, profiles, and lab test history.',
  },
  {
    icon: FileText,
    title: 'Automated PDF Reporting',
    desc: 'Generate structured clinical-style ReportLab PDF summaries including parameters, model version, SHAP chart, and disclaimer.',
  },
]

const STACK = [
  'React.js + Vite',
  'Tailwind CSS',
  'Chart.js',
  'Python + Flask',
  'SQLAlchemy ORM',
  'Scikit-learn',
  'SHAP Explainability',
  'Python Multiprocessing',
  'ReportLab PDF',
]

export default function LandingPage() {
  const { user } = useAuth()

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="border-b border-slate-200 bg-white/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-navy-900 text-white flex items-center justify-center">
              <Activity className="w-5 h-5 text-medical-200" />
            </div>
            <div>
              <span className="font-bold text-lg text-navy-900">GlucoHPC</span>
              <span className="hidden sm:inline text-xs text-slate-500 ml-2">
                Diabetes Risk AI Platform
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link to="/dashboard" className="btn-primary">
                Open Dashboard <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link to="/login/user" className="btn-secondary">
                  User Login
                </Link>
                <Link to="/login/doctor" className="btn-navy">
                  Doctor Login
                </Link>
                <Link to="/register" className="btn-primary">
                  Register
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <section className="bg-gradient-to-br from-navy-900 via-navy-800 to-medical-700 text-white py-16 sm:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs font-medium text-medical-100">
              <ShieldCheck className="w-3.5 h-3.5" />
              Clinical AI, Explainability &amp; HPC Parallel Computing Platform
            </span>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              HPC-Enabled Disease Risk Prediction Using Blood Test Parameters for Diabetes
            </h1>
            <p className="text-slate-200 text-base sm:text-lg leading-relaxed max-w-2xl">
              An end-to-end clinical decision-support web platform combining dynamic CSV dataset
              management, calibrated Scikit-learn ensembles, SHAP explainability, automatic
              high-risk doctor escalation, multiprocessing HPC benchmarking, and PDF reporting.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link to={user ? '/predict' : '/login/user'} className="btn-primary bg-white text-navy-900 hover:bg-medical-50">
                User Risk Check &amp; Advice <ArrowRight className="w-4 h-4" />
              </Link>
              <Link to={user ? '/consultations' : '/login/doctor'} className="btn-secondary bg-transparent border-white/30 text-white hover:bg-white/10">
                Doctor Consultation Portal
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 bg-white/10 backdrop-blur border border-white/20 rounded-2xl p-6 space-y-4">
            <h3 className="font-semibold text-medical-100 text-sm uppercase tracking-wider">
              How the System Works
            </h3>
            <ol className="space-y-3 text-sm text-slate-100">
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-medical-500 text-white text-xs font-bold flex items-center justify-center shrink-0">1</span>
                <span>Upload any compatible diabetes CSV dataset, inspect data quality, and map target &amp; input features dynamically.</span>
              </li>
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-medical-500 text-white text-xs font-bold flex items-center justify-center shrink-0">2</span>
                <span>Train &amp; compare 6 ML algorithms with stratified splits, cross-validation, and versioned model artifacts.</span>
              </li>
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-medical-500 text-white text-xs font-bold flex items-center justify-center shrink-0">3</span>
                <span>Enter patient lab test parameters to compute risk estimates, SHAP explanations, and downloadable PDF reports.</span>
              </li>
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-medical-500 text-white text-xs font-bold flex items-center justify-center shrink-0">4</span>
                <span>Run sequential vs. parallel Python Multiprocessing batch jobs to measure real speedup and throughput.</span>
              </li>
            </ol>
          </div>
        </div>
      </section>

      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-8">
        <MedicalDisclaimer />
      </section>

      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-14">
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-navy-900">Core Platform Capabilities</h2>
          <p className="text-slate-600 text-sm mt-1">
            Engineered end-to-end with real persistence, validation, and zero simulated metrics.
          </p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="card p-6 hover:shadow-md transition-shadow">
              <div className="w-10 h-10 rounded-lg bg-medical-50 text-medical-600 flex items-center justify-center mb-4">
                <Icon className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-navy-900 text-base">{title}</h3>
              <p className="text-sm text-slate-600 mt-2 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-slate-50 border-t border-slate-200 py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <h2 className="text-lg font-bold text-navy-900 mb-4">Technology Stack</h2>
          <div className="flex flex-wrap gap-2.5">
            {STACK.map((item) => (
              <span
                key={item}
                className="px-3.5 py-1.5 rounded-full bg-white border border-slate-200 text-xs font-semibold text-navy-800 shadow-sm"
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
