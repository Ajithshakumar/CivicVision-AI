import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Cpu,
  LocateFixed,
  MapPin,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { PortalLayout } from '../layouts/AppLayout'
import LeafletMap from '../components/LeafletMap'
import { SeverityBadge, StatusBadge, formatCategory } from '../components/StatusBadge'
import api from '../services/api'

const CATEGORY_OPTIONS = [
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
]

const LOCATION_TYPES = [
  { value: 'urban_road', label: 'Urban / City Road' },
  { value: 'highway_arterial', label: 'Highway / Arterial Road' },
  { value: 'intersection', label: 'Traffic Intersection' },
  { value: 'school_hospital_zone', label: 'School / Hospital Zone' },
  { value: 'commercial_hub', label: 'Commercial / Market Hub' },
  { value: 'residential_lane', label: 'Residential Street' },
]

export default function ReportIssueWizard() {
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [files, setFiles] = useState([])
  const [previews, setPreviews] = useState([])
  const [analyzing, setAnalyzing] = useState(false)
  const [aiResult, setAiResult] = useState(null)
  const [selectedCategory, setSelectedCategory] = useState('pothole')
  const [locationType, setLocationType] = useState('urban_road')

  const [position, setPosition] = useState(null)
  const [gpsStatus, setGpsStatus] = useState('')
  const [address, setAddress] = useState('')
  const [wardArea, setWardArea] = useState('')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')

  const [duplicates, setDuplicates] = useState([])
  const [checkingDup, setCheckingDup] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [submittedComplaint, setSubmittedComplaint] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    return () => {
      previews.forEach((p) => URL.revokeObjectURL(p))
    }
  }, [previews])

  const handleFileAdd = (fileList) => {
    setError('')
    const valid = []
    const validPreviews = []
    for (const f of Array.from(fileList)) {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) {
        setError(`Unsupported image format (${f.name}). Allowed: JPG, JPEG, PNG, WebP.`)
        continue
      }
      if (f.size > 10 * 1024 * 1024) {
        setError(`File ${f.name} exceeds 10 MB limit.`)
        continue
      }
      valid.push(f)
      validPreviews.push(URL.createObjectURL(f))
    }
    setFiles((prev) => [...prev, ...valid].slice(0, 5))
    setPreviews((prev) => [...prev, ...validPreviews].slice(0, 5))
  }

  const removeImage = (idx) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx))
    setPreviews((prev) => prev.filter((_, i) => i !== idx))
    if (idx === 0) setAiResult(null)
  }

  const runAIAnalysis = async () => {
    if (files.length === 0) {
      setError('Please upload at least one photograph first.')
      return
    }
    setError('')
    setAnalyzing(true)
    setStep(2)
    try {
      const formData = new FormData()
      formData.append('file', files[0])
      formData.append('location_type', locationType)
      if (position) {
        formData.append('latitude', position.lat)
        formData.append('longitude', position.lng)
      }
      if (address) formData.append('address', address)

      const res = await api.post('/ai/analyze-image', formData)
      setAiResult(res.data)
      setSelectedCategory(res.data.primary_category)
    } catch (err) {
      setError(err.response?.data?.detail || 'AI image analysis failed.')
      setStep(1)
    } finally {
      setAnalyzing(false)
    }
  }

  const requestGPS = () => {
    setError('')
    if (!navigator.geolocation) {
      setGpsStatus('Geolocation is not supported by your browser. Please click on the map to select the location.')
      return
    }
    setGpsStatus('Requesting GPS coordinates...')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = {
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        }
        setPosition(coords)
        setGpsStatus(`GPS captured (${coords.lat}, ${coords.lng}). You may adjust the pin on the map.`)
      },
      () => {
        setGpsStatus(
          'GPS permission denied or unavailable. Fallback active: please click directly on the interactive map to place the pin.'
        )
      },
      { enableHighAccuracy: true, timeout: 8000 }
    )
  }

  const goToStep5AndCheckDuplicates = async () => {
    if (!position) {
      setError('Please capture GPS or click on the map to set the issue location.')
      return
    }
    setError('')
    setStep(5)
    setCheckingDup(true)
    try {
      const res = await api.post('/complaints/check-duplicates', {
        latitude: position.lat,
        longitude: position.lng,
        category: selectedCategory,
        embedding: aiResult?.embedding || null,
      })
      setDuplicates(res.data)
    } catch {
      setDuplicates([])
    } finally {
      setCheckingDup(false)
    }
  }

  const supportDuplicate = async (dup) => {
    setSubmitting(true)
    try {
      const res = await api.post(`/complaints/${dup.complaint_id}/support`)
      setSubmittedComplaint({
        supported_existing: true,
        complaint_code: res.data.complaint_code,
        status: res.data.status,
        support_count: res.data.support_count,
        message: res.data.message,
      })
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to support existing complaint.')
    } finally {
      setSubmitting(false)
    }
  }

  const submitNewComplaint = async () => {
    if (!position) {
      setError('Location is required.')
      return
    }
    setSubmitting(true)
    setError('')
    try {
      const fd = new FormData()
      fd.append('category', selectedCategory)
      fd.append('latitude', String(position.lat))
      fd.append('longitude', String(position.lng))
      fd.append('location_type', locationType)
      if (address) fd.append('address', address)
      if (wardArea) fd.append('ward_area', wardArea)
      if (title) fd.append('title', title)
      if (description) fd.append('description', description)
      if (aiResult?.primary_category) fd.append('ai_predicted_category', aiResult.primary_category)
      if (duplicates.length > 0) fd.append('confirmed_not_duplicate_of_id', String(duplicates[0].complaint_id))

      if (aiResult?.temp_image_rel_path) {
        fd.append('pre_analyzed_paths_json', JSON.stringify([aiResult.temp_image_rel_path]))
        files.slice(1).forEach((f) => fd.append('files', f))
      } else {
        files.forEach((f) => fd.append('files', f))
      }

      const res = await api.post('/complaints', fd)
      setSubmittedComplaint(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Submission failed.')
    } finally {
      setSubmitting(false)
    }
  }

  if (submittedComplaint) {
    return (
      <PortalLayout title="Report Submitted" subtitle="Your civic report has been persisted">
        <div className="max-w-xl mx-auto bg-white rounded-2xl border border-slate-200 p-8 text-center space-y-5 shadow-sm">
          <div className="w-14 h-14 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <h2 className="text-2xl font-extrabold text-[#0f2544]">
            {submittedComplaint.supported_existing ? 'Existing Complaint Supported!' : 'Complaint Registered!'}
          </h2>
          <p className="text-sm text-slate-600">
            {submittedComplaint.message ||
              'Your report has been analyzed by AI, assigned a unique tracking ID, and routed to the municipal department.'}
          </p>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-xs text-slate-500">Unique Complaint ID</div>
            <div className="text-2xl font-extrabold text-[#0f2544] tracking-wide mt-1">
              {submittedComplaint.complaint_code}
            </div>
            <div className="mt-2 flex justify-center gap-2">
              <StatusBadge status={submittedComplaint.status} />
              {submittedComplaint.severity && <SeverityBadge severity={submittedComplaint.severity} />}
            </div>
          </div>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link
              to={`/track/${submittedComplaint.complaint_code}`}
              className="px-5 py-2.5 rounded-xl bg-[#0f2544] text-white text-sm font-semibold"
            >
              Track Complaint
            </Link>
            <button
              onClick={() => navigate('/citizen/complaints')}
              className="px-5 py-2.5 rounded-xl border border-slate-300 text-slate-700 text-sm font-semibold"
            >
              Go to My Complaints
            </button>
          </div>
        </div>
      </PortalLayout>
    )
  }

  return (
    <PortalLayout title="Report a Civic Issue" subtitle="5-Step AI-assisted civic complaint submission">
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Stepper */}
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex items-center justify-between gap-2 overflow-x-auto">
          {[
            { num: 1, label: 'Upload Evidence' },
            { num: 2, label: 'AI Analysis' },
            { num: 3, label: 'Location' },
            { num: 4, label: 'Details' },
            { num: 5, label: 'Duplicate Check' },
          ].map((s) => (
            <div key={s.num} className="flex items-center gap-2 shrink-0">
              <div
                className={`w-7 h-7 rounded-full text-xs font-bold flex items-center justify-center ${
                  step >= s.num ? 'bg-teal-600 text-white' : 'bg-slate-200 text-slate-500'
                }`}
              >
                {s.num}
              </div>
              <span className={`text-xs font-semibold ${step === s.num ? 'text-[#0f2544]' : 'text-slate-400'}`}>
                {s.label}
              </span>
            </div>
          ))}
        </div>

        {error && <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

        {/* Step 1: Upload Evidence */}
        {step === 1 && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
            <div>
              <h2 className="font-bold text-lg text-[#0f2544]">Step 1: Upload Evidence Photographs</h2>
              <p className="text-xs text-slate-500 mt-1">Accepted formats: JPG, JPEG, PNG, WebP (up to 10 MB each, max 5 photos).</p>
            </div>

            <label className="block border-2 border-dashed border-slate-300 hover:border-teal-500 rounded-2xl p-8 text-center cursor-pointer bg-slate-50/70 transition-colors">
              <UploadCloud className="w-10 h-10 text-teal-600 mx-auto mb-2" />
              <div className="text-sm font-semibold text-[#0f2544]">Drag & drop or click to choose photos</div>
              <div className="text-xs text-slate-500 mt-1">Primary photo will be analyzed by the Computer Vision model</div>
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => handleFileAdd(e.target.files)}
              />
            </label>

            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold text-[#0f2544] cursor-pointer hover:bg-slate-50">
                <Camera className="w-4 h-4 text-teal-600" />
                Capture from Mobile Camera
                <input
                  type="file"
                  accept="image/*"
                  capture="environment"
                  className="hidden"
                  onChange={(e) => handleFileAdd(e.target.files)}
                />
              </label>

              <div className="flex items-center gap-2 ml-auto">
                <span className="text-xs font-semibold text-slate-600">Road / Area Context:</span>
                <select
                  value={locationType}
                  onChange={(e) => setLocationType(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                >
                  {LOCATION_TYPES.map((lt) => (
                    <option key={lt.value} value={lt.value}>
                      {lt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {previews.length > 0 && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {previews.map((src, i) => (
                  <div key={i} className="relative rounded-xl overflow-hidden border border-slate-200 group">
                    <img src={src} alt={`Upload ${i + 1}`} className="h-36 w-full object-cover" />
                    <button
                      type="button"
                      onClick={() => removeImage(i)}
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-red-600 text-white opacity-90 hover:opacity-100"
                      title="Remove image"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                    {i === 0 && (
                      <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-[#0f2544]/85 text-white text-[10px] font-semibold">
                        Primary AI Input
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="button"
                onClick={runAIAnalysis}
                disabled={files.length === 0}
                className="px-6 py-2.5 rounded-xl bg-[#0f2544] hover:bg-[#1e3a5f] text-white text-sm font-semibold disabled:opacity-50"
              >
                Run AI Detection & Continue
              </button>
            </div>
          </div>
        )}

        {/* Step 2: AI Analysis */}
        {step === 2 && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
            <h2 className="font-bold text-lg text-[#0f2544] flex items-center gap-2">
              <Cpu className="w-5 h-5 text-teal-600" />
              Step 2: AI Detection & Severity Assessment
            </h2>

            {analyzing ? (
              <div className="p-12 text-center space-y-3">
                <div className="w-10 h-10 border-4 border-teal-600 border-t-transparent rounded-full animate-spin mx-auto" />
                <div className="text-sm font-semibold text-[#0f2544]">Running Computer Vision Pipeline...</div>
                <div className="text-xs text-slate-500">Detecting defects, drawing bounding boxes, and estimating severity</div>
              </div>
            ) : (
              aiResult && (
                <div className="space-y-5">
                  {aiResult.is_demo_mode && (
                    <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                      <div>
                        <b>Demonstration CV Mode:</b> {aiResult.demo_notice}
                      </div>
                    </div>
                  )}

                  <div className="grid md:grid-cols-2 gap-5">
                    <div>
                      <img
                        src={`/api/files/${aiResult.annotated_image_rel_path}`}
                        alt="AI Annotated Detection"
                        className="w-full rounded-xl border border-slate-200"
                      />
                      <div className="text-[11px] text-slate-500 mt-1.5">
                        Model: {aiResult.model_name} • {aiResult.detections.length} bounding box(es)
                      </div>
                    </div>

                    <div className="space-y-4">
                      <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold text-slate-500">AI Predicted Category</span>
                          <span className="text-xs font-bold text-teal-700">
                            {Math.round(aiResult.primary_confidence * 100)}% Confidence
                          </span>
                        </div>
                        <div className="text-base font-bold text-[#0f2544]">
                          {formatCategory(aiResult.primary_category)}
                        </div>
                        <div className="pt-2">
                          <label className="block text-xs font-semibold text-slate-700 mb-1">
                            Confirm or Correct Issue Category:
                          </label>
                          <select
                            value={selectedCategory}
                            onChange={(e) => setSelectedCategory(e.target.value)}
                            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
                          >
                            {CATEGORY_OPTIONS.map((c) => (
                              <option key={c} value={c}>
                                {formatCategory(c)}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold text-slate-500">Estimated Severity</span>
                          <SeverityBadge severity={aiResult.severity_assessment.severity_level} />
                        </div>
                        <div className="text-xs text-slate-600">
                          Composite Score: <b>{aiResult.severity_assessment.score}/100</b> (separate from detection confidence)
                        </div>
                        <ul className="text-[11px] text-slate-600 list-disc pl-4 space-y-0.5">
                          {aiResult.severity_assessment.reasoning.slice(0, 3).map((r, i) => (
                            <li key={i}>{r}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  </div>

                  <div className="flex justify-between pt-2">
                    <button onClick={() => setStep(1)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">
                      Back
                    </button>
                    <button
                      onClick={() => setStep(3)}
                      className="px-6 py-2.5 rounded-xl bg-[#0f2544] text-white text-sm font-semibold"
                    >
                      Confirm & Set Location
                    </button>
                  </div>
                </div>
              )
            )}
          </div>
        )}

        {/* Step 3: Location */}
        {step === 3 && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-bold text-lg text-[#0f2544]">Step 3: Select Geographic Location</h2>
                <p className="text-xs text-slate-500">Use automatic GPS or click anywhere on the OpenStreetMap to pin the issue.</p>
              </div>
              <button
                type="button"
                onClick={requestGPS}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold"
              >
                <LocateFixed className="w-4 h-4" />
                Capture My GPS
              </button>
            </div>

            {gpsStatus && (
              <div className="p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-900">{gpsStatus}</div>
            )}

            <LeafletMap
              selectable
              selectedPosition={position}
              onSelectPosition={(pos) => setPosition(pos)}
              heightClass="h-80"
            />

            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Latitude / Longitude</label>
                <div className="px-3 py-2 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-700 flex items-center gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-teal-600" />
                  {position ? `${position.lat}, ${position.lng}` : 'Click map or capture GPS'}
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Ward / Locality (Optional)</label>
                <input
                  type="text"
                  value={wardArea}
                  onChange={(e) => setWardArea(e.target.value)}
                  placeholder="e.g. Ward 111 - Shanthala Nagar"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Landmark / Street Address</label>
              <input
                type="text"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="e.g. Near MG Road Metro Station, Bengaluru"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>

            <div className="flex justify-between pt-2">
              <button onClick={() => setStep(2)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">
                Back
              </button>
              <button
                onClick={() => {
                  if (!position) {
                    setError('Please select a point on the map or allow GPS first.')
                    return
                  }
                  setError('')
                  setStep(4)
                }}
                className="px-6 py-2.5 rounded-xl bg-[#0f2544] text-white text-sm font-semibold"
              >
                Continue to Details
              </button>
            </div>
          </div>
        )}

        {/* Step 4: Details */}
        {step === 4 && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="font-bold text-lg text-[#0f2544]">Step 4: Review & Add Complaint Details</h2>
            <div className="grid sm:grid-cols-3 gap-3 p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs">
              <div>
                <span className="text-slate-500">Issue Category:</span>
                <div className="font-bold text-[#0f2544] mt-0.5">{formatCategory(selectedCategory)}</div>
              </div>
              <div>
                <span className="text-slate-500">Severity:</span>
                <div className="mt-0.5">
                  <SeverityBadge severity={aiResult?.severity_assessment?.severity_level || 'MEDIUM'} />
                </div>
              </div>
              <div>
                <span className="text-slate-500">Department:</span>
                <div className="font-bold text-teal-700 mt-0.5">{aiResult?.recommended_department_name || 'Auto-Routed'}</div>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Short Title (Optional)</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={`${formatCategory(selectedCategory)} near ${address || 'selected location'}`}
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Additional Description (Optional)</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe traffic obstruction, depth, duration, or nearby landmarks..."
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm"
              />
            </div>

            <div className="flex justify-between pt-2">
              <button onClick={() => setStep(3)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">
                Back
              </button>
              <button
                onClick={goToStep5AndCheckDuplicates}
                className="px-6 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
              >
                Check Duplicates & Review Submission
              </button>
            </div>
          </div>
        )}

        {/* Step 5: Duplicate Check & Submission */}
        {step === 5 && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
            <h2 className="font-bold text-lg text-[#0f2544]">Step 5: Duplicate Check & Confirmation</h2>
            {checkingDup ? (
              <div className="py-8 text-center text-xs text-slate-500">Checking nearby complaints & visual similarity...</div>
            ) : duplicates.length > 0 ? (
              <div className="space-y-3">
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  <b>Possible Existing Report(s) Nearby:</b> Support an existing complaint to boost priority, or confirm this is a distinct issue to submit a new report.
                </div>
                {duplicates.map((d) => (
                  <div key={d.complaint_id} className="p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-[#0f2544]">{d.complaint_code}</span>
                        <StatusBadge status={d.status} />
                        <SeverityBadge severity={d.severity} />
                      </div>
                      <div className="text-xs text-slate-600 mt-1">
                        {formatCategory(d.category)} • {d.distance_meters}m away • Visual similarity {Math.round(d.image_similarity * 100)}%
                      </div>
                      {d.address && <div className="text-xs text-slate-500">{d.address}</div>}
                    </div>
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={() => supportDuplicate(d)}
                      className="px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold"
                    >
                      Support Existing ({d.support_count})
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
                No duplicate active reports found within the configured radius. Ready to create a new complaint!
              </div>
            )}

            <div className="flex justify-between pt-2">
              <button onClick={() => setStep(4)} className="px-4 py-2 rounded-xl border border-slate-300 text-xs font-semibold">
                Back
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={submitNewComplaint}
                className="px-6 py-2.5 rounded-xl bg-[#0f2544] hover:bg-[#1e3a5f] text-white text-sm font-semibold disabled:opacity-50"
              >
                {submitting
                  ? 'Submitting...'
                  : duplicates.length > 0
                    ? 'Confirm Different Issue & Submit New'
                    : 'Submit Civic Complaint'}
              </button>
            </div>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}
