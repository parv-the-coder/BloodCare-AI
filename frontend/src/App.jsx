import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import { Spinner } from './components/ui'
import Login from './pages/Login'
import Register from './pages/Register'

function Home() {
  const { user, loading, logout } = useAuth()
  if (loading) return <div className="p-8"><Spinner /></div>
  if (!user) return <Navigate to="/login" replace />
  return (
    <div className="p-8">
      <p>Signed in as {user.username} ({user.role}).</p>
      <button className="btn-secondary mt-4" onClick={logout}>Log out</button>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
