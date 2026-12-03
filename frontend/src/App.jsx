import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import LandingPage from './pages/LandingPage'
import { ForgotPasswordPage, LoginPage, RegisterPage } from './pages/AuthPages'
import TrackComplaintPage from './pages/TrackComplaintPage'
import CitizenDashboard from './pages/CitizenDashboard'
import ReportIssueWizard from './pages/ReportIssueWizard'
import MyComplaintsPage from './pages/MyComplaintsPage'
import AuthorityDashboard from './pages/AuthorityDashboard'
import AuthorityComplaintsPage from './pages/AuthorityComplaintsPage'
import AuthorityMapPage from './pages/AuthorityMapPage'
import AuthorityAnalyticsPage from './pages/AuthorityAnalyticsPage'
import AuthorityAssistantPage from './pages/AuthorityAssistantPage'
import OfficerDashboard from './pages/OfficerDashboard'
import AdminPortal from './pages/AdminPortal'

function ProtectedRoute({ allowedRoles, children }) {
  const { user, loading, getDashboardPath } = useAuth()
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading CivicVision AI...
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={getDashboardPath(user.role)} replace />
  }
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/track" element={<TrackComplaintPage />} />
          <Route path="/track/:complaintCode" element={<TrackComplaintPage />} />

          {/* Citizen Routes */}
          <Route
            path="/citizen/dashboard"
            element={
              <ProtectedRoute allowedRoles={['citizen', 'admin']}>
                <CitizenDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/citizen/report"
            element={
              <ProtectedRoute allowedRoles={['citizen', 'authority', 'admin']}>
                <ReportIssueWizard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/citizen/complaints"
            element={
              <ProtectedRoute allowedRoles={['citizen', 'admin']}>
                <MyComplaintsPage />
              </ProtectedRoute>
            }
          />

          {/* Authority Routes */}
          <Route
            path="/authority/dashboard"
            element={
              <ProtectedRoute allowedRoles={['authority', 'admin']}>
                <AuthorityDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/authority/complaints"
            element={
              <ProtectedRoute allowedRoles={['authority', 'admin']}>
                <AuthorityComplaintsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/authority/map"
            element={
              <ProtectedRoute allowedRoles={['authority', 'admin']}>
                <AuthorityMapPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/authority/analytics"
            element={
              <ProtectedRoute allowedRoles={['authority', 'admin']}>
                <AuthorityAnalyticsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/authority/assistant"
            element={
              <ProtectedRoute allowedRoles={['authority', 'admin']}>
                <AuthorityAssistantPage />
              </ProtectedRoute>
            }
          />

          {/* Field Officer Routes */}
          <Route
            path="/officer/dashboard"
            element={
              <ProtectedRoute allowedRoles={['field_officer', 'admin']}>
                <OfficerDashboard />
              </ProtectedRoute>
            }
          />

          {/* Admin Routes */}
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminPortal />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
