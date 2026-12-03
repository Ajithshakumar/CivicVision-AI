import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Camera,
  CheckCheck,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Search,
  Settings,
  ShieldCheck,
  Wrench,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

export function PublicNavbar() {
  const { user, logout, getDashboardPath } = useAuth()
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/')
  }

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-[#0f2544] flex items-center justify-center text-teal-400 shadow-sm">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <span className="font-bold text-lg text-[#0f2544] tracking-tight">CivicVision</span>
            <span className="ml-1 text-xs font-semibold px-1.5 py-0.5 rounded bg-teal-50 text-teal-700 border border-teal-200">
              AI
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          <Link to="/" className="hover:text-[#0f2544] transition-colors">Home</Link>
          <Link to="/citizen/report" className="hover:text-[#0f2544] transition-colors">Report an Issue</Link>
          <Link to="/track" className="hover:text-[#0f2544] transition-colors">Track Complaint</Link>
          <a href="/#about" className="hover:text-[#0f2544] transition-colors">About</a>
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {user ? (
            <>
              <Link
                to={getDashboardPath(user.role)}
                className="px-4 py-2 rounded-lg text-sm font-semibold bg-[#0f2544] text-white hover:bg-[#1e3a5f] transition-colors"
              >
                Open Portal ({user.role.replace('_', ' ')})
              </Link>
              <button
                onClick={handleLogout}
                className="p-2 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50 transition-colors"
                title="Logout"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="px-3.5 py-2 text-sm font-semibold text-slate-700 hover:text-[#0f2544]">
                Login
              </Link>
              <Link
                to="/register"
                className="px-4 py-2 rounded-lg text-sm font-semibold bg-teal-600 text-white hover:bg-teal-700 shadow-sm transition-colors"
              >
                Register
              </Link>
            </>
          )}
        </div>

        <button className="md:hidden p-2 text-slate-700" onClick={() => setOpen(!open)}>
          {open ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {open && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-2">
          <Link to="/" onClick={() => setOpen(false)} className="block py-1.5 text-sm font-medium text-slate-700">Home</Link>
          <Link to="/citizen/report" onClick={() => setOpen(false)} className="block py-1.5 text-sm font-medium text-slate-700">Report an Issue</Link>
          <Link to="/track" onClick={() => setOpen(false)} className="block py-1.5 text-sm font-medium text-slate-700">Track Complaint</Link>
          {user ? (
            <Link
              to={getDashboardPath(user.role)}
              onClick={() => setOpen(false)}
              className="block py-2 text-center rounded-lg bg-[#0f2544] text-white text-sm font-semibold"
            >
              Open Dashboard
            </Link>
          ) : (
            <div className="flex gap-2 pt-2">
              <Link to="/login" className="flex-1 py-2 text-center border border-slate-300 rounded-lg text-sm font-semibold">Login</Link>
              <Link to="/register" className="flex-1 py-2 text-center bg-teal-600 text-white rounded-lg text-sm font-semibold">Register</Link>
            </div>
          )}
        </div>
      )}
    </header>
  )
}

const ROLE_MENUS = {
  citizen: [
    { to: '/citizen/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/citizen/report', label: 'Report an Issue', icon: Camera },
    { to: '/citizen/complaints', label: 'My Complaints', icon: ClipboardList },
    { to: '/track', label: 'Track by ID', icon: Search },
  ],
  authority: [
    { to: '/authority/dashboard', label: 'Overview', icon: LayoutDashboard },
    { to: '/authority/complaints', label: 'Complaints Triage', icon: ClipboardList },
    { to: '/authority/map', label: 'Geo Monitoring', icon: MapPin },
    { to: '/authority/analytics', label: 'Analytics & Reports', icon: BarChart3 },
    { to: '/authority/assistant', label: 'AI Assistant', icon: Bot },
  ],
  field_officer: [
    { to: '/officer/dashboard', label: 'Assigned Repairs', icon: Wrench },
    { to: '/track', label: 'Track Lookup', icon: Search },
  ],
  admin: [
    { to: '/admin', label: 'System Admin', icon: Settings },
    { to: '/authority/dashboard', label: 'Authority Overview', icon: LayoutDashboard },
    { to: '/authority/complaints', label: 'All Complaints', icon: ClipboardList },
    { to: '/authority/map', label: 'Geo Monitoring', icon: MapPin },
    { to: '/authority/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/authority/assistant', label: 'AI Assistant', icon: Bot },
  ],
}

