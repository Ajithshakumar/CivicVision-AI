from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

from app.models import Complaint, ComplaintImage


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two GPS coordinates in meters."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-8:
        return 0.0
    return float(max(0.0, min(1.0, float(np.dot(a, b)) / denom)))


def find_potential_duplicates(
    db: Session,
    latitude: float,
    longitude: float,
    category: str,
    embedding: Optional[List[float]] = None,
    radius_meters: float = 120.0,
    lookback_days: int = 30,
    exclude_complaint_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Compare a new report against existing active/recent complaints using:
    - Geographic distance (configurable radius)
    - Issue category match
    - Submission date recency
    - Visual embedding cosine similarity
    Never automatically discards a complaint.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=lookback_days)

    # Bounding-box pre-filter (~1 deg lat ~ 111km)
    lat_delta = max(0.005, (radius_meters / 111000.0) * 1.5)
    lng_delta = max(0.005, (radius_meters / (111000.0 * max(0.2, math.cos(math.radians(latitude))))) * 1.5)

    candidates = (
        db.query(Complaint)
        .filter(
            Complaint.created_at >= cutoff,
            Complaint.status.notin_(["REJECTED", "CLOSED"]),
            Complaint.latitude.between(latitude - lat_delta, latitude + lat_delta),
            Complaint.longitude.between(longitude - lng_delta, longitude + lng_delta),
        )
        .all()
    )

    matches: List[Dict[str, Any]] = []
    for comp in candidates:
        if exclude_complaint_id and comp.id == exclude_complaint_id:
            continue

        dist = haversine_meters(latitude, longitude, comp.latitude, comp.longitude)
        if dist > radius_meters:
            continue

        cat_match = comp.category == category
        created = comp.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        time_diff_hours = max(0.0, (now - created).total_seconds() / 3600.0)

        # Compute max visual similarity against original images of candidate complaint
        best_img_sim = 0.0
        if embedding:
            imgs = (
                db.query(ComplaintImage)
                .filter(
                    ComplaintImage.complaint_id == comp.id,
                    ComplaintImage.embedding_json.isnot(None),
                )
                .all()
            )
            for img in imgs:
                sim = cosine_similarity(embedding, img.embedding_json)
                if sim > best_img_sim:
                    best_img_sim = sim

        geo_score = max(0.0, 1.0 - (dist / max(1.0, radius_meters)))
        cat_score = 1.0 if cat_match else 0.25
        recency_score = max(0.0, 1.0 - (time_diff_hours / (lookback_days * 24.0)))
        combined_score = (0.38 * geo_score) + (0.27 * cat_score) + (0.25 * best_img_sim) + (0.10 * recency_score)

        # Surface as potential duplicate when category matches nearby OR visual similarity is strong
        if cat_match or best_img_sim >= 0.72 or combined_score >= 0.52:
            matches.append(
                {
                    "complaint_id": comp.id,
                    "complaint_code": comp.complaint_code,
                    "category": comp.category,
                    "severity": comp.severity,
                    "status": comp.status,
                    "address": comp.address,
                    "support_count": comp.support_count,
                    "created_at": comp.created_at.isoformat(),
                    "distance_meters": round(dist, 1),
                    "image_similarity": round(best_img_sim, 3),
                    "category_match": cat_match,
                    "time_diff_hours": round(time_diff_hours, 1),
                    "combined_score": round(combined_score, 3),
                }
            )

    matches.sort(key=lambda m: m["combined_score"], reverse=True)
    return matches[:5]
