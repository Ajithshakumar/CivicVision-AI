import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Camera,
  CheckCircle2,
  Cpu,
  Droplets,
  Lightbulb,
  MapPin,
  Search,
  ShieldCheck,
  Trash2,
  TriangleAlert,
  Wrench,
} from 'lucide-react'
import { PublicNavbar } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

const CATEGORIES = [
  { slug: 'pothole', name: 'Potholes', desc: 'Carriageway craters and asphalt cavities', icon: AlertTriangle },
  { slug: 'road_crack', name: 'Road Cracks', desc: 'Surface fractures and alligator cracking', icon: TriangleAlert },
  { slug: 'damaged_road_surface', name: 'Damaged Road Surfaces', desc: 'Rutting, erosion, and uneven patches', icon: Wrench },
  { slug: 'broken_streetlight', name: 'Broken Streetlights', desc: 'Non-functional or damaged street lamps', icon: Lightbulb },
  { slug: 'overflowing_garbage_bin', name: 'Overflowing Garbage Bins', desc: 'Spilling public waste receptacles', icon: Trash2 },
  { slug: 'garbage_accumulation', name: 'Garbage Accumulation', desc: 'Uncollected waste piles on roadsides', icon: Trash2 },
  { slug: 'open_or_damaged_manhole', name: 'Open or Damaged Manholes', desc: 'Missing or sunken utility covers', icon: ShieldCheck },
  { slug: 'blocked_drainage', name: 'Blocked Drainage Systems', desc: 'Clogged storm drains and culverts', icon: Droplets },
  { slug: 'waterlogging', name: 'Waterlogging', desc: 'Flooded streets and standing water', icon: Droplets },
  { slug: 'damaged_road_sign', name: 'Damaged Road Signs', desc: 'Bent, obscured, or fallen traffic signs', icon: TriangleAlert },
]

