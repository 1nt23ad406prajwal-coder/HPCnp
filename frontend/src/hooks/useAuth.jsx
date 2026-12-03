import { createContext, useContext, useEffect, useState } from 'react'
import api from '../services/api'

const AuthContext = createContext(null)

// Clear any legacy persistent localStorage session so users sign in explicitly per browser session
localStorage.removeItem('glucohpc_token')
localStorage.removeItem('glucohpc_user')

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = sessionStorage.getItem('glucohpc_user')
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = sessionStorage.getItem('glucohpc_token')
    if (!token) {
      setLoading(false)
      return
    }
    api
      .get('/me')
      .then((res) => {
        setUser(res.data.user)
        sessionStorage.setItem('glucohpc_user', JSON.stringify(res.data.user))
      })
      .catch(() => {
        sessionStorage.removeItem('glucohpc_token')
        sessionStorage.removeItem('glucohpc_user')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (credentials) => {
    const res = await api.post('/login', credentials)
    sessionStorage.setItem('glucohpc_token', res.data.token)
    sessionStorage.setItem('glucohpc_user', JSON.stringify(res.data.user))
    setUser(res.data.user)
    return res.data.user
  }

  const register = async (payload) => {
    // Register account only — do NOT auto-login; user must sign in explicitly after registering
    const res = await api.post('/register', payload)
    sessionStorage.removeItem('glucohpc_token')
    sessionStorage.removeItem('glucohpc_user')
    setUser(null)
    return res.data.user
  }

  const logout = async () => {
    try {
      await api.post('/logout')
    } catch {
      // ignore network/logout token errors
    } finally {
      sessionStorage.removeItem('glucohpc_token')
      sessionStorage.removeItem('glucohpc_user')
      setUser(null)
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
