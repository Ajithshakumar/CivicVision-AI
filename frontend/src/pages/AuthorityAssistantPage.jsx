import { useState } from 'react'
import { Bot, Send, ShieldAlert } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

const SUGGESTED_PROMPTS = [
  'Show me all high-severity road issues that have remained unresolved for more than 7 days.',
  'Generate daily municipal situation report',
  'Show all critical unresolved drainage or manhole issues',
  'Show all pending waste or streetlight complaints',
]

export default function AuthorityAssistantPage() {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const runQuery = async (qText) => {
    const q = (qText || query).trim()
    if (!q) return
    setQuery(q)
    setLoading(true)
    try {
      const res = await api.post('/authority/assistant/query', { query: q })
      setResult(res.data)
    } finally {
      setLoading(false)
    }
  }

  return (
    <PortalLayout
      title="Municipal AI Assistant"
      subtitle="Database-backed decision support assistant (read-only analysis; human authorization required for actions)"
    >
      <div className="max-w-5xl mx-auto space-y-5">
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-xs text-amber-900 flex items-start gap-2.5">
          <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <b>Human-in-the-Loop Guardrail:</b> This assistant queries live PostgreSQL/SQLite records to summarize hotspots, generate situation reports, and suggest inspection priorities. It never independently rejects, closes, or fabricates complaints.
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault()
              runQuery()
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about unresolved complaints, hotspots, or daily situation reports..."
              className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#0f2544] hover:bg-[#1e3a5f] text-white text-sm font-semibold disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
              {loading ? 'Analyzing...' : 'Ask Assistant'}
            </button>
          </form>

          <div className="flex flex-wrap gap-2">
            {SUGGESTED_PROMPTS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => runQuery(p)}
                className="text-left text-xs px-3 py-1.5 rounded-full bg-slate-100 hover:bg-teal-50 hover:text-teal-800 text-slate-700 border border-slate-200 transition-colors"
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {result && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-2 text-[#0f2544] font-bold text-sm">
              <Bot className="w-5 h-5 text-teal-600" />
              Assistant Analysis ({result.matched_count} matched record(s))
            </div>
            <pre className="whitespace-pre-wrap font-sans text-sm text-slate-800 bg-slate-50 p-4 rounded-xl border border-slate-200 leading-relaxed">
              {result.summary}
            </pre>

            {result.records?.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">ID</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Severity</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Age</th>
                      <th className="py-2">Location</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {result.records.map((r) => (
                      <tr key={r.id}>
                        <td className="py-2 pr-3 font-bold text-[#0f2544]">{r.complaint_code}</td>
                        <td className="py-2 pr-3">{formatCategory(r.category)}</td>
                        <td className="py-2 pr-3"><SeverityBadge severity={r.severity} /></td>
                        <td className="py-2 pr-3"><StatusBadge status={r.status} /></td>
                        <td className="py-2 pr-3">{r.age_days}d</td>
                        <td className="py-2 text-slate-600">{r.address || r.ward_area}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </PortalLayout>
  )
}
