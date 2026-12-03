import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Download, FileSpreadsheet, FileText } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import api from '../services/api'

export default function AuthorityAnalyticsPage() {
  const [data, setData] = useState(null)
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [includeDemo, setIncludeDemo] = useState(true)

  const load = async () => {
    const params = new URLSearchParams({ include_demo: String(includeDemo) })
    if (dateFrom) params.append('date_from', dateFrom)
    if (dateTo) params.append('date_to', dateTo)
    const res = await api.get(`/authority/analytics?${params.toString()}`)
    setData(res.data)
  }

  useEffect(() => {
    load()
  }, [includeDemo])

  const downloadReport = async (format) => {
    const res = await api.get(`/authority/reports/export?format=${format}`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `civicvision_report.${format}`)
    document.body.appendChild(link)
    link.click()
    link.remove()
  }

  const kpis = data?.kpis || {}

  return (
    <PortalLayout title="Analytics & Performance Reports" subtitle="Database-backed infrastructure hotspots, SLA metrics & CSV/PDF export">
      <div className="space-y-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-600">From:</span>
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300" />
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-600">To:</span>
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300" />
          </div>
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
            <input type="checkbox" checked={includeDemo} onChange={(e) => setIncludeDemo(e.target.checked)} />
            Include Synthetic Demo Records
          </label>
          <button onClick={load} className="px-4 py-2 rounded-lg bg-[#0f2544] text-white text-xs font-semibold">
            Refresh
          </button>

          <div className="ml-auto flex gap-2">
            <button
              onClick={() => downloadReport('csv')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-[#0f2544] hover:bg-slate-50"
            >
              <FileSpreadsheet className="w-3.5 h-3.5 text-teal-600" />
              Export CSV
            </button>
            <button
              onClick={() => downloadReport('pdf')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold"
            >
              <FileText className="w-3.5 h-3.5" />
              Export PDF
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <MetricBox label="Total Complaints" value={kpis.total_reported ?? 0} />
          <MetricBox label="Resolution Rate" value={`${kpis.resolution_rate_pct ?? 0}%`} />
          <MetricBox label="Avg Resolution Time" value={`${kpis.avg_resolution_hours ?? 0} hrs`} />
          <MetricBox label="Critical Backlog" value={kpis.critical_issues ?? 0} />
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">Most Affected Wards / Repeat Locations</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.area_analysis || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="area" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0f2544" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-bold text-sm text-[#0f2544] mb-4">Status Breakdown</h3>
            <div className="space-y-2.5">
              {(data?.status_distribution || []).map((st) => (
                <div key={st.status} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="font-semibold text-[#0f2544]">{st.status.replaceAll('_', ' ')}</span>
                  <span className="font-bold text-teal-700">{st.count}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}

function MetricBox({ label, value }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="text-2xl font-extrabold text-[#0f2544] mt-1">{value}</div>
    </div>
  )
}
