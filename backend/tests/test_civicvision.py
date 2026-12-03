import asyncio
import io
from pathlib import Path
import sys
import uuid

import httpx
import pytest
from PIL import Image, ImageDraw

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database.demo_seed import seed_demo_complaints  # noqa: E402
from app.database.init_db import init_database  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402


class ASGISyncClient:
    """Synchronous test client backed by httpx.ASGITransport (no OS socketpair required)."""

    def __init__(self, asgi_app):
        self.app = asgi_app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _call():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
                timeout=30.0,
            ) as ac:
                return await ac.request(method, url, **kwargs)

        return asyncio.run(_call())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


def _make_test_image_bytes(kind: str = "pothole") -> bytes:
    img = Image.new("RGB", (640, 420), (74, 78, 84))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 640, 100], fill=(175, 205, 230))
    if kind == "pothole":
        draw.ellipse([200, 190, 440, 350], fill=(22, 24, 28), outline=(120, 110, 100), width=6)
    elif kind == "multi":
        draw.ellipse([100, 200, 260, 330], fill=(22, 24, 28), outline=(120, 110, 100), width=5)
        draw.ellipse([400, 220, 560, 360], fill=(22, 24, 28), outline=(120, 110, 100), width=5)
    elif kind == "repaired":
        draw.rectangle([180, 180, 460, 360], fill=(55, 58, 64))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


@pytest.fixture(scope="module")
def client():
    init_database()
    db = SessionLocal()
    try:
        seed_demo_complaints(db)
    finally:
        db.close()
    return ASGISyncClient(app)


