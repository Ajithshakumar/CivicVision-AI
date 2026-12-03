# CivicVision AI — AI-Powered Road Damage & Civic Issue Detection System

CivicVision AI is an AI-powered platform that detects and reports civic issues like potholes, damaged roads, garbage and drainage problems using Computer Vision and GPS. It enables citizens to submit complaints and helps authorities prioritize, track and resolve issues efficiently through an intelligent dashboard.

> **Smart India Hackathon (SIH)** Full-Stack Platform for Automated Civic Infrastructure Reporting, Computer Vision Defect Detection, Explainable Severity Triage, Spatial Duplicate Prevention, and Municipal Repair Accountability.

---

## Key Features
- **Modular Computer Vision Pipeline**: Replaceable `BaseCivicDetector` supporting custom-trained **Ultralytics YOLOv8** weights (`ml/models/civic_yolo.pt`) plus a transparent **Demo CV Analyzer** (`DemoCVDetector`) when custom weights are not yet loaded.
- **10 Civic Infrastructure Classes**: Potholes, Road Cracks, Damaged Road Surfaces, Broken Streetlights, Overflowing Garbage Bins, Garbage Accumulation, Open/Damaged Manholes, Blocked Drainage, Waterlogging, and Damaged Road Signs.
- **Explainable Severity Engine**: Separates severity (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) from raw detection confidence using defect coverage, cluster count, location/traffic risk, and hazard weights.
- **Spatial + Visual Duplicate Detection**: Uses Haversine radius, category match, recency, and 72-D visual image embeddings—letting citizens endorse existing reports or confirm distinct issues without silently discarding submissions.
- **Role-Based Portals (RBAC)**:
  - **Citizen Portal**: 5-step Report Wizard, GPS + Leaflet map fallback, Track by ID, My Complaints, add evidence, feedback & reopen.
  - **Municipal Authority Dashboard**: KPIs, triage queue, verify/reject, field officer assignment, Leaflet Geo Monitoring (markers, clustering, heatmap), CSV/PDF exports, and DB-backed Agentic AI Assistant.
  - **Field Officer Portal**: Assigned tasks, map navigation, before/after repair photo upload & completion remarks.
  - **System Admin Console**: Users, Departments, Categories, AI/Duplicate Thresholds & Audit Logs.

---

## Quick Start (Local Development)

### 1. Backend Setup
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\pip install -r backend\requirements.txt
.\backend\.venv\Scripts\python ml\datasets\generate_samples.py
cd backend
..\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
*Note: On Windows, run `.\backend\.venv\Scripts\uvicorn app.main:app --reload --port 8000` from `backend/`.*
API Docs (Swagger): `http://localhost:8000/docs`

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

### 3. Docker Compose (PostgreSQL + PostGIS + FastAPI + Nginx)
```bash
cp .env.example .env
docker compose up --build
```

---

## SIH Demo Accounts
| Role | Email | Password |
|------|-------|----------|
| Citizen | `citizen@civicvision.in` | `Citizen@123` |
| Municipal Authority | `authority@civicvision.in` | `Authority@123` |
| Field Officer (Roads) | `officer@civicvision.in` | `Officer@123` |
| Field Officer (Drainage) | `drainage.officer@civicvision.in` | `Officer@123` |
| System Administrator | `admin@civicvision.in` | `Admin@123` |

---

## Running Tests
```powershell
.\backend\.venv\Scripts\pytest backend\tests\test_civicvision.py -v
```

## Integrating Custom YOLO Weights
See [ml/README.md](ml/README.md) for dataset schema, training (`ml/training/train_yolo.py`), and dropping `ml/models/civic_yolo.pt` into place without modifying application code.
