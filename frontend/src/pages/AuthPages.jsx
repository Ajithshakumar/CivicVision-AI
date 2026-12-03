import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  LogIn,
  Mail,
  Phone,
  ShieldCheck,
  User,
  UserPlus,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { PublicNavbar } from '../layouts/AppLayout'
import api from '../services/api'

const DEMO_ACCOUNTS = [
  { label: 'Citizen', roleDesc: 'Report & track issues', email: 'citizen@civicvision.in', pass: 'Citizen@123' },
  { label: 'Municipal Officer', roleDesc: 'Verify, assign & analytics', email: 'authority@civicvision.in', pass: 'Authority@123' },
  { label: 'Field Officer', roleDesc: 'Repair & upload proof', email: 'officer@civicvision.in', pass: 'Officer@123' },
  { label: 'System Admin', roleDesc: 'Users, depts & AI settings', email: 'admin@civicvision.in', pass: 'Admin@123' },
]

function extractErrorMessage(err, fallback) {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((d) => {
        const field = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : ''
        return field ? `${field}: ${d.msg}` : d.msg
      })
      .join(' | ')
  }
  if (err?.message === 'Network Error') {
    return 'Cannot reach CivicVision server. Please verify the backend is running on port 8000.'
  }
  return fallback
}

export function LoginPage({ initialMode = 'login' }) {
  const { login, register, getDashboardPath } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState(initialMode) // 'login' | 'register'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  const [regForm, setRegForm] = useState({ full_name: '', email: '', phone: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [demoLoadingEmail, setDemoLoadingEmail] = useState('')

  const handleLoginSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const user = await login(email.trim(), password)
      navigate(getDashboardPath(user.role))
    } catch (err) {
      setError(extractErrorMessage(err, 'Login failed. Please check your email and password.'))
    } finally {
      setLoading(false)
    }
  }

  const handleRegisterSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const user = await register({
        full_name: regForm.full_name.trim(),
        email: regForm.email.trim(),
        phone: regForm.phone.trim() || null,
        password: regForm.password,
      })
      navigate(getDashboardPath(user.role))
    } catch (err) {
      setError(extractErrorMessage(err, 'Registration failed. Please check your details.'))
    } finally {
      setLoading(false)
    }
  }

  const handleQuickDemoLogin = async (acc) => {
    setError('')
    setEmail(acc.email)
    setPassword(acc.pass)
    setDemoLoadingEmail(acc.email)
    try {
      const user = await login(acc.email, acc.pass)
      navigate(getDashboardPath(user.role))
    } catch (err) {
      setError(extractErrorMessage(err, 'Demo sign-in failed.'))
    } finally {
      setDemoLoadingEmail('')
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <PublicNavbar />
      <div className="flex-1 max-w-5xl w-full mx-auto px-4 py-8 lg:py-12 grid lg:grid-cols-12 gap-8 items-center">
        {/* Left: Platform Access Guide */}
        <div className="lg:col-span-5 space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-50 border border-teal-200 text-teal-800 text-xs font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" />
            Unified Role-Based Access Portal
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0f2544] leading-tight">
            One Portal for Citizens, Authorities & Field Teams
          </h1>
          <p className="text-sm text-slate-600 leading-relaxed">
            New citizens can create an account in seconds to report road damage or civic issues. Municipal officers, field engineers, and administrators sign in here and are routed directly to their dedicated workspace.
          </p>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 space-y-2.5 text-xs text-slate-700 shadow-sm">
            <div className="font-bold text-[#0f2544]">Available Portals:</div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
              <span><b>Citizen:</b> Upload evidence, AI preview, GPS/map pin & tracking</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
              <span><b>Municipal Authority:</b> Verify, assign officers, heatmap & AI assistant</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
              <span><b>Field Officer:</b> Site navigation & before/after repair proof</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
              <span><b>Administrator:</b> Manage users, departments, categories & AI thresholds</span>
            </div>
          </div>
        </div>

        {/* Right: Sign In / Create Account Card */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 shadow-sm p-6 sm:p-8 space-y-5">
          <div className="grid grid-cols-2 p-1 rounded-xl bg-slate-100">
            <button
              type="button"
              onClick={() => {
                setMode('login')
                setError('')
              }}
              className={`py-2 rounded-lg text-xs sm:text-sm font-semibold flex items-center justify-center gap-1.5 transition-all ${
                mode === 'login' ? 'bg-white text-[#0f2544] shadow-sm' : 'text-slate-600 hover:text-[#0f2544]'
              }`}
            >
              <LogIn className="w-4 h-4" />
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register')
                setError('')
              }}
              className={`py-2 rounded-lg text-xs sm:text-sm font-semibold flex items-center justify-center gap-1.5 transition-all ${
                mode === 'register' ? 'bg-white text-[#0f2544] shadow-sm' : 'text-slate-600 hover:text-[#0f2544]'
              }`}
            >
              <UserPlus className="w-4 h-4" />
              New Citizen Register
            </button>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {error}
            </div>
          )}

          {mode === 'login' ? (
            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                    placeholder="you@example.com"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-semibold text-slate-700">Password</label>
                  <Link to="/forgot-password" className="text-xs text-teal-700 font-medium hover:underline">
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full pl-9 pr-10 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                    placeholder="Enter your password"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-[#0f2544] hover:bg-[#1e3a5f] text-white font-semibold text-sm transition-colors disabled:opacity-60"
              >
                {loading ? 'Signing in...' : 'Sign In'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegisterSubmit} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                <div className="relative">
                  <User className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={regForm.full_name}
                    onChange={(e) => setRegForm({ ...regForm, full_name: e.target.value })}
                    className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                    placeholder="Enter your full name"
                  />
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                    <input
                      type="email"
                      required
                      value={regForm.email}
                      onChange={(e) => setRegForm({ ...regForm, email: e.target.value })}
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                      placeholder="you@example.com"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Phone (Optional)</label>
                  <div className="relative">
                    <Phone className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                    <input
                      type="text"
                      value={regForm.phone}
                      onChange={(e) => setRegForm({ ...regForm, phone: e.target.value })}
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                      placeholder="+91 9876543210"
                    />
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Password (minimum 8 characters)</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={8}
                    value={regForm.password}
                    onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                    className="w-full pl-9 pr-10 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                    placeholder="At least 8 characters"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-semibold text-sm transition-colors disabled:opacity-60"
              >
                {loading ? 'Creating Citizen Account...' : 'Create Account & Continue'}
              </button>
            </form>
          )}

          {/* One-Click Demo Sign-In */}
          <div className="border-t border-slate-100 pt-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                1-Click SIH Demo Role Sign-In
              </span>
              <span className="text-[11px] text-slate-400">Instant portal access</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => {
                const isBusy = demoLoadingEmail === acc.email
                return (
                  <button
                    key={acc.email}
                    type="button"
                    disabled={Boolean(demoLoadingEmail)}
                    onClick={() => handleQuickDemoLogin(acc)}
                    className="text-left px-3 py-2.5 rounded-xl border border-slate-200 hover:border-teal-500 hover:bg-teal-50/50 transition-colors disabled:opacity-60"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-[#0f2544]">{acc.label}</span>
                      <span className="text-[10px] font-semibold text-teal-700">
                        {isBusy ? 'Signing in...' : 'Sign In →'}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-500 truncate mt-0.5">{acc.roleDesc}</div>
                  </button>
                )
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export function RegisterPage() {
  return <LoginPage initialMode="register" />
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [token, setToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [devToken, setDevToken] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const requestReset = async (e) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      const res = await api.post('/auth/forgot-password', { email: email.trim() })
      setMsg(res.data.message)
      if (res.data.dev_reset_token) {
        setDevToken(res.data.dev_reset_token)
        setToken(res.data.dev_reset_token)
      }
    } catch (e2) {
      setErr(extractErrorMessage(e2, 'Request failed'))
    }
  }

  const submitReset = async (e) => {
    e.preventDefault()
    setErr('')
    try {
      const res = await api.post('/auth/reset-password', { token, new_password: newPassword })
      setMsg(res.data.message + ' You may now sign in.')
    } catch (e2) {
      setErr(extractErrorMessage(e2, 'Reset failed'))
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <PublicNavbar />
      <div className="flex-1 flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-white rounded-2xl border border-slate-200 shadow-sm p-7 space-y-5">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-bold text-[#0f2544]">Password Recovery</h1>
            <Link to="/login" className="text-xs font-semibold text-teal-700 hover:underline">
              Back to Login
            </Link>
          </div>
          {msg && <div className="p-3 rounded-lg bg-teal-50 border border-teal-200 text-xs text-teal-800">{msg}</div>}
          {err && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}
          <form onSubmit={requestReset} className="space-y-3">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Registered email address"
              className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm"
            />
            <button className="w-full py-2.5 rounded-lg bg-[#0f2544] text-white text-sm font-semibold">
              Generate Reset Token
            </button>
          </form>

          {devToken && (
            <form onSubmit={submitReset} className="space-y-3 pt-3 border-t border-slate-200">
              <div className="text-xs text-amber-700 bg-amber-50 p-2.5 rounded-lg border border-amber-200">
                Dev Mode Reset Token prefilled. Enter your new password below:
              </div>
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="New password (min 8 chars)"
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm"
              />
              <button className="w-full py-2.5 rounded-lg bg-teal-600 text-white text-sm font-semibold">
                Reset Password
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
