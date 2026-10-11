import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth'

const adminLinks = [
  ['/admin', 'Overview'],
  ['/admin/copilot', 'AI Copilot'],
  ['/admin/requests', 'Requests'],
  ['/admin/donations', 'Donations'],
  ['/admin/stock', 'Stock'],
  ['/admin/people', 'Donors & patients'],
]

export default function Layout() {
  const { user, logout } = useAuth()
  const links = user?.role === 'admin' ? adminLinks : [['/me', 'My dashboard'], ['/me/assistant', 'AI Assistant']]

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <NavLink to="/" className="flex items-center gap-2 font-semibold">
            <img src="/favicon.svg" alt="" className="size-6" />
            BloodCare <span className="text-brand-700">AI</span>
          </NavLink>
          <nav className="flex flex-1 flex-wrap gap-1" aria-label="Main">
            {links.map(([to, label]) => (
              <NavLink key={to} to={to} end
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 text-sm ${isActive ? 'bg-brand-50 font-medium text-brand-700' : 'text-stone-600 hover:bg-stone-100'}`}>
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3 text-sm">
            <span className="hidden text-stone-600 sm:inline">{user?.first_name || user?.username} · {user?.role}</span>
            <button className="btn-secondary" onClick={logout}>Log out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8"><Outlet /></main>
    </div>
  )
}
