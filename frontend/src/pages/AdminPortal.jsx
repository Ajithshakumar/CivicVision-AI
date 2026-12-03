import { useEffect, useState } from 'react'
import { Building2, ScrollText, Settings, Tag, Users } from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import api from '../services/api'

export default function AdminPortal() {
  const [tab, setTab] = useState('users')
  const [overview, setOverview] = useState(null)
  const [users, setUsers] = useState([])
  const [departments, setDepartments] = useState([])
  const [categories, setCategories] = useState([])
  const [settings, setSettings] = useState({})
  const [auditLogs, setAuditLogs] = useState([])
  const [newDept, setNewDept] = useState({ name: '', code: '', sla_hours: 48, email: '' })
  const [newUser, setNewUser] = useState({ full_name: '', email: '', password: '', role_name: 'authority', department_id: '' })
  const [msg, setMsg] = useState('')

  const loadAll = async () => {
    const [ov, us, dp, ct, st, al] = await Promise.all([
      api.get('/admin/overview'),
      api.get('/admin/users'),
      api.get('/admin/departments'),
      api.get('/admin/categories'),
      api.get('/admin/settings'),
      api.get('/admin/audit-logs?limit=40'),
    ])
    setOverview(ov.data)
    setUsers(us.data)
    setDepartments(dp.data)
    setCategories(ct.data)
    setSettings(st.data)
    setAuditLogs(al.data)
  }

  useEffect(() => {
    loadAll()
  }, [])

  const toggleUserActive = async (u) => {
    await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active })
    setMsg(`Updated user ${u.email}.`)
    loadAll()
  }

  const createDept = async (e) => {
    e.preventDefault()
    await api.post('/admin/departments', { ...newDept, sla_hours: Number(newDept.sla_hours) })
    setNewDept({ name: '', code: '', sla_hours: 48, email: '' })
    setMsg('Department created.')
    loadAll()
  }

  const createUser = async (e) => {
    e.preventDefault()
    await api.post('/admin/users', {
      ...newUser,
      department_id: newUser.department_id ? Number(newUser.department_id) : null,
    })
    setNewUser({ full_name: '', email: '', password: '', role_name: 'authority', department_id: '' })
    setMsg('Account created.')
    loadAll()
  }

  const saveDupRadius = async (radius) => {
    const updated = { ...(settings.duplicate_detection || {}), radius_meters: Number(radius) }
    await api.put('/admin/settings', { key: 'duplicate_detection', value_json: updated })
    setMsg('Duplicate detection radius updated.')
    loadAll()
  }

  const saveAiConf = async (conf) => {
    const updated = { ...(settings.ai_model || {}), confidence_threshold: Number(conf) }
    await api.put('/admin/settings', { key: 'ai_model', value_json: updated })
    setMsg('AI model confidence threshold updated.')
    loadAll()
  }

  return (
    <PortalLayout title="System Administration" subtitle="Manage accounts, departments, AI/severity settings & audit logs">
      <div className="space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          <MiniStat label="Users" value={overview?.users_count ?? '—'} />
          <MiniStat label="Departments" value={overview?.departments_count ?? '—'} />
          <MiniStat label="Field Officers" value={overview?.officers_count ?? '—'} />
          <MiniStat label="Categories" value={overview?.categories_count ?? '—'} />
          <MiniStat label="Complaints" value={overview?.complaints_count ?? '—'} />
          <MiniStat label="Audit Events" value={overview?.audit_logs_count ?? '—'} />
        </div>

        {msg && <div className="p-3 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-800">{msg}</div>}

        <div className="flex flex-wrap gap-2">
          {[
            { id: 'users', label: 'Users & Officers', icon: Users },
            { id: 'departments', label: 'Departments', icon: Building2 },
            { id: 'categories', label: 'Categories', icon: Tag },
            { id: 'settings', label: 'AI & Thresholds', icon: Settings },
            { id: 'logs', label: 'Audit Logs', icon: ScrollText },
          ].map((t) => {
            const Icon = t.icon
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border ${
                  tab === t.id ? 'bg-[#0f2544] text-white border-[#0f2544]' : 'bg-white text-slate-700 border-slate-200'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            )
          })}
        </div>

        {tab === 'users' && (
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 pr-3">Email</th>
                    <th className="py-2 pr-3">Role</th>
                    <th className="py-2 pr-3">Dept</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2.5 pr-3 font-semibold text-[#0f2544]">{u.full_name}</td>
                      <td className="py-2.5 pr-3 text-slate-600">{u.email}</td>
                      <td className="py-2.5 pr-3 uppercase text-[11px] font-bold">{u.role}</td>
                      <td className="py-2.5 pr-3">{u.department_name || '—'}</td>
                      <td className="py-2.5">
                        <button
                          onClick={() => toggleUserActive(u)}
                          className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                            u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
                          }`}
                        >
                          {u.is_active ? 'Active' : 'Disabled'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <form onSubmit={createUser} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3 h-fit">
              <h3 className="font-bold text-sm text-[#0f2544]">Create Authority / Officer Account</h3>
              <input
                required
                placeholder="Full Name"
                value={newUser.full_name}
                onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <input
                required
                type="email"
                placeholder="Email"
                value={newUser.email}
                onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <input
                required
                type="password"
                minLength={8}
                placeholder="Password (min 8 chars)"
                value={newUser.password}
                onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <select
                value={newUser.role_name}
                onChange={(e) => setNewUser({ ...newUser, role_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              >
                <option value="authority">Municipal Authority</option>
                <option value="field_officer">Field Officer</option>
                <option value="admin">Administrator</option>
                <option value="citizen">Citizen</option>
              </select>
              <select
                value={newUser.department_id}
                onChange={(e) => setNewUser({ ...newUser, department_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              >
                <option value="">No Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
              <button className="w-full py-2 rounded-lg bg-[#0f2544] text-white text-xs font-semibold">Create User</button>
            </form>
          </div>
        )}

        {tab === 'departments' && (
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 grid sm:grid-cols-2 gap-4">
              {departments.map((d) => (
                <div key={d.id} className="bg-white rounded-2xl border border-slate-200 p-4 space-y-1">
                  <div className="flex justify-between items-center">
                    <span className="font-bold text-sm text-[#0f2544]">{d.name}</span>
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-slate-100">{d.code}</span>
                  </div>
                  <p className="text-xs text-slate-500">{d.description}</p>
                  <div className="text-[11px] text-teal-700 font-semibold pt-1">SLA Target: {d.sla_hours} hours</div>
                </div>
              ))}
            </div>
            <form onSubmit={createDept} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3 h-fit">
              <h3 className="font-bold text-sm text-[#0f2544]">Add Municipal Department</h3>
              <input
                required
                placeholder="Department Name"
                value={newDept.name}
                onChange={(e) => setNewDept({ ...newDept, name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <input
                required
                placeholder="Short Code (e.g. PARKS)"
                value={newDept.code}
                onChange={(e) => setNewDept({ ...newDept, code: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <input
                type="number"
                placeholder="SLA Hours"
                value={newDept.sla_hours}
                onChange={(e) => setNewDept({ ...newDept, sla_hours: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <button className="w-full py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">Add Department</button>
            </form>
          </div>
        )}

        {tab === 'categories' && (
          <div className="bg-white rounded-2xl border border-slate-200 p-5 grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {categories.map((c) => (
              <div key={c.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50">
                <div className="font-bold text-xs text-[#0f2544]">{c.name}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">Slug: {c.slug} • Weight: {c.default_severity_weight}x</div>
              </div>
            ))}
          </div>
        )}

        {tab === 'settings' && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
              <h3 className="font-bold text-sm text-[#0f2544]">AI Model & Confidence Threshold</h3>
              <p className="text-xs text-slate-500">Current threshold: {settings.ai_model?.confidence_threshold ?? 0.3}</p>
              <div className="flex gap-2">
                {[0.25, 0.3, 0.45, 0.6].map((v) => (
                  <button
                    key={v}
                    onClick={() => saveAiConf(v)}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-teal-50"
                  >
                    Set {v}
                  </button>
                ))}
              </div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
              <h3 className="font-bold text-sm text-[#0f2544]">Duplicate Detection Geo Radius</h3>
              <p className="text-xs text-slate-500">
                Current radius: {settings.duplicate_detection?.radius_meters ?? 120} meters
              </p>
              <div className="flex gap-2">
                {[50, 100, 120, 250].map((r) => (
                  <button
                    key={r}
                    onClick={() => saveDupRadius(r)}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-teal-50"
                  >
                    {r}m
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === 'logs' && (
          <div className="bg-white rounded-2xl border border-slate-200 p-5 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Entity</th>
                  <th className="py-2">User ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 text-slate-500">{new Date(l.created_at).toLocaleString()}</td>
                    <td className="py-2 pr-3 font-semibold text-[#0f2544]">{l.action}</td>
                    <td className="py-2 pr-3">{l.entity_type} ({l.entity_id})</td>
                    <td className="py-2">{l.user_id ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}

function MiniStat({ label, value }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className="text-xl font-extrabold text-[#0f2544]">{value}</div>
    </div>
  )
}