export function PortalLayout({ title, subtitle, children }) {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [notifications, setNotifications] = useState({ unread_count: 0, items: [] })

  const navItems = ROLE_MENUS[user?.role] || ROLE_MENUS.citizen

  const fetchNotifications = async () => {
    try {
      const res = await api.get('/notifications')
      setNotifications(res.data)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    if (user) fetchNotifications()
  }, [user, location.pathname])

  const markAllRead = async () => {
    await api.post('/notifications/read-all')
    fetchNotifications()
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-[#0f2544] text-slate-100 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-white/10">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-teal-500/20 border border-teal-400/40 flex items-center justify-center text-teal-300">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-white leading-tight">CivicVision AI</div>
              <div className="text-[11px] text-teal-300 uppercase tracking-wider">{user?.role?.replace('_', ' ')}</div>
            </div>
          </Link>
          <button className="lg:hidden text-slate-300" onClick={() => setSidebarOpen(false)}>
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = location.pathname === item.to
            return (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  active ? 'bg-teal-600 text-white shadow-sm' : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {item.label}
              </Link>
            )
          })}
        </nav>

        <div className="p-4 border-t border-white/10">
          <div className="mb-3">
            <div className="text-sm font-semibold text-white truncate">{user?.full_name}</div>
            <div className="text-xs text-slate-400 truncate">{user?.email}</div>
            {user?.department_name && (
              <div className="text-[11px] text-teal-300 mt-0.5 truncate">{user.department_name}</div>
            )}
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg bg-white/10 hover:bg-red-500/20 text-slate-200 hover:text-red-200 text-xs font-semibold transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button className="lg:hidden p-2 rounded-lg hover:bg-slate-100" onClick={() => setSidebarOpen(true)}>
              <Menu className="w-5 h-5 text-slate-700" />
            </button>
            <div className="min-w-0">
              <h1 className="text-lg font-bold text-[#0f2544] truncate">{title}</h1>
              {subtitle && <p className="text-xs text-slate-500 truncate">{subtitle}</p>}
            </div>
          </div>

          <div className="flex items-center gap-3 relative">
            <Link
              to="/"
              className="hidden sm:inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-[#0f2544] px-2.5 py-1.5 rounded-lg border border-slate-200"
            >
              <Activity className="w-3.5 h-3.5 text-teal-600" />
              Public Portal
            </Link>

            <button
              onClick={() => setNotifOpen(!notifOpen)}
              className="relative p-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4" />
              {notifications.unread_count > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
                  {notifications.unread_count}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-12 w-80 sm:w-96 bg-white rounded-xl shadow-xl border border-slate-200 z-50 overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between bg-slate-50">
                  <span className="text-sm font-bold text-[#0f2544]">Notifications</span>
                  <button
                    onClick={markAllRead}
                    className="text-xs font-semibold text-teal-700 hover:text-teal-800 inline-flex items-center gap-1"
                  >
                    <CheckCheck className="w-3.5 h-3.5" />
                    Mark all read
                  </button>
                </div>
                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                  {notifications.items.length === 0 ? (
                    <div className="p-6 text-center text-xs text-slate-500">No notifications yet.</div>
                  ) : (
                    notifications.items.map((n) => (
                      <div key={n.id} className={`p-3.5 text-xs ${n.is_read ? 'bg-white' : 'bg-teal-50/50'}`}>
                        <div className="font-semibold text-slate-900">{n.title}</div>
                        <div className="text-slate-600 mt-0.5">{n.message}</div>
                        <div className="text-[10px] text-slate-400 mt-1">
                          {new Date(n.created_at).toLocaleString()}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  )
}
