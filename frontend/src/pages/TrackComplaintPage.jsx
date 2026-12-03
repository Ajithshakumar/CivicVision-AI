import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { CheckCircle2, Clock, MapPin, Search, ShieldAlert } from 'lucide-react'
import { PublicNavbar } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

const LIFECYCLE_STEPS = [
  'SUBMITTED',
  'AI_ANALYZED',
  'UNDER_REVIEW',
  'VERIFIED',
  'ASSIGNED',
  'IN_PROGRESS',
  'RESOLVED',
  'CLOSED',
]

export default function TrackComplaintPage() {
  const { complaintCode } = useParams()
  const navigate = useNavigate()
  const [query, setQuery] = useState(complaintCode || 'CV-2026-00101')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const fetchComplaint = async (code) => {
    if (!code?.trim()) return
    setLoading(true)
    setError('')
    try {
      const res = await api.get(`/complaints/track/${code.trim()}`)
      setData(res.data)
    } catch (err) {
      setData(null)
      setError(err.response?.data?.detail || 'Complaint ID not found.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (complaintCode) {
      setQuery(complaintCode)
      fetchComplaint(complaintCode)
    }
  }, [complaintCode])

  const handleSearch = (e) => {
    e.preventDefault()
    if (!query.trim()) return
    navigate(`/track/${query.trim().toUpperCase()}`)
    fetchComplaint(query.trim())
  }

  const currentIdx = data ? LIFECYCLE_STEPS.indexOf(data.status) : -1

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <PublicNavbar />
      <div className="max-w-5xl mx-auto px-4 py-10 w-full space-y-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
          <h1 className="text-2xl font-bold text-[#0f2544]">Track Complaint Progress</h1>
          <p className="text-xs text-slate-500 mt-1">
            Enter your unique CivicVision Complaint ID (e.g. CV-2026-00101) to view AI analysis, timeline, and repair proof.
          </p>
          <form onSubmit={handleSearch} className="mt-4 flex gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="CV-2026-00101"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
            <button
              type="submit"
              className="px-6 py-2.5 rounded-xl bg-[#0f2544] hover:bg-[#1e3a5f] text-white font-semibold text-sm"
            >
              {loading ? 'Searching...' : 'Track'}
            </button>
          </form>
          {error && <div className="mt-3 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
        </div>

        {data && (
          <div className="space-y-6">
            {/* Header Summary */}
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-lg font-extrabold text-[#0f2544]">{data.complaint_code}</span>
                    <StatusBadge status={data.status} />
                    <SeverityBadge severity={data.severity} />
                  </div>
                  <h2 className="text-base font-bold text-slate-900 mt-2">{formatCategory(data.category)}</h2>
                  <p className="text-xs text-slate-600 mt-1 flex items-center gap-1.5">
                    <MapPin className="w-3.5 h-3.5 text-teal-600" />
                    {data.address || `${data.latitude}, ${data.longitude}`} {data.ward_area ? `(${data.ward_area})` : ''}
                  </p>
                </div>
                <div className="text-right text-xs text-slate-500 space-y-1">
                  <div>Department: <b className="text-slate-800">{data.department_name || 'Pending Routing'}</b></div>
                  <div>Submitted: {new Date(data.created_at).toLocaleString()}</div>
                  <div>AI Confidence: <b>{Math.round((data.ai_confidence || 0) * 100)}%</b></div>
                </div>
              </div>

              {/* Lifecycle Stepper */}
              <div className="pt-4 border-t border-slate-100 overflow-x-auto">
                <div className="flex items-center justify-between min-w-[640px] gap-1">
                  {LIFECYCLE_STEPS.map((st, idx) => {
                    const reached = currentIdx >= idx
                    return (
                      <div key={st} className="flex-1 flex flex-col items-center text-center">
                        <div
                          className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${
                            reached ? 'bg-teal-600 text-white' : 'bg-slate-200 text-slate-500'
                          }`}
                        >
                          {reached ? <CheckCircle2 className="w-4 h-4" /> : idx + 1}
                        </div>
                        <div className={`text-[10px] mt-1 font-semibold ${reached ? 'text-[#0f2544]' : 'text-slate-400'}`}>
                          {st.replaceAll('_', ' ')}
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            </div>

            {/* Evidence & AI Analysis */}
            <div className="grid md:grid-cols-2 gap-6">
              <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
                <h3 className="font-bold text-sm text-[#0f2544]">Photographic Evidence & AI Detection</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {data.images?.map((img) => (
                    <div key={img.id} className="space-y-1">
                      <img
                        src={img.annotated_url || img.file_url}
                        alt={img.image_type}
                        className="w-full h-44 object-cover rounded-xl border border-slate-200"
                      />
                      <div className="text-[11px] font-semibold text-slate-600">{img.image_type.replaceAll('_', ' ')}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
                <h3 className="font-bold text-sm text-[#0f2544] flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-teal-600" />
                  AI Severity Assessment & Authority Remarks
                </h3>
                {data.ai_summary_report?.llm_explanation && (
                  <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-xl border border-slate-200 leading-relaxed">
                    {data.ai_summary_report.llm_explanation}
                  </p>
                )}
                {data.severity_assessments?.[0]?.reasoning && (
                  <ul className="text-xs text-slate-600 space-y-1 list-disc pl-4">
                    {data.severity_assessments[0].reasoning.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                )}
                {data.authority_remarks && (
                  <div className="p-3 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-900">
                    <b>Authority Remarks:</b> {data.authority_remarks}
                  </div>
                )}
              </div>
            </div>

            {/* Status History */}
            <div className="bg-white rounded-2xl border border-slate-200 p-5">
              <h3 className="font-bold text-sm text-[#0f2544] mb-3 flex items-center gap-2">
                <Clock className="w-4 h-4 text-teal-600" />
                Audit Status Timeline
              </h3>
              <div className="space-y-2.5">
                {data.status_history?.map((h, i) => (
                  <div key={i} className="flex items-start justify-between text-xs border-l-2 border-teal-500 pl-3 py-1">
                    <div>
                      <span className="font-bold text-[#0f2544]">{h.new_status.replaceAll('_', ' ')}</span>
                      {h.remarks && <p className="text-slate-600 mt-0.5">{h.remarks}</p>}
                    </div>
                    <span className="text-slate-400 shrink-0 ml-4">{new Date(h.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
