import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 120000,
})

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('glucohpc_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname
      if (!path.startsWith('/login') && path !== '/register' && path !== '/') {
        sessionStorage.removeItem('glucohpc_token')
        sessionStorage.removeItem('glucohpc_user')
        window.location.href = '/login/user'
      }
    }
    return Promise.reject(error)
  }
)

export function extractErrorMessage(err, fallback = 'Request failed') {
  return err?.response?.data?.error || err?.message || fallback
}

export async function downloadPredictionReportPdf(predictionId, predictionUid) {
  const response = await api.get(`/reports/${predictionId}/pdf`, {
    responseType: 'blob',
  })
  const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
  const link = document.createElement('a')
  link.href = blobUrl
  link.setAttribute('download', `${predictionUid || predictionId}_diabetes_risk_report.pdf`)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(blobUrl)
}

export default api
