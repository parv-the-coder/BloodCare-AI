import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, tokens } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const reload = useCallback(async () => {
    if (!tokens.access) { setUser(null); setLoading(false); return null }
    try {
      const me = await api('/auth/me')
      setUser(me)
      return me
    } catch {
      tokens.clear()
      setUser(null)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { reload() }, [reload])

  const login = async (username, password) => {
    tokens.set(await api('/auth/token', { method: 'POST', body: { username, password }, auth: false }))
    return reload()
  }

  const logout = () => { tokens.clear(); setUser(null) }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, reload }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
