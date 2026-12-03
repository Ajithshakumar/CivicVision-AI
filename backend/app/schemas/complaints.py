from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DetectionBoxOut(BaseModel):
    detected_class: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    area_ratio: float


class SeverityAssessmentOut(BaseModel):
    severity_level: str
    score: float
    defect_size_score: float
    confidence_factor: float
    defect_count: int
    location_risk_factor: float
    traffic_obstruction_risk: float
    reasoning: List[str]
    model_type: str


class AIAnalyzeResponse(BaseModel):
    temp_image_rel_path: str
    annotated_image_rel_path: Optional[str] = None
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    image_width: int
    image_height: int
    model_name: str
    model_version: str
    is_demo_mode: bool
    demo_notice: Optional[str] = None
    primary_category: str
    primary_confidence: float
    detections: List[DetectionBoxOut]
    severity_assessment: SeverityAssessmentOut
    recommended_department_id: Optional[int] = None
    recommended_department_name: Optional[str] = None
    structured_report: Dict[str, Any]
    embedding: List[float]


class DuplicateCheckRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    category: str = Field(..., min_length=2, max_length=80)
    embedding: Optional[List[float]] = None


class DuplicateMatchOut(BaseModel):
    complaint_id: int
    complaint_code: str
    category: str
    severity: str
    status: str
    address: Optional[str] = None
    support_count: int
    created_at: str
    distance_meters: float
    image_similarity: float
    category_match: bool
    time_diff_hours: float
    combined_score: float


class FeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)
    issue_resolved_confirmed: bool = True


class ReopenRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class VerifyComplaintRequest(BaseModel):
    approved: bool
    remarks: str = Field(..., min_length=3, max_length=1000)
    department_id: Optional[int] = None


class AssignComplaintRequest(BaseModel):
    department_id: int
    field_officer_id: Optional[int] = None
    notes: Optional[str] = Field(None, max_length=1000)


class UpdateStatusRequest(BaseModel):
    new_status: str
    remarks: Optional[str] = Field(None, max_length=1000)


class AssistantQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500)