def _login(client: ASGISyncClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_01_citizen_registration_and_login(client: ASGISyncClient):
    unique_email = f"citizen_{uuid.uuid4().hex[:8]}@test.in"
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Citizen",
            "email": unique_email,
            "phone": "+919999988888",
            "password": "TestPassword@123",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["user"]["role"] == "citizen"
    assert data["access_token"]

    login = client.post("/api/auth/login", json={"email": unique_email, "password": "TestPassword@123"})
    assert login.status_code == 200


def test_02_upload_valid_and_invalid_images(client: ASGISyncClient):
    token = _login(client, "citizen@civicvision.in", "Citizen@123")
    headers = {"Authorization": f"Bearer {token}"}

    # Invalid file extension
    bad_ext = client.post(
        "/api/ai/analyze-image",
        headers=headers,
        files={"file": ("malware.txt", b"not an image", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Corrupted JPEG bytes
    bad_bytes = client.post(
        "/api/ai/analyze-image",
        headers=headers,
        files={"file": ("broken.jpg", b"not-real-jpeg-data", "image/jpeg")},
    )
    assert bad_bytes.status_code == 400

    # Valid JPEG
    valid_bytes = _make_test_image_bytes("pothole")
    ok = client.post(
        "/api/ai/analyze-image",
        headers=headers,
        files={"file": ("pothole_road.jpg", valid_bytes, "image/jpeg")},
        data={"location_type": "highway_arterial"},
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["is_demo_mode"] is True
    assert len(body["detections"]) >= 1
    assert body["severity_assessment"]["severity_level"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert body["annotated_image_rel_path"]


def test_03_multi_defect_detection(client: ASGISyncClient):
    token = _login(client, "citizen@civicvision.in", "Citizen@123")
    headers = {"Authorization": f"Bearer {token}"}
    res = client.post(
        "/api/ai/analyze-image",
        headers=headers,
        files={"file": ("multi_pothole.jpg", _make_test_image_bytes("multi"), "image/jpeg")},
        data={"location_type": "intersection"},
    )
    assert res.status_code == 200
    assert len(res.json()["detections"]) >= 1


def test_04_rbac_access_restrictions(client: ASGISyncClient):
    citizen_token = _login(client, "citizen@civicvision.in", "Citizen@123")
    res = client.get("/api/authority/complaints", headers={"Authorization": f"Bearer {citizen_token}"})
    assert res.status_code == 403

    res_admin = client.get("/api/admin/users", headers={"Authorization": f"Bearer {citizen_token}"})
    assert res_admin.status_code == 403


def test_05_full_sih_end_to_end_lifecycle_and_duplicates(client: ASGISyncClient):
    citizen_token = _login(client, "citizen@civicvision.in", "Citizen@123")
    authority_token = _login(client, "authority@civicvision.in", "Authority@123")
    officer_token = _login(client, "officer@civicvision.in", "Officer@123")

    c_headers = {"Authorization": f"Bearer {citizen_token}"}
    a_headers = {"Authorization": f"Bearer {authority_token}"}
    o_headers = {"Authorization": f"Bearer {officer_token}"}

    # 1. Analyze pothole photo
    pothole_bytes = _make_test_image_bytes("pothole")
    analyze = client.post(
        "/api/ai/analyze-image",
        headers=c_headers,
        files={"file": ("sih_pothole.jpg", pothole_bytes, "image/jpeg")},
        data={"location_type": "highway_arterial"},
    )
    assert analyze.status_code == 200
    emb = analyze.json()["embedding"]

    # 2. Submit new complaint with manual coordinates (GPS fallback scenario)
    lat, lng = 12.981234, 77.612345
    submit = client.post(
        "/api/complaints",
        headers=c_headers,
        data={
            "category": "pothole",
            "latitude": str(lat),
            "longitude": str(lng),
            "address": "SIH Demo Junction, Outer Ring Road",
            "ward_area": "Ward 150 - Bellandur",
            "location_type": "highway_arterial",
            "description": "Deep pothole near bus bay.",
        },
        files=[("files", ("sih_pothole.jpg", pothole_bytes, "image/jpeg"))],
    )
    assert submit.status_code == 201, submit.text
    comp = submit.json()
    comp_id = comp["id"]
    comp_code = comp["complaint_code"]
    assert comp["status"] == "AI_ANALYZED"
    assert comp["is_demo_data"] is False

    # 3. Duplicate check near same coordinates detects the new complaint
    dup = client.post(
        "/api/complaints/check-duplicates",
        headers=c_headers,
        json={"latitude": lat + 0.0001, "longitude": lng + 0.0001, "category": "pothole", "embedding": emb},
    )
    assert dup.status_code == 200
    matches = dup.json()
    assert any(m["complaint_code"] == comp_code for m in matches)

    # 4. Authority verifies complaint
    verify = client.post(
        f"/api/authority/complaints/{comp_id}/verify",
        headers=a_headers,
        json={"approved": True, "remarks": "Verified pothole hazard from uploaded evidence."},
    )
    assert verify.status_code == 200
    assert verify.json()["status"] == "VERIFIED"

    # 5. Authority assigns to Road Maintenance & Field Officer
    meta = client.get("/api/authority/departments", headers=a_headers).json()
    road_dept = next(d for d in meta["departments"] if d["code"] == "ROAD")
    road_officer = next(o for o in meta["field_officers"] if o["department_id"] == road_dept["id"])

    assign = client.post(
        f"/api/authority/complaints/{comp_id}/assign",
        headers=a_headers,
        json={"department_id": road_dept["id"], "field_officer_id": road_officer["id"], "notes": "Priority repair"},
    )
    assert assign.status_code == 200
    assert assign.json()["status"] == "ASSIGNED"

    # 6. Field officer starts work & uploads before/after repair evidence
    start = client.post(f"/api/officer/assignments/{comp_id}/start", headers=o_headers)
    assert start.status_code == 200
    assert start.json()["status"] == "IN_PROGRESS"

    complete = client.post(
        f"/api/officer/assignments/{comp_id}/complete",
        headers=o_headers,
        data={"completion_remarks": "Hot-mix asphalt applied and compacted."},
        files={
            "before_photo": ("before.jpg", pothole_bytes, "image/jpeg"),
            "after_photo": ("after.jpg", _make_test_image_bytes("repaired"), "image/jpeg"),
        },
    )
    assert complete.status_code == 200, complete.text

    # 7. Authority marks complaint RESOLVED after verifying repair evidence
    resolve = client.post(
        f"/api/authority/complaints/{comp_id}/status",
        headers=a_headers,
        json={"new_status": "RESOLVED", "remarks": "After-repair photo verified satisfactory."},
    )
    assert resolve.status_code == 200
    assert resolve.json()["status"] == "RESOLVED"

    # 8. Citizen receives notification & submits feedback (closing the case)
    notifs = client.get("/api/notifications", headers=c_headers).json()
    assert any(comp_code in n["title"] for n in notifs["items"])

    fb = client.post(
        f"/api/complaints/{comp_id}/feedback",
        headers=c_headers,
        json={"rating": 5, "comment": "Fixed cleanly within hours!", "issue_resolved_confirmed": True},
    )
    assert fb.status_code == 200
    assert fb.json()["status"] == "CLOSED"

    # 9. Public tracking endpoint hides citizen PII
    track = client.get(f"/api/complaints/track/{comp_code}")
    assert track.status_code == 200
    assert "citizen" not in track.json()


def test_06_analytics_exports_and_assistant(client: ASGISyncClient):
    authority_token = _login(client, "authority@civicvision.in", "Authority@123")
    a_headers = {"Authorization": f"Bearer {authority_token}"}

    analytics = client.get("/api/authority/analytics", headers=a_headers)
    assert analytics.status_code == 200
    assert analytics.json()["kpis"]["total_reported"] >= 1

    csv_resp = client.get("/api/authority/reports/export?format=csv", headers=a_headers)
    assert csv_resp.status_code == 200
    assert "Complaint ID" in csv_resp.text

    pdf_resp = client.get("/api/authority/reports/export?format=pdf", headers=a_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    assistant = client.post(
        "/api/authority/assistant/query",
        headers=a_headers,
        json={"query": "Show me all high-severity road issues that have remained unresolved for more than 7 days."},
    )
    assert assistant.status_code == 200
    assert assistant.json()["requires_human_approval"] is True
