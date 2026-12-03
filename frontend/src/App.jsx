import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './hooks/useAuth'
import { ToastProvider } from './hooks/useToast'
import ProtectedRoute from './components/ProtectedRoute'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import DashboardPage from './pages/DashboardPage'
import PatientsPage from './pages/PatientsPage'
import PatientDetailPage from './pages/PatientDetailPage'
import LabReportsPage from './pages/LabReportsPage'
import DatasetsPage from './pages/DatasetsPage'
import ModelsPage from './pages/ModelsPage'
import PredictPage from './pages/PredictPage'
import PredictionHistoryPage from './pages/PredictionHistoryPage'
import HpcBenchmarkPage from './pages/HpcBenchmarkPage'
import AnalyticsPage from './pages/AnalyticsPage'
import HospitalAdminPage from './pages/HospitalAdminPage'
import DoctorConsultationsPage from './pages/DoctorConsultationsPage'

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/login/:portalType" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
            <Route path="/patients" element={<ProtectedRoute><PatientsPage /></ProtectedRoute>} />
            <Route path="/patients/:id" element={<ProtectedRoute><PatientDetailPage /></ProtectedRoute>} />
            <Route path="/lab-reports" element={<ProtectedRoute><LabReportsPage /></ProtectedRoute>} />
            <Route path="/datasets" element={<ProtectedRoute allowedRoles={['doctor']}><DatasetsPage /></ProtectedRoute>} />
            <Route path="/models" element={<ProtectedRoute allowedRoles={['doctor']}><ModelsPage /></ProtectedRoute>} />
            <Route path="/predict" element={<ProtectedRoute><PredictPage /></ProtectedRoute>} />
            <Route path="/consultations" element={<ProtectedRoute allowedRoles={['doctor']}><DoctorConsultationsPage /></ProtectedRoute>} />
            <Route path="/predictions" element={<ProtectedRoute><PredictionHistoryPage /></ProtectedRoute>} />
            <Route path="/hpc" element={<ProtectedRoute allowedRoles={['doctor']}><HpcBenchmarkPage /></ProtectedRoute>} />
            <Route path="/analytics" element={<ProtectedRoute><AnalyticsPage /></ProtectedRoute>} />
            <Route path="/hospital" element={<ProtectedRoute allowedRoles={['doctor']}><HospitalAdminPage /></ProtectedRoute>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  )
}
