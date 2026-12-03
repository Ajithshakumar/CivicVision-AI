from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import json
import re

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.detector import CATEGORY_TO_DEPARTMENT_CODE, CLASS_DISPLAY_NAMES, DetectionResult
from app.ai.severity import SeverityResult
from app.core.config import settings
from app.models import Complaint, Department

SAFETY_IMPACT_MAP = {
    "pothole": "Risk of sudden vehicle wheel damage, two-wheeler skidding, and traffic bottlenecks.",
    "road_crack": "Moisture ingress accelerating pavement failure and potential trip hazard for pedestrians.",
    "damaged_road_surface": "Uneven carriageway reducing braking traction and causing lane swerving.",
    "broken_streetlight": "Low visibility during night hours increasing pedestrian vulnerability and accident risk.",
    "overflowing_garbage_bin": "Bio-waste spillage, vector breeding, odor nuisance, and footpath obstruction.",
    "garbage_accumulation": "Sanitation hazard, blocked roadside runoff, and environmental contamination.",
    "open_or_damaged_manhole": "Critical fall hazard for pedestrians and severe axle/suspension danger for vehicles.",
    "blocked_drainage": "Impaired stormwater discharge causing road flooding and structural erosion.",
    "waterlogging": "Hydroplaning hazard, hidden road defects beneath standing water, and traffic gridlock.",
    "damaged_road_sign": "Missing regulatory or warning guidance elevating collision risk at junctions.",
}

NEXT_ACTION_MAP = {
    "LOW": "Schedule routine inspection and include in next ward maintenance cycle.",
    "MEDIUM": "Verify site photo and assign field officer within standard department SLA.",
    "HIGH": "Prioritize rapid field inspection, place temporary safety warning if needed, and schedule repair.",
    "CRITICAL": "Dispatch emergency field crew immediately; deploy barricades/cones to prevent injury or accidents.",
}


def build_structured_issue_report(
    category: str,
    detection_result: DetectionResult,
    severity_result: SeverityResult,
    latitude: float,
    longitude: float,
    address: Optional[str],
    department_name: Optional[str],
) -> Dict[str, Any]:
    """
    Generate a structured AI issue analysis report grounded strictly in observed CV outputs,
    severity metrics, and location data. Never fabricates inspection or repair claims.
    """
    display_cat = CLASS_DISPLAY_NAMES.get(category, category.replace("_", " ").title())
    dept_label = department_name or CATEGORY_TO_DEPARTMENT_CODE.get(category, "Public Infrastructure")
    safety_impact = SAFETY_IMPACT_MAP.get(
        category, "Potential public safety or civic mobility disruption requiring verification."
    )
    next_action = NEXT_ACTION_MAP.get(severity_result.severity_level, NEXT_ACTION_MAP["MEDIUM"])

    report = {
        "detected_issue": display_cat,
        "category_slug": category,
        "detection_confidence": round(detection_result.primary_confidence, 4),
        "detections_count": len(detection_result.detections),
        "is_demo_mode": detection_result.is_demo_mode,
        "model_name": detection_result.model_name,
        "estimated_severity": severity_result.severity_level,
        "severity_score": severity_result.score,
        "severity_reasoning": severity_result.reasoning,
        "location": {
            "latitude": latitude,
            "longitude": longitude,
            "address": address or f"Lat {latitude:.5f}, Lng {longitude:.5f}",
        },
        "possible_safety_impact": safety_impact,
        "recommended_department": dept_label,
        "recommended_next_action": next_action,
        "llm_explanation": None,
    }

    if settings.LLM_API_KEY:
        llm_text = _try_llm_explanation(report)
        if llm_text:
            report["llm_explanation"] = llm_text

    if not report["llm_explanation"]:
        mode_tag = "[Demo CV Analysis]" if detection_result.is_demo_mode else "[YOLO CV Analysis]"
        report["llm_explanation"] = (
            f"{mode_tag} Identified {display_cat} ({len(detection_result.detections)} region(s), "
            f"primary detection confidence {detection_result.primary_confidence * 100:.0f}%). "
            f"Severity is assessed as {severity_result.severity_level} ({severity_result.score}/100). "
            f"Safety Impact: {safety_impact} Recommended Department: {dept_label}. Action: {next_action}"
        )

    return report


