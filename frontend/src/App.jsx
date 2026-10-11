import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import Login from './pages/Login'
import Register from './pages/Register'
import AdminOverview from './pages/AdminOverview'
import Copilot from './pages/Copilot'
import AdminRequests from './pages/AdminRequests'
import AdminDonations from './pages/AdminDonations'
import AdminStock from './pages/AdminStock'
import AdminPeople from './pages/AdminPeople'
import UserHome from './pages/UserHome'
import Assistant from './pages/Assistant'

function RequireRole({ roles, children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8"><Spinner /></div>
  if (!user) return <Navigate to="/login" replace />
  if (!roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}

function Home() {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8"><Spinner /></div>
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={user.role === 'admin' ? '/admin' : '/me'} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<RequireRole roles={['admin']}><Layout /></RequireRole>}>
        <Route path="/admin" element={<AdminOverview />} />
        <Route path="/admin/copilot" element={<Copilot />} />
        <Route path="/admin/requests" element={<AdminRequests />} />
        <Route path="/admin/donations" element={<AdminDonations />} />
        <Route path="/admin/stock" element={<AdminStock />} />
        <Route path="/admin/people" element={<AdminPeople />} />
      </Route>
      <Route element={<RequireRole roles={['donor', 'patient']}><Layout /></RequireRole>}>
        <Route path="/me" element={<UserHome />} />
        <Route path="/me/assistant" element={<Assistant />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
