import { useEffect, useState } from 'react'
import { Layers, MapPin } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import LeafletMap from '../components/LeafletMap'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

export default function AuthorityMapPage() {
  const [markers, setMarkers] = useState([])
  const [selected, setSelected] = useState(null)
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('')
  const [severity, setSeverity] = useState('')
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [clusterNearby, setClusterNearby] = useState(false)

  const loadMarkers = async () => {
    const params = new URLSearchParams()
    if (category) params.append('category', category)
    if (status) params.append('status', status)
    if (severity) params.append('severity', severity)
    const res = await api.get(`/authority/map-issues?${params.toString()}`)
    setMarkers(res.data)
    if (res.data.length > 0 && !selected) setSelected(res.data[0])
  }

  useEffect(() => {
    loadMarkers()
  }, [category, status, severity])

  return (
    <PortalLayout title="Geographic Monitoring Map" subtitle="Interactive severity pins, spatial clustering & repeat-issue heatmap">
      <div className="space-y-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap items-center gap-3">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 text-xs">
            <option value="">All Categories</option>
            {[
              'pothole',
              'road_crack',
              'damaged_road_surface',
              'broken_streetlight',
              'overflowing_garbage_bin',
              'garbage_accumulation',
              'open_or_damaged_manhole',
              'blocked_drainage',
              'waterlogging',
              'damaged_road_sign',
            ].map((c) => (
              <option key={c} value={c}>{formatCategory(c)}</option>
            ))}
          </select>
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 text-xs">
            <option value="">All Severities</option>
            {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 text-xs">
            <option value="">All Statuses</option>
            {['SUBMITTED', 'AI_ANALYZED', 'UNDER_REVIEW', 'VERIFIED', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'].map((s) => (
              <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>
            ))}
          </select>

          <div className="ml-auto flex items-center gap-3 text-xs font-semibold">
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} />
              <Layers className="w-3.5 h-3.5 text-teal-600" />
              Heatmap Overlay
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={clusterNearby} onChange={(e) => setClusterNearby(e.target.checked)} />
              <MapPin className="w-3.5 h-3.5 text-[#0f2544]" />
              Cluster Markers
            </label>
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-8">
            <LeafletMap
              markers={markers}
              showHeatmap={showHeatmap}
              clusterNearby={clusterNearby}
              onMarkerClick={(m) => setSelected(m)}
              heightClass="h-[68vh]"
            />
          </div>

          <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 p-5 space-y-4 h-fit">
            <h3 className="font-bold text-sm text-[#0f2544]">Selected Issue Panel ({markers.length} mapped)</h3>
            {selected ? (
              <div className="space-y-3">
                {selected.thumbnail_url && (
                  <img src={selected.thumbnail_url} alt={selected.complaint_code} className="w-full h-44 object-cover rounded-xl border border-slate-200" />
                )}
                <div className="flex items-center justify-between">
                  <span className="font-bold text-base text-[#0f2544]">{selected.complaint_code}</span>
                  <SeverityBadge severity={selected.severity} />
                </div>
                <div className="text-sm font-semibold text-slate-900">{formatCategory(selected.category)}</div>
                <StatusBadge status={selected.status} />
                <div className="text-xs text-slate-600 space-y-1 pt-2">
                  <div><b>Ward:</b> {selected.ward_area || '—'}</div>
                  <div><b>Address:</b> {selected.address || `${selected.latitude}, ${selected.longitude}`}</div>
                  <div><b>Department:</b> {selected.department_name || 'Unassigned'}</div>
                  <div><b>Priority Score:</b> {selected.priority_score}</div>
                  <div><b>Supporters:</b> {selected.support_count}</div>
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-500 py-10 text-center">Click any map pin to inspect complaint details.</div>
            )}
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}
