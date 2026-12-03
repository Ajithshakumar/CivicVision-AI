import { useEffect, useState } from 'react'
import { CheckCircle2, Navigation, Play, Upload } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

export default function OfficerDashboard() {
  const [tasks, setTasks] = useState([])
  const [selected, setSelected] = useState(null)
  const [beforeFile, setBeforeFile] = useState(null)
  const [afterFile, setAfterFile] = useState(null)
  const [remarks, setRemarks] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const loadTasks = async () => {
    const res = await api.get('/officer/assignments')
    setTasks(res.data)
    if (res.data.length > 0 && !selected) setSelected(res.data[0])
  }

  useEffect(() => {
    loadTasks()
  }, [])

  const startWork = async (id) => {
    setErr('')
    await api.post(`/officer/assignments/${id}/start`)
    setMsg('Work status updated to IN PROGRESS.')
    const updated = await api.get('/officer/assignments')
    setTasks(updated.data)
    setSelected(updated.data.find((t) => t.id === id) || null)
  }

  const submitCompletion = async (e) => {
    e.preventDefault()
    if (!afterFile) {
      setErr('After-repair photograph is required.')
      return
    }
    setErr('')
    const fd = new FormData()
    fd.append('completion_remarks', remarks)
    if (beforeFile) fd.append('before_photo', beforeFile)
    fd.append('after_photo', afterFile)

    try {
      const res = await api.post(`/officer/assignments/${selected.id}/complete`, fd)
      setMsg(res.data.message)
      setBeforeFile(null)
      setAfterFile(null)
      setRemarks('')
      const updated = await api.get('/officer/assignments')
      setTasks(updated.data)
      setSelected(updated.data.find((t) => t.id === selected.id) || null)
    } catch (e2) {
      setErr(e2.response?.data?.detail || 'Failed to upload repair evidence.')
    }
  }

  return (
    <PortalLayout title="Field Officer Portal" subtitle="Inspect assigned sites, navigate to coordinates & upload repair evidence">
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-3">
          {tasks.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-500">
              No assigned tasks at the moment.
            </div>
          ) : (
            tasks.map((t) => (
              <div
                key={t.id}
                onClick={() => { setMsg(''); setErr(''); setSelected(t) }}
                className={`bg-white rounded-2xl border p-4 cursor-pointer transition-all ${
                  selected?.id === t.id ? 'border-teal-600 ring-1 ring-teal-500' : 'border-slate-200'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm text-[#0f2544]">{t.complaint_code}</span>
                  <div className="flex gap-1.5">
                    <SeverityBadge severity={t.severity} />
                    <StatusBadge status={t.status} />
                  </div>
                </div>
                <div className="font-semibold text-sm text-slate-900 mt-1">{formatCategory(t.category)}</div>
                <div className="text-xs text-slate-500 mt-0.5">{t.address || `${t.latitude}, ${t.longitude}`}</div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 space-y-5 h-fit">
          {selected ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-extrabold text-[#0f2544]">{selected.complaint_code}</h2>
                  <p className="text-xs text-slate-600 mt-0.5">{selected.address || `${selected.latitude}, ${selected.longitude}`}</p>
                </div>
                <a
                  href={`https://www.openstreetmap.org/?mlat=${selected.latitude}&mlon=${selected.longitude}#map=17/${selected.latitude}/${selected.longitude}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-[#0f2544]"
                >
                  <Navigation className="w-3.5 h-3.5 text-teal-600" />
                  Navigate to Site
                </a>
              </div>

              {msg && <div className="p-3 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-800">{msg}</div>}
              {err && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}

              <div className="grid grid-cols-2 gap-3">
                {selected.images?.map((img) => (
                  <div key={img.id}>
                    <img
                      src={img.annotated_url || img.file_url}
                      alt={img.image_type}
                      className="w-full h-40 object-cover rounded-xl border border-slate-200"
                    />
                    <div className="text-[10px] font-bold text-slate-500 mt-1">{img.image_type.replaceAll('_', ' ')}</div>
                  </div>
                ))}
              </div>

              {selected.status === 'ASSIGNED' && (
                <button
                  onClick={() => startWork(selected.id)}
                  className="w-full py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-white text-sm font-semibold inline-flex items-center justify-center gap-2"
                >
                  <Play className="w-4 h-4" />
                  Start On-Site Repair Work
                </button>
              )}

              {!['RESOLVED', 'CLOSED'].includes(selected.status) && (
                <form onSubmit={submitCompletion} className="space-y-3 pt-3 border-t border-slate-200">
                  <h3 className="font-bold text-sm text-[#0f2544] flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-teal-600" />
                    Upload Before & After Repair Evidence
                  </h3>
                  <div className="grid sm:grid-cols-2 gap-3">
                    <label className="p-3 rounded-xl border border-dashed border-slate-300 text-xs cursor-pointer hover:border-teal-500">
                      <div className="font-semibold text-slate-700 flex items-center gap-1.5">
                        <Upload className="w-3.5 h-3.5 text-slate-500" />
                        Before-Repair Photo (Optional)
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1">{beforeFile ? beforeFile.name : 'Choose image...'}</div>
                      <input type="file" accept="image/*" className="hidden" onChange={(e) => setBeforeFile(e.target.files?.[0] || null)} />
                    </label>
                    <label className="p-3 rounded-xl border border-dashed border-teal-400 bg-teal-50/40 text-xs cursor-pointer">
                      <div className="font-semibold text-teal-800 flex items-center gap-1.5">
                        <Upload className="w-3.5 h-3.5 text-teal-600" />
                        After-Repair Photo (Required)
                      </div>
                      <div className="text-[11px] text-teal-600 mt-1">{afterFile ? afterFile.name : 'Choose repaired site photo...'}</div>
                      <input type="file" accept="image/*" required className="hidden" onChange={(e) => setAfterFile(e.target.files?.[0] || null)} />
                    </label>
                  </div>
                  <textarea
                    rows={2}
                    required
                    minLength={3}
                    value={remarks}
                    onChange={(e) => setRemarks(e.target.value)}
                    placeholder="Completion remarks (materials used, area patched, safety check)..."
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs"
                  />
                  <button className="w-full py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold">
                    Submit Repair Evidence for Authority Review
                  </button>
                </form>
              )}
            </>
          ) : (
            <div className="py-16 text-center text-xs text-slate-500">Select an assigned task to inspect or submit repair photos.</div>
          )}
        </div>
      </div>
    </PortalLayout>
  )
}
