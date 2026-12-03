import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Camera, CheckCircle2, Clock, FileWarning, PlusCircle } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

export default function CitizenDashboard() {
  const [data, setData] = useState(null)
  const [notifications, setNotifications] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.get('/complaints/my?page=1&page_size=5'), api.get('/notifications')])
      .then(([cRes, nRes]) => {
        setData(cRes.data)
        setNotifications(nRes.data.items || [])
      })
      .finally(() => setLoading(false))
  }, [])

  const summary = data?.summary || { total: 0, pending: 0, in_progress: 0, resolved: 0 }
  const recent = data?.items || []

  return (
    <PortalLayout title="Citizen Dashboard" subtitle="Monitor your submitted civic infrastructure complaints">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div>
            <h2 className="text-base font-bold text-[#0f2544]">Need to report a civic issue?</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Upload a photograph and let CivicVision AI detect, assess severity, and route it automatically.
            </p>
          </div>
          <Link
            to="/citizen/report"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold shadow-sm"
          >
            <Camera className="w-4 h-4" />
            Quick Report Issue
          </Link>
        </div>

        {/* Summary KPIs */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Total Submitted" value={summary.total} icon={PlusCircle} tone="bg-slate-100 text-[#0f2544]" />
          <KpiCard label="Pending Review" value={summary.pending} icon={FileWarning} tone="bg-sky-50 text-sky-700" />
          <KpiCard label="In Progress" value={summary.in_progress} icon={Clock} tone="bg-amber-50 text-amber-700" />
          <KpiCard label="Resolved" value={summary.resolved} icon={CheckCircle2} tone="bg-emerald-50 text-emerald-700" />
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          {/* Recent Complaints & Timeline */}
          <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-bold text-sm text-[#0f2544]">Recent Complaints</h3>
              <Link to="/citizen/complaints" className="text-xs font-semibold text-teal-700 hover:underline">
                View All
              </Link>
            </div>
            {loading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-16 bg-slate-100 rounded-xl animate-pulse" />
                ))}
              </div>
            ) : recent.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-500">
                You have not submitted any complaints yet. Click &ldquo;Quick Report Issue&rdquo; to submit your first report.
              </div>
            ) : (
              <div className="space-y-3">
                {recent.map((c) => (
                  <div
                    key={c.id}
                    className="p-3.5 rounded-xl border border-slate-200 hover:border-teal-400 transition-colors flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-xs text-[#0f2544]">{c.complaint_code}</span>
                        <SeverityBadge severity={c.severity} />
                        <StatusBadge status={c.status} />
                      </div>
                      <div className="text-sm font-semibold text-slate-800 mt-1">{formatCategory(c.category)}</div>
                      <div className="text-xs text-slate-500 truncate">{c.address || `${c.latitude}, ${c.longitude}`}</div>
                    </div>
                    <Link
                      to={`/track/${c.complaint_code}`}
                      className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-[#0f2544] hover:bg-slate-50"
                    >
                      Timeline
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Notifications Panel */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-4">
              <Bell className="w-4 h-4 text-teal-600" />
              <h3 className="font-bold text-sm text-[#0f2544]">Recent Notifications</h3>
            </div>
            <div className="space-y-2.5">
              {notifications.length === 0 ? (
                <div className="text-xs text-slate-500 py-6 text-center">No notifications yet.</div>
              ) : (
                notifications.slice(0, 6).map((n) => (
                  <div key={n.id} className={`p-3 rounded-xl border text-xs ${n.is_read ? 'border-slate-200 bg-white' : 'border-teal-200 bg-teal-50/50'}`}>
                    <div className="font-semibold text-[#0f2544]">{n.title}</div>
                    <div className="text-slate-600 mt-0.5">{n.message}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}

function KpiCard({ label, value, icon: Icon, tone }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex items-center gap-3.5">
      <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${tone}`}>
        <Icon className="w-5 h-5" />
      </div>
      <div>
        <div className="text-2xl font-extrabold text-[#0f2544]">{value}</div>
        <div className="text-xs text-slate-500">{label}</div>
      </div>
    </div>
  )
}
