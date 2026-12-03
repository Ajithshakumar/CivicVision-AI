import { useEffect, useState } from 'react'
import { CheckCircle, Search, UserCheck, XCircle } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

export default function AuthorityComplaintsPage() {
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ departments: [], field_officers: [] })
  const [filters, setFilters] = useState({ search: '', status: '', severity: '', department_id: '' })
  const [selected, setSelected] = useState(null)
  const [duplicates, setDuplicates] = useState([])
  const [remarks, setRemarks] = useState('')
  const [assignDeptId, setAssignDeptId] = useState('')
  const [assignOfficerId, setAssignOfficerId] = useState('')
  const [nextStatus, setNextStatus] = useState('RESOLVED')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const loadComplaints = async () => {
    const params = new URLSearchParams({ page: '1', page_size: '30' })
    Object.entries(filters).forEach(([k, v]) => {
      if (v) params.append(k, v)
    })
    const res = await api.get(`/authority/complaints?${params.toString()}`)
    setItems(res.data.items)
  }

  useEffect(() => {
    api.get('/authority/departments').then((r) => setMeta(r.data))
    loadComplaints()
  }, [])

  const selectItem = async (c) => {
    setMsg('')
    setErr('')
    setSelected(c)
    setAssignDeptId(String(c.department_id || meta.departments[0]?.id || ''))
    setAssignOfficerId(String(c.assigned_officer_id || ''))
    setRemarks('')
    try {
      const dupRes = await api.get(`/authority/complaints/${c.id}/duplicates`)
      setDuplicates(dupRes.data.nearby_candidates || [])
    } catch {
      setDuplicates([])
    }
  }

  const refreshSelected = async (id) => {
    const res = await api.get(`/complaints/${id}`)
    setSelected(res.data)
    await loadComplaints()
  }

  const handleVerify = async (approved) => {
    setErr('')
    try {
      await api.post(`/authority/complaints/${selected.id}/verify`, {
        approved,
        remarks: remarks || (approved ? 'Verified by municipal authority' : 'Rejected after image review'),
        department_id: assignDeptId ? Number(assignDeptId) : null,
      })
      setMsg(approved ? 'Complaint verified.' : 'Complaint rejected.')
      await refreshSelected(selected.id)
    } catch (e) {
      setErr(e.response?.data?.detail || 'Action failed')
    }
  }

  const handleAssign = async () => {
    setErr('')
    try {
      await api.post(`/authority/complaints/${selected.id}/assign`, {
        department_id: Number(assignDeptId),
        field_officer_id: assignOfficerId ? Number(assignOfficerId) : null,
        notes: remarks || 'Dispatched to field unit',
      })
      setMsg('Complaint assigned to department / field officer.')
      await refreshSelected(selected.id)
    } catch (e) {
      setErr(e.response?.data?.detail || 'Assignment failed')
    }
  }

  const handleStatusUpdate = async () => {
    setErr('')
    try {
      await api.post(`/authority/complaints/${selected.id}/status`, {
        new_status: nextStatus,
        remarks: remarks || `Marked as ${nextStatus}`,
      })
      setMsg(`Status updated to ${nextStatus}.`)
      await refreshSelected(selected.id)
    } catch (e) {
      setErr(e.response?.data?.detail || 'Status transition failed')
    }
  }

  return (
    <PortalLayout title="Complaint Triage & Management" subtitle="Verify AI findings, assign field officers, and review repair evidence">
      <div className="space-y-5">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap gap-3 items-center">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Search ID, ward, address..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
          <select
            value={filters.severity}
            onChange={(e) => setFilters({ ...filters, severity: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
          >
            <option value="">All Severities</option>
            {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
          >
            <option value="">All Statuses</option>
            {['SUBMITTED', 'AI_ANALYZED', 'UNDER_REVIEW', 'VERIFIED', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED'].map((s) => (
              <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>
            ))}
          </select>
          <select
            value={filters.department_id}
            onChange={(e) => setFilters({ ...filters, department_id: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
          >
            <option value="">All Departments</option>
            {meta.departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <button onClick={loadComplaints} className="px-4 py-2 rounded-lg bg-[#0f2544] text-white text-xs font-semibold">
            Apply Filters
          </button>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 space-y-2.5 max-h-[75vh] overflow-y-auto pr-1">
            {items.map((c) => (
              <div
                key={c.id}
                onClick={() => selectItem(c)}
                className={`bg-white rounded-xl border p-4 cursor-pointer transition-all ${
                  selected?.id === c.id ? 'border-teal-600 ring-1 ring-teal-500' : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-[#0f2544]">{c.complaint_code}</span>
                    {c.is_demo_data && <span className="text-[10px] px-1.5 py-0.5 bg-slate-100 rounded text-slate-500">DEMO</span>}
                    <SeverityBadge severity={c.severity} />
                  </div>
                  <StatusBadge status={c.status} />
                </div>
                <div className="text-sm font-semibold text-slate-800 mt-1">{formatCategory(c.category)}</div>
                <div className="text-xs text-slate-500 mt-0.5">{c.address || c.ward_area}</div>
                <div className="text-[11px] text-slate-400 mt-1">
                  Dept: {c.department_name || 'Unassigned'} • Officer: {c.assigned_officer_name || 'None'}
                </div>
              </div>
            ))}
          </div>

          <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-5 space-y-4 h-fit">
            {selected ? (
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-lg font-extrabold text-[#0f2544]">{selected.complaint_code}</h3>
                    <div className="text-xs text-slate-500">
                      Citizen: {selected.citizen?.full_name || 'N/A'} • Priority Score: {selected.priority_score}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <SeverityBadge severity={selected.severity} />
                    <StatusBadge status={selected.status} />
                  </div>
                </div>

                {msg && <div className="p-2.5 rounded-lg bg-teal-50 border border-teal-200 text-xs text-teal-800">{msg}</div>}
                {err && <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}

                {/* Evidence Gallery (Original, Annotated, Before/After Repair) */}
                <div className="grid grid-cols-2 gap-2.5">
                  {selected.images?.map((img) => (
                    <div key={img.id} className="space-y-1">
                      <img
                        src={img.annotated_url || img.file_url}
                        alt={img.image_type}
                        className="w-full h-36 object-cover rounded-xl border border-slate-200"
                      />
                      <div className="text-[10px] font-bold text-slate-500">{img.image_type.replaceAll('_', ' ')}</div>
                    </div>
                  ))}
                </div>

                {selected.ai_summary_report?.llm_explanation && (
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700">
                    <b>AI Analysis:</b> {selected.ai_summary_report.llm_explanation}
                  </div>
                )}

                {duplicates.length > 0 && (
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                    <b>Nearby Potential Duplicates:</b>{' '}
                    {duplicates.map((d) => `${d.complaint_code} (${d.distance_meters}m, ${d.status})`).join(', ')}
                  </div>
                )}

                {/* Authority Actions */}
                <div className="space-y-3 pt-2 border-t border-slate-200">
                  <textarea
                    rows={2}
                    value={remarks}
                    onChange={(e) => setRemarks(e.target.value)}
                    placeholder="Enter verification / dispatch / resolution remarks..."
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                  />

                  <div className="flex gap-2">
                    <button
                      onClick={() => handleVerify(true)}
                      className="flex-1 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      <CheckCircle className="w-3.5 h-3.5" />
                      Verify Complaint
                    </button>
                    <button
                      onClick={() => handleVerify(false)}
                      className="flex-1 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>

                  <div className="grid sm:grid-cols-2 gap-2 pt-2">
                    <select
                      value={assignDeptId}
                      onChange={(e) => setAssignDeptId(e.target.value)}
                      className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs"
                    >
                      {meta.departments.map((d) => (
                        <option key={d.id} value={d.id}>{d.name}</option>
                      ))}
                    </select>
                    <select
                      value={assignOfficerId}
                      onChange={(e) => setAssignOfficerId(e.target.value)}
                      className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs"
                    >
                      <option value="">Select Field Officer</option>
                      {meta.field_officers.map((o) => (
                        <option key={o.id} value={o.id}>
                          {o.full_name} ({o.department_name})
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    onClick={handleAssign}
                    className="w-full py-2 rounded-lg bg-[#0f2544] hover:bg-[#1e3a5f] text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    Assign to Department & Field Officer
                  </button>

                  <div className="flex gap-2 pt-2 border-t border-slate-100">
                    <select
                      value={nextStatus}
                      onChange={(e) => setNextStatus(e.target.value)}
                      className="flex-1 px-2.5 py-2 rounded-lg border border-slate-300 text-xs"
                    >
                      {['UNDER_REVIEW', 'VERIFIED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'].map((s) => (
                        <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>
                      ))}
                    </select>
                    <button
                      onClick={handleStatusUpdate}
                      className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                    >
                      Update Status
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <div className="py-16 text-center text-xs text-slate-500">
                Select any complaint on the left to review AI detections, check duplicates, assign officers, or verify repairs.
              </div>
            )}
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}
