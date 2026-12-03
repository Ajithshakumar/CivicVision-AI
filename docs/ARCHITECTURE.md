# CivicVision AI – System Architecture, Database Schema, Page Structure & Development Roadmap

## 1. High-Level System Architecture

CivicVision AI is structured as a modular, four-tier platform separating presentation, API orchestration, AI/CV inference, and persistent relational/spatial storage:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Client Tier (React + Vite)                       │
│  Citizen Portal  │  Municipal Authority Dashboard  │  Field Officer UI  │
│  Tailwind CSS + Lucide Icons + Leaflet (OSM/Heatmap/Cluster) + Recharts │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / REST JSON + JWT Bearer Auth
┌───────────────────────────────▼─────────────────────────────────────────┐
│                      Application Tier (FastAPI)                         │
│  Auth & RBAC │ Complaints Lifecycle │ Spatial/Duplicate │ Analytics/PDF │
│  Rate Limiter │ Input & File Validator │ Audit Logger │ Notifications   │
├───────────────────────────────┬─────────────────────────────────────────┤
│                     AI & Computer Vision Tier                           │
│  • Replaceable Detector Interface (YOLO .pt / Heuristic CV Demo Mode)   │
│  • Explainable Severity Engine (Size, Count, Risk, Location Context)    │
│  • Duplicate Engine (Haversine Radius + Category + Image Embeddings)    │
│  • Optional Agentic Municipal Assistant (Read-only DB-backed Tools)     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ SQLAlchemy 2.0 ORM + Alembic
┌───────────────────────────────▼─────────────────────────────────────────┐
│               Data & Storage Tier (PostgreSQL / Local SQLite)           │
│  17 Normalized Tables (PostGIS-ready) │ Local / S3-compatible Storage   │
└─────────────────────────────────────────────────────────────────────────┘
```

### Key Architectural Principles
1. **Replaceable AI Model**: `BaseCivicDetector` decouples inference from FastAPI routes. When custom-trained Ultralytics YOLO weights (`ml/models/civic_yolo.pt`) are present, `YOLOCivicDetector` runs directly; otherwise, `DemoCVDetector` activates transparently with `is_demo_mode=True` using real OpenCV/Pillow image feature analysis.
2. **Honest AI & Privacy Guardrails**: Detection confidence is never misrepresented as severity; private citizen PII (email, phone) is stripped from public endpoints; the Agentic Assistant can only query DB records and draft recommendations—never autonomously reject or close complaints.
3. **Database Portability**: SQLAlchemy models and Alembic migrations target **PostgreSQL** (`docker-compose.yml` includes PostgreSQL + PostGIS) while supporting zero-dependency local SQLite for instant offline evaluation.

---

## 2. Database Schema (17 Normalized Tables)

| # | Table | Purpose & Key Columns |
|---|-------|-----------------------|
| 1 | `roles` | RBAC roles (`citizen`, `authority`, `field_officer`, `admin`), `permissions_json` |
| 2 | `departments` | Municipal departments (`name`, `code`, `sla_hours`, `is_active`) |
| 3 | `users` | Accounts (`email`, `phone`, `password_hash`, `role_id`, `department_id`, `reset_token_hash`) |
| 4 | `field_officers` | Officer profiles (`user_id`, `department_id`, `badge_number`, `zone`, `availability_status`) |
| 5 | `complaint_categories` | Configurable 10+ categories (`slug`, `name`, `department_id`, `default_severity_weight`) |
| 6 | `system_settings` | Runtime config (`duplicate_radius_m`, `severity_thresholds`, `ai_config`, `notification_config`) |
| 7 | `complaints` | Core record (`complaint_code`, `citizen_id`, `category`, `user_corrected_category`, `lat`, `lng`, `address`, `severity`, `ai_confidence`, `department_id`, `assigned_officer_id`, `status`, `is_demo_data`, `support_count`) |
| 8 | `complaint_images` | Original, annotated, additional, before-repair & after-repair photos (`file_path`, `sha256_hash`, `embedding_json`) |
| 9 | `ai_detections` | Per-box CV outputs (`model_name`, `is_demo_mode`, `detected_class`, `confidence`, `bbox_x1..y2`, `area_ratio`) |
| 10 | `severity_assessments` | Explainable scoring breakdown (`severity_level`, `score`, `defect_size_score`, `traffic_obstruction_risk`, `reasoning`) |
| 11 | `complaint_assignments` | Department & officer assignment tracking (`assigned_by`, `assigned_at`, `completed_at`, `is_active`) |
| 12 | `complaint_status_history` | Immutable lifecycle audit trail (`previous_status`, `new_status`, `changed_by`, `remarks`, `created_at`) |
| 13 | `duplicate_complaints` | Candidate matches (`source_complaint_id`, `matched_complaint_id`, `distance_meters`, `image_similarity`, `citizen_action`) |
| 14 | `complaint_supporters` | Tracks citizens who endorsed an existing duplicate complaint (`complaint_id`, `user_id`) |
| 15 | `notifications` | In-app (and email/SMS-ready) alerts (`user_id`, `complaint_id`, `event_type`, `channel`, `is_read`) |
| 16 | `citizen_feedback` | Post-resolution ratings & confirmation (`rating`, `comment`, `issue_resolved_confirmed`) |
| 17 | `audit_logs` | Security & admin audit log (`user_id`, `action`, `entity_type`, `entity_id`, `details_json`, `ip_address`) |

### Complaint Lifecycle State Machine
`SUBMITTED` → `AI_ANALYZED` → `UNDER_REVIEW` → `VERIFIED` → `ASSIGNED` → `IN_PROGRESS` → `RESOLVED` → `CLOSED`
- Supports `REJECTED` (from `UNDER_REVIEW` / `VERIFIED` with mandatory reason) and `REOPENED` (by citizen from `RESOLVED` / `CLOSED` with reason, returning to `UNDER_REVIEW`).

---

## 3. Frontend Page Structure

### Public & Authentication Pages
- `/` — Landing Page (Hero, live DB platform stats, How It Works, 10 supported categories, recent sanitized public reports, impact metrics, footer)
- `/login`, `/register`, `/forgot-password` — Auth flows with role-based redirection
- `/track`, `/track/:complaintCode` — Public complaint tracker with lifecycle timeline & sanitized evidence

### Citizen Portal (`/citizen/*`)
- `/citizen/dashboard` — KPI summary, recent complaints, timeline, notification center, quick report CTA
- `/citizen/report` — 5-Step Wizard: (1) Image Upload/Camera → (2) AI Detection & Severity + Class Correction → (3) GPS & Interactive Leaflet Map → (4) Description & Review → (5) Duplicate Check & Submission
- `/citizen/complaints` — Searchable, filterable, paginated list + detail modal/view (add evidence, feedback, reopen)

### Municipal Authority Portal (`/authority/*`)
- `/authority/dashboard` — KPI cards, complaint trends, category/severity charts, department SLA, priority queue
- `/authority/complaints` — Full triage console (verify, reject, assign field officer, update status, inspect before/after repair photos, remarks)
- `/authority/map` — Full-screen Leaflet monitoring map (severity markers, clustering, heatmap toggle, category/status filters, detail drawer)
- `/authority/analytics` — Date-filtered deep analytics, repeat hotspots, CSV & PDF report export
- `/authority/assistant` — DB-backed Agentic AI Municipal Assistant & daily situation report generator

### Field Officer Portal (`/officer/*`)
- `/officer/dashboard` — Assigned tasks, map navigation link, original evidence, before/after repair photo upload, completion remarks

### Administrator Portal (`/admin`)
- `/admin` — Tabbed console for Users & Roles, Departments, Field Officers, Categories & Severity Thresholds, AI & Duplicate Settings, Audit Logs, System Metrics

---

## 4. Phased Development Roadmap

1. **Phase 1: Project Foundation** — Scaffold backend (`FastAPI`, SQLAlchemy, Alembic, JWT/bcrypt auth, RBAC, rate limiting, seed script) and frontend (`React + Vite + Tailwind CSS + Lucide`), verify health & auth flow.
2. **Phase 2: Citizen Web Application** — Build Landing Page, Auth pages, Citizen Dashboard, 5-step Report Wizard, Track Complaint, and My Complaints with real API persistence.
3. **Phase 3: AI & Computer Vision Pipeline** — Implement replaceable `BaseCivicDetector`, `YOLOCivicDetector` + `DemoCVDetector`, annotated bounding-box renderer, explainable `RuleBasedSeverityEstimator`, and `DuplicateDetectionEngine` with image embeddings & Haversine distance.
4. **Phase 4: Municipal Authority & Field Officer Portals** — Build Authority Dashboard, Complaint Triage & Assignment, Geographic Monitoring Map (Leaflet + clustering + heatmap), Department Management, and Field Officer repair workflow.
5. **Phase 5: Analytics & Reporting** — Real DB-backed charts, hotspot detection, SLA metrics, and CSV + PDF export endpoints.
6. **Phase 6: Agentic AI Assistant & Notifications** — Implement notification triggers across all lifecycle events and the DB-backed Authority AI Assistant.
7. **Phase 7: Testing, Sample Data, Docker & Documentation** — End-to-end automated pytest suite covering all 15 required test scenarios, frontend production build, synthetic demo seed dataset, sample pothole/civic test images, Docker Compose, and complete README/SIH demo guide.