def _try_llm_explanation(report: Dict[str, Any]) -> Optional[str]:
    try:
        prompt = (
            "Summarize this civic infrastructure inspection JSON into 2 concise, factual sentences for a municipal engineer. "
            "Do NOT invent any measurements, repairs, or facts not present in the JSON:\n"
            + json.dumps(report, ensure_ascii=True)
        )
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                json={
                    "model": settings.LLM_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "max_tokens": 160,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def answer_authority_query(db: Session, query: str, user_name: str) -> Dict[str, Any]:
    """
    Read-only DB-backed Agentic AI Assistant for Municipal Authorities.
    Never modifies complaint statuses, never rejects/closes cases, and never invents numbers.
    """
    q = query.strip()
    q_lower = q.lower()
    now = datetime.now(timezone.utc)

    # Extract optional day window (e.g., "more than 7 days")
    days_match = re.search(r"(\d+)\s*day", q_lower)
    days_threshold = int(days_match.group(1)) if days_match else None

    unresolved_statuses = ["SUBMITTED", "AI_ANALYZED", "UNDER_REVIEW", "VERIFIED", "ASSIGNED", "IN_PROGRESS", "REOPENED"]

    base_q = db.query(Complaint)
    filters_applied: List[str] = []

    if "critical" in q_lower:
        base_q = base_q.filter(Complaint.severity == "CRITICAL")
        filters_applied.append("severity=CRITICAL")
    elif "high" in q_lower:
        base_q = base_q.filter(Complaint.severity.in_(["HIGH", "CRITICAL"]))
        filters_applied.append("severity in [HIGH, CRITICAL]")
    elif "medium" in q_lower:
        base_q = base_q.filter(Complaint.severity == "MEDIUM")
        filters_applied.append("severity=MEDIUM")
    elif "low" in q_lower:
        base_q = base_q.filter(Complaint.severity == "LOW")
        filters_applied.append("severity=LOW")

    if any(k in q_lower for k in ["road", "pothole", "crack"]):
        base_q = base_q.filter(Complaint.category.in_(["pothole", "road_crack", "damaged_road_surface"]))
        filters_applied.append("category in road issues")
    elif any(k in q_lower for k in ["drain", "water", "manhole", "flood"]):
        base_q = base_q.filter(Complaint.category.in_(["open_or_damaged_manhole", "blocked_drainage", "waterlogging"]))
        filters_applied.append("category in drainage/waterlogging")
    elif any(k in q_lower for k in ["garbage", "waste", "bin"]):
        base_q = base_q.filter(Complaint.category.in_(["overflowing_garbage_bin", "garbage_accumulation"]))
        filters_applied.append("category in waste management")
    elif any(k in q_lower for k in ["light", "street"]):
        base_q = base_q.filter(Complaint.category == "broken_streetlight")
        filters_applied.append("category=broken_streetlight")

    if any(k in q_lower for k in ["unresolved", "pending", "open", "overdue"]):
        base_q = base_q.filter(Complaint.status.in_(unresolved_statuses))
        filters_applied.append("status=unresolved")
    elif "resolved" in q_lower:
        base_q = base_q.filter(Complaint.status.in_(["RESOLVED", "CLOSED"]))
        filters_applied.append("status in [RESOLVED, CLOSED]")

    if days_threshold is not None and any(k in q_lower for k in ["more than", "older", "over", "unresolved", "pending"]):
        cutoff = now - timedelta(days=days_threshold)
        base_q = base_q.filter(Complaint.created_at <= cutoff)
        filters_applied.append(f"age >= {days_threshold} days")

    # Daily situation report or recurring hotspots
    if any(k in q_lower for k in ["situation report", "daily report", "summary", "overview"]):
        total = db.query(func.count(Complaint.id)).scalar() or 0
        open_cnt = db.query(func.count(Complaint.id)).filter(Complaint.status.in_(unresolved_statuses)).scalar() or 0
        critical_cnt = (
            db.query(func.count(Complaint.id))
            .filter(Complaint.severity == "CRITICAL", Complaint.status.in_(unresolved_statuses))
            .scalar()
            or 0
        )
        high_cnt = (
            db.query(func.count(Complaint.id))
            .filter(Complaint.severity == "HIGH", Complaint.status.in_(unresolved_statuses))
            .scalar()
            or 0
        )
        pending_verify = (
            db.query(func.count(Complaint.id))
            .filter(Complaint.status.in_(["SUBMITTED", "AI_ANALYZED", "UNDER_REVIEW", "REOPENED"]))
            .scalar()
            or 0
        )
        top_areas = (
            db.query(Complaint.ward_area, func.count(Complaint.id).label("cnt"))
            .filter(Complaint.ward_area.isnot(None))
            .group_by(Complaint.ward_area)
            .order_by(func.count(Complaint.id).desc())
            .limit(3)
            .all()
        )
        top_cats = (
            db.query(Complaint.category, func.count(Complaint.id).label("cnt"))
            .group_by(Complaint.category)
            .order_by(func.count(Complaint.id).desc())
            .limit(3)
            .all()
        )
        area_text = ", ".join(f"{a} ({c})" for a, c in top_areas) if top_areas else "No ward data yet"
        cat_text = ", ".join(f"{c.replace('_', ' ')} ({n})" for c, n in top_cats) if top_cats else "None"

        records = (
            db.query(Complaint)
            .filter(Complaint.status.in_(unresolved_statuses))
            .order_by(Complaint.priority_score.desc(), Complaint.created_at.asc())
            .limit(8)
            .all()
        )
        summary = (
            f"Daily Municipal Situation Report (prepared for {user_name}):\n"
            f"• Total persisted complaints: {total} | Active unresolved: {open_cnt}\n"
            f"• Immediate attention: {critical_cnt} CRITICAL and {high_cnt} HIGH open complaints; "
            f"{pending_verify} awaiting officer verification.\n"
            f"• Top affected areas: {area_text}\n"
            f"• Top issue categories: {cat_text}\n"
            f"• Recommendation: Prioritize CRITICAL open issues in the priority queue below; human officer confirmation is required for assignment or closure."
        )
        return {
            "query": q,
            "summary": summary,
            "filters_applied": ["daily_situation_report"],
            "matched_count": len(records),
            "records": [_serialize_assistant_record(c) for c in records],
            "recommended_actions": [
                "Verify pending AI-analyzed complaints in high-density wards.",
                "Assign available field officers to CRITICAL open complaints first.",
                "Review repeat complaint clusters on the Geographic Monitoring map.",
            ],
            "requires_human_approval": True,
        }

    # Standard filtered retrieval
    matched = (
        base_q.order_by(Complaint.priority_score.desc(), Complaint.created_at.asc())
        .limit(15)
        .all()
    )
    total_matched = base_q.count()

    if total_matched == 0:
        summary = (
            f"No database records matched your query ({', '.join(filters_applied) or 'general search'}). "
            "Try broadening the severity, category, or age threshold."
        )
    else:
        dept_counts: Dict[str, int] = {}
        for comp in matched:
            dname = comp.department.name if comp.department else "Unassigned"
            dept_counts[dname] = dept_counts.get(dname, 0) + 1
        dept_str = ", ".join(f"{k}: {v}" for k, v in dept_counts.items())
        summary = (
            f"Found {total_matched} database-backed complaint(s) matching [{', '.join(filters_applied) or 'all records'}]. "
            f"Showing top {len(matched)} ordered by priority score. Department breakdown in sample: {dept_str}."
        )

    return {
        "query": q,
        "summary": summary,
        "filters_applied": filters_applied or ["all_complaints"],
        "matched_count": total_matched,
        "records": [_serialize_assistant_record(c) for c in matched],
        "recommended_actions": [
            "Inspect listed records and verify evidence before dispatching crews.",
            "All status transitions and rejections require explicit officer authorization.",
        ],
        "requires_human_approval": True,
    }


def _serialize_assistant_record(c: Complaint) -> Dict[str, Any]:
    created = c.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_days = round((datetime.now(timezone.utc) - created).total_seconds() / 86400.0, 1)
    return {
        "id": c.id,
        "complaint_code": c.complaint_code,
        "category": c.category,
        "severity": c.severity,
        "status": c.status,
        "ward_area": c.ward_area,
        "address": c.address,
        "priority_score": c.priority_score,
        "age_days": age_days,
        "is_demo_data": c.is_demo_data,
        "created_at": c.created_at.isoformat(),
    }
