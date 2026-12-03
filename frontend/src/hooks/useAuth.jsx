import { createContext, useContext, useEffect, useState } from 'react'
import api from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem('glucohpc_user')
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('glucohpc_token')
    if (!token) {
      setLoading(false)
      return
    }
    api
      .get('/me')
      .then((res) => {
        setUser(res.data.user)
        localStorage.setItem('glucohpc_user', JSON.stringify(res.data.user))
      })
      .catch(() => {
        localStorage.removeItem('glucohpc_token')
        localStorage.removeItem('glucohpc_user')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (credentials) => {
    const res = await api.post('/login', credentials)
    localStorage.setItem('glucohpc_token', res.data.token)
    localStorage.setItem('glucohpc_user', JSON.stringify(res.data.user))
    setUser(res.data.user)
    return res.data.user
  }

  const register = async (payload) => {
    const res = await api.post('/register', payload)
    localStorage.setItem('glucohpc_token', res.data.token)
    localStorage.setItem('glucohpc_user', JSON.stringify(res.data.user))
    setUser(res.data.user)
    return res.data.user
  }

  const logout = async () => {
    try {
      await api.post('/logout')
    } catch {
      // ignore network/logout token errors
    } finally {
      localStorage.removeItem('glucohpc_token')
      localStorage.removeItem('glucohpc_user')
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
