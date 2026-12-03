import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AlertOctagon, CheckCircle2, ClipboardCheck, Clock, ShieldAlert } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

const SEV_PIE_COLORS = {
  LOW: '#10b981',
  MEDIUM: '#f59e0b',
  HIGH: '#f97316',
  CRITICAL: '#dc2626',
}

export default function AuthorityDashboard() {
  const [analytics, setAnalytics] = useState(null)
  const [priorityList, setPriorityList] = useState([])

  useEffect(() => {
    api.get('/authority/analytics').then((r) => setAnalytics(r.data))
    api.get('/authority/complaints?page=1&page_size=6').then((r) => setPriorityList(r.data.items))
  }, [])

  const kpis = analytics?.kpis || {}

  return (
    <PortalLayout title="Municipal Authority Dashboard" subtitle="Real-time infrastructure monitoring & priority triage">
      <div className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-6 gap-3.5">
          <StatCard label="Total Issues" value={kpis.total_reported ?? '—'} icon={ClipboardCheck} />
          <StatCard label="Pending Verify" value={kpis.pending_verification ?? '—'} icon={Clock} tone="text-indigo-700" />
          <StatCard label="Critical" value={kpis.critical_issues ?? '—'} icon={AlertOctagon} tone="text-red-600" />
          <StatCard label="High Priority" value={kpis.high_priority ?? '—'} icon={ShieldAlert} tone="text-orange-600" />
          <StatCard label="Assigned" value={kpis.assigned_complaints ?? '—'} icon={Clock} tone="text-cyan-700" />
          <StatCard label="Resolved" value={kpis.resolved_complaints ?? '—'} icon={CheckCircle2} tone="text-emerald-700" />
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          {/* Trend Chart */}
          <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">Complaint Intake vs Resolution Trend</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics?.trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                  <Tooltip />
                  <Line type="monotone" dataKey="reported" stroke="#0f2544" strokeWidth={2.5} name="Reported" />
                  <Line type="monotone" dataKey="resolved" stroke="#0d9488" strokeWidth={2.5} name="Resolved" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Severity Distribution */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">Severity Distribution</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics?.severity_distribution || []}
                    dataKey="count"
                    nameKey="severity"
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    label
                  >
                    {(analytics?.severity_distribution || []).map((entry) => (
                      <Cell key={entry.severity} fill={SEV_PIE_COLORS[entry.severity] || '#64748b'} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          {/* Category Distribution */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">Category Distribution</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics?.category_distribution || []} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="label" width={140} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0d9488" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Department Performance */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">
              Department Performance (Avg Resolution: {kpis.avg_resolution_hours ?? 0} hrs)
            </h3>
            <div className="space-y-3">
              {(analytics?.department_performance || []).map((d) => (
                <div key={d.department} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="flex items-center justify-between text-xs font-semibold text-[#0f2544]">
                    <span>{d.department}</span>
                    <span>{d.resolution_rate}% resolved ({d.resolved}/{d.total})</span>
                  </div>
                  <div className="w-full h-2 bg-slate-200 rounded-full mt-2 overflow-hidden">
                    <div className="h-full bg-teal-600 rounded-full" style={{ width: `${d.resolution_rate}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Priority Queue */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-sm text-[#0f2544]">Priority Action Queue</h3>
            <Link to="/authority/complaints" className="text-xs font-semibold text-teal-700 hover:underline">
              Open Full Triage Console
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Issue</th>
                  <th className="py-2 pr-3">Location</th>
                  <th className="py-2 pr-3">Severity</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Department</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {priorityList.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="py-2.5 pr-3 font-bold text-[#0f2544]">{c.complaint_code}</td>
                    <td className="py-2.5 pr-3 font-medium">{formatCategory(c.category)}</td>
                    <td className="py-2.5 pr-3 text-slate-600 max-w-xs truncate">{c.address || c.ward_area}</td>
                    <td className="py-2.5 pr-3"><SeverityBadge severity={c.severity} /></td>
                    <td className="py-2.5 pr-3"><StatusBadge status={c.status} /></td>
                    <td className="py-2.5 text-slate-700">{c.department_name || 'Unassigned'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}

function StatCard({ label, value, icon: Icon, tone = 'text-[#0f2544]' }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-500">{label}</span>
        <Icon className={`w-4 h-4 ${tone}`} />
      </div>
      <div className={`text-2xl font-extrabold mt-1 ${tone}`}>{value}</div>
    </div>
  )
}