export default function LandingPage() {
  const [stats, setStats] = useState(null)
  const [recent, setRecent] = useState([])
  const [trackCode, setTrackCode] = useState('')

  useEffect(() => {
    api.get('/complaints/public/stats').then((r) => setStats(r.data)).catch(() => {})
    api.get('/complaints/public/recent?limit=6').then((r) => setRecent(r.data)).catch(() => {})
  }, [])

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <PublicNavbar />

      {/* Hero Section */}
      <section className="bg-[#0f2544] text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-500/15 border border-teal-400/30 text-teal-300 text-xs font-semibold">
              <Cpu className="w-3.5 h-3.5" />
              Smart India Hackathon • AI Civic Infrastructure Platform
            </div>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              Smarter Cities Begin With Faster Civic Action.
            </h1>
            <p className="text-base sm:text-lg text-slate-300 max-w-2xl leading-relaxed">
              Report infrastructure problems, let AI analyze them, and help authorities build safer, cleaner and better-connected communities.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                to="/citizen/report"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-[#0f2544] font-bold text-sm shadow-lg transition-colors"
              >
                <Camera className="w-4 h-4" />
                Report an Issue
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/track"
                className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-white/10 hover:bg-white/20 text-white font-semibold text-sm border border-white/20 transition-colors"
              >
                <Search className="w-4 h-4" />
                Track Complaint
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 bg-white/5 border border-white/15 rounded-2xl p-6 space-y-5">
            <div className="text-xs font-semibold uppercase tracking-wider text-teal-300">
              Live Platform Metrics (Database-Backed)
            </div>
            <div className="grid grid-cols-2 gap-4">
              <StatTile label="Total Reports" value={stats ? stats.total_complaints : '—'} />
              <StatTile label="Resolved Issues" value={stats ? stats.resolved_complaints : '—'} accent="text-teal-300" />
              <StatTile label="Active Queue" value={stats ? stats.active_complaints : '—'} />
              <StatTile
                label="Avg Resolution"
                value={stats ? `${stats.avg_resolution_hours}h` : '—'}
                accent="text-amber-300"
              />
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (trackCode.trim()) window.location.href = `/track/${trackCode.trim()}`
              }}
              className="pt-2 flex gap-2"
            >
              <input
                type="text"
                value={trackCode}
                onChange={(e) => setTrackCode(e.target.value)}
                placeholder="Enter Complaint ID (e.g. CV-2026-00101)"
                className="flex-1 px-3.5 py-2.5 rounded-lg bg-white text-slate-900 text-sm placeholder:text-slate-400 focus:outline-none"
              />
              <button
                type="submit"
                className="px-4 py-2.5 rounded-lg bg-teal-500 text-[#0f2544] font-bold text-sm hover:bg-teal-400"
              >
                Track
              </button>
            </form>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="about" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-2xl sm:text-3xl font-bold text-[#0f2544]">How CivicVision AI Works</h2>
          <p className="text-sm text-slate-600 mt-2">
            End-to-end automated triage from citizen photograph to verified municipal field repair.
          </p>
        </div>
        <div className="grid md:grid-cols-4 gap-6">
          {[
            { step: '01', title: 'Capture & Upload', desc: 'Upload road or utility photos via web or mobile camera with GPS or manual map pin.', icon: Camera },
            { step: '02', title: 'AI Detection & Severity', desc: 'Computer vision detects bounding boxes, classifies defects, and explains severity.', icon: Cpu },
            { step: '03', title: 'Duplicate & Dept Routing', desc: 'Geo + visual similarity prevents duplicates and routes to the right municipal department.', icon: MapPin },
            { step: '04', title: 'Field Repair & Proof', desc: 'Officers upload before/after repair evidence verified by authorities and confirmed by citizens.', icon: CheckCircle2 },
          ].map((item) => {
            const Icon = item.icon
            return (
              <div key={item.step} className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <div className="w-10 h-10 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="text-xs font-bold text-slate-400">STEP {item.step}</span>
                </div>
                <h3 className="font-bold text-[#0f2544]">{item.title}</h3>
                <p className="text-xs text-slate-600 mt-2 leading-relaxed">{item.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Supported Categories */}
      <section className="bg-white border-y border-slate-200 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between mb-10 gap-4">
            <div>
              <h2 className="text-2xl font-bold text-[#0f2544]">10 Supported Infrastructure Categories</h2>
              <p className="text-sm text-slate-600 mt-1">Automatically classified and routed across 6 municipal departments.</p>
            </div>
            <Link to="/citizen/report" className="text-sm font-semibold text-teal-700 hover:text-teal-800 inline-flex items-center gap-1">
              Submit a report <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {CATEGORIES.map((c) => {
              const Icon = c.icon
              return (
                <div key={c.slug} className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-white hover:shadow-sm transition-all">
                  <Icon className="w-5 h-5 text-teal-700 mb-2.5" />
                  <div className="font-semibold text-sm text-[#0f2544]">{c.name}</div>
                  <div className="text-xs text-slate-500 mt-1">{c.desc}</div>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Recent Public Reports */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 w-full">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-2xl font-bold text-[#0f2544]">Recent Public Infrastructure Reports</h2>
            <p className="text-sm text-slate-600 mt-1">Citizen privacy protected — only sanitized issue location and status shown.</p>
          </div>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {recent.map((r) => (
            <Link
              key={r.id}
              to={`/track/${r.complaint_code}`}
              className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-sm hover:shadow-md transition-shadow flex flex-col"
            >
              {r.thumbnail_url ? (
                <img src={r.thumbnail_url} alt={r.category} className="h-44 w-full object-cover bg-slate-100" />
              ) : (
                <div className="h-44 bg-slate-100 flex items-center justify-center text-slate-400 text-xs">No Preview</div>
              )}
              <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="text-xs font-bold text-[#0f2544]">{r.complaint_code}</span>
                    <div className="flex items-center gap-1.5">
                      {r.is_demo_data && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 font-medium">DEMO</span>
                      )}
                      <SeverityBadge severity={r.severity} />
                    </div>
                  </div>
                  <div className="font-semibold text-sm text-slate-900">{formatCategory(r.category)}</div>
                  <div className="text-xs text-slate-500 mt-1 line-clamp-1">{r.address || r.ward_area || 'Coordinates logged'}</div>
                </div>
                <div className="pt-2 border-t border-slate-100 flex items-center justify-between">
                  <StatusBadge status={r.status} />
                  <span className="text-xs text-slate-500">{r.support_count} supporter(s)</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Impact & Footer */}
      <section className="bg-[#0f2544] text-white py-12 mt-auto">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid md:grid-cols-3 gap-8 text-sm">
          <div>
            <div className="font-bold text-lg text-white">CivicVision AI</div>
            <p className="text-slate-300 mt-2 text-xs leading-relaxed">
              Centralized AI-powered civic infrastructure reporting, automated severity triage, and transparent municipal accountability.
            </p>
          </div>
          <div>
            <div className="font-semibold text-teal-300 mb-2">Quick Links</div>
            <ul className="space-y-1.5 text-xs text-slate-300">
              <li><Link to="/citizen/report" className="hover:text-white">Report an Issue</Link></li>
              <li><Link to="/track" className="hover:text-white">Track Complaint Status</Link></li>
              <li><Link to="/login" className="hover:text-white">Authority & Field Officer Login</Link></li>
            </ul>
          </div>
          <div>
            <div className="font-semibold text-teal-300 mb-2">Municipal Helpdesk</div>
            <p className="text-xs text-slate-300">support@civicvision.gov.in</p>
            <p className="text-xs text-slate-400 mt-1">Toll-Free Civic Helpline: 1800-CIVIC-AI</p>
          </div>
        </div>
      </section>
    </div>
  )
}

function StatTile({ label, value, accent = 'text-white' }) {
  return (
    <div className="rounded-xl bg-white/10 p-3.5 border border-white/10">
      <div className={`text-2xl font-extrabold ${accent}`}>{value}</div>
      <div className="text-xs text-slate-300 mt-0.5">{label}</div>
    </div>
  )
}
