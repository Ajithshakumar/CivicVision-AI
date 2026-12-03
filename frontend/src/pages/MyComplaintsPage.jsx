import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { MessageSquarePlus, RefreshCw, Search, Upload } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

export default function MyComplaintsPage() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sortBy, setSortBy] = useState('newest')
  const [selected, setSelected] = useState(null)
  const [feedbackRating, setFeedbackRating] = useState(5)
  const [feedbackComment, setFeedbackComment] = useState('')
  const [reopenReason, setReopenReason] = useState('')
  const [msg, setMsg] = useState('')

  const load = async () => {
    const params = new URLSearchParams({ page: String(page), page_size: '8', sort_by: sortBy })
    if (search) params.append('search', search)
    if (statusFilter) params.append('status_filter', statusFilter)
    const res = await api.get(`/complaints/my?${params.toString()}`)
    setItems(res.data.items)
    setTotal(res.data.total)
  }

  useEffect(() => {
    load()
  }, [page, statusFilter, sortBy])

  const handleUploadExtraEvidence = async (complaintId, file) => {
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    await api.post(`/complaints/${complaintId}/evidence`, fd)
    setMsg('Additional evidence photo added.')
    const res = await api.get(`/complaints/${complaintId}`)
    setSelected(res.data)
    load()
  }

  const handleFeedback = async (e) => {
    e.preventDefault()
    await api.post(`/complaints/${selected.id}/feedback`, {
      rating: Number(feedbackRating),
      comment: feedbackComment,
      issue_resolved_confirmed: true,
    })
    setMsg('Thank you for confirming resolution and submitting feedback!')
    setFeedbackComment('')
    const res = await api.get(`/complaints/${selected.id}`)
    setSelected(res.data)
    load()
  }

  const handleReopen = async (e) => {
    e.preventDefault()
    await api.post(`/complaints/${selected.id}/reopen`, { reason: reopenReason })
    setMsg('Complaint reopened for municipal re-inspection.')
    setReopenReason('')
    const res = await api.get(`/complaints/${selected.id}`)
    setSelected(res.data)
    load()
  }

  return (
    <PortalLayout title="My Complaints" subtitle="Search, filter, add evidence, and review resolutions">
      <div className="space-y-5">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap gap-3 items-center">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="Search by Complaint ID or address..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1)
              setStatusFilter(e.target.value)
            }}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm"
          >
            <option value="">All Statuses</option>
            {['SUBMITTED', 'AI_ANALYZED', 'UNDER_REVIEW', 'VERIFIED', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED', 'REOPENED', 'REJECTED'].map((s) => (
              <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>
            ))}
          </select>
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 text-sm">
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="priority">Highest Priority</option>
          </select>
          <button onClick={() => { setPage(1); load() }} className="px-4 py-2 rounded-lg bg-[#0f2544] text-white text-sm font-semibold">
            Filter
          </button>
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-3">
            {items.map((c) => (
              <div
                key={c.id}
                onClick={() => { setMsg(''); setSelected(c) }}
                className={`bg-white rounded-2xl border p-4 cursor-pointer transition-all ${
                  selected?.id === c.id ? 'border-teal-600 ring-1 ring-teal-500' : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-[#0f2544]">{c.complaint_code}</span>
                    <StatusBadge status={c.status} />
                    <SeverityBadge severity={c.severity} />
                  </div>
                  <span className="text-xs text-slate-400">{new Date(c.created_at).toLocaleDateString()}</span>
                </div>
                <div className="font-semibold text-sm text-slate-900 mt-1.5">{formatCategory(c.category)}</div>
                <div className="text-xs text-slate-500 mt-0.5">{c.address || `${c.latitude}, ${c.longitude}`}</div>
              </div>
            ))}

            {total > 8 && (
              <div className="flex items-center justify-between pt-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold disabled:opacity-40"
                >
                  Previous
                </button>
                <span className="text-xs text-slate-500">Page {page} • {total} total</span>
                <button
                  disabled={page * 8 >= total}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4 h-fit">
            {selected ? (
              <>
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-base text-[#0f2544]">{selected.complaint_code}</h3>
                  <Link to={`/track/${selected.complaint_code}`} className="text-xs font-semibold text-teal-700 hover:underline">
                    Full Timeline
                  </Link>
                </div>
                {msg && <div className="p-2.5 rounded-lg bg-teal-50 text-teal-800 text-xs">{msg}</div>}
                {selected.images?.[0] && (
                  <img
                    src={selected.images[0].annotated_url || selected.images[0].file_url}
                    alt="Evidence"
                    className="w-full h-40 object-cover rounded-xl border border-slate-200"
                  />
                )}
                <div className="text-xs text-slate-600 space-y-1">
                  <div><b>Department:</b> {selected.department_name || 'Pending'}</div>
                  <div><b>Remarks:</b> {selected.authority_remarks || 'Awaiting officer review'}</div>
                </div>

                {/* Upload Additional Evidence */}
                <label className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-300 text-xs font-semibold text-[#0f2544] cursor-pointer hover:bg-slate-50">
                  <Upload className="w-3.5 h-3.5 text-teal-600" />
                  Add Additional Evidence
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => handleUploadExtraEvidence(selected.id, e.target.files?.[0])}
                  />
                </label>

                {/* Feedback / Reopen if RESOLVED or CLOSED */}
                {['RESOLVED', 'CLOSED'].includes(selected.status) && (
                  <div className="pt-3 border-t border-slate-200 space-y-4">
                    <form onSubmit={handleFeedback} className="space-y-2">
                      <div className="text-xs font-bold text-[#0f2544] flex items-center gap-1.5">
                        <MessageSquarePlus className="w-3.5 h-3.5 text-teal-600" />
                        Confirm Resolution & Feedback
                      </div>
                      <select
                        value={feedbackRating}
                        onChange={(e) => setFeedbackRating(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs"
                      >
                        <option value={5}>5 - Excellent Repair</option>
                        <option value={4}>4 - Good</option>
                        <option value={3}>3 - Satisfactory</option>
                        <option value={2}>2 - Needs Improvement</option>
                        <option value={1}>1 - Poor</option>
                      </select>
                      <textarea
                        rows={2}
                        value={feedbackComment}
                        onChange={(e) => setFeedbackComment(e.target.value)}
                        placeholder="Share feedback on repair quality..."
                        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs"
                      />
                      <button className="w-full py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">
                        Submit Feedback
                      </button>
                    </form>

                    <form onSubmit={handleReopen} className="space-y-2 pt-2 border-t border-slate-100">
                      <div className="text-xs font-bold text-rose-700 flex items-center gap-1.5">
                        <RefreshCw className="w-3.5 h-3.5" />
                        Issue Not Resolved? Reopen
                      </div>
                      <input
                        type="text"
                        required
                        minLength={5}
                        value={reopenReason}
                        onChange={(e) => setReopenReason(e.target.value)}
                        placeholder="Explain why issue remains unresolved..."
                        className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs"
                      />
                      <button className="w-full py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold">
                        Reopen Complaint
                      </button>
                    </form>
                  </div>
                )}
              </>
            ) : (
              <div className="text-center text-xs text-slate-500 py-10">
                Select a complaint from the list to inspect details, add evidence, or submit feedback.
              </div>
            )}
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}
