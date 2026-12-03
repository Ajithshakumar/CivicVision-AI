from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List

from app.ai.detector import DetectionBox


@dataclass
class SeverityResult:
    severity_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    score: float  # 0..100
    defect_size_score: float
    confidence_factor: float
    defect_count: int
    location_risk_factor: float
    traffic_obstruction_risk: float
    reasoning: List[str]
    model_type: str = "rule_based_v1"


CATEGORY_BASE_HAZARD: Dict[str, float] = {
    "open_or_damaged_manhole": 38.0,
    "waterlogging": 30.0,
    "pothole": 28.0,
    "damaged_road_sign": 25.0,
    "damaged_road_surface": 24.0,
    "blocked_drainage": 23.0,
    "broken_streetlight": 22.0,
    "overflowing_garbage_bin": 18.0,
    "garbage_accumulation": 17.0,
    "road_crack": 15.0,
}

LOCATION_RISK_MULTIPLIER: Dict[str, float] = {
    "school_hospital_zone": 1.25,
    "highway_arterial": 1.20,
    "intersection": 1.18,
    "commercial_hub": 1.10,
    "urban_road": 1.00,
    "residential_lane": 0.90,
}


class BaseSeverityEstimator(ABC):
    """Replaceable severity estimation interface."""

    @abstractmethod
    def assess(
        self,
        category: str,
        detections: List[DetectionBox],
        location_type: str = "urban_road",
        thresholds: Dict[str, List[float]] | None = None,
    ) -> SeverityResult:
        raise NotImplementedError


class RuleBasedSeverityEstimator(BaseSeverityEstimator):
    """
    Explainable severity assessment engine.
    Explicitly separates severity from object-detection confidence by combining:
    - Category intrinsic safety hazard
    - Estimated bounding-box defect coverage
    - Multi-defect cluster count
    - Location / traffic obstruction context
    - Detection reliability factor (used only as a weighting modifier, never as severity itself)
    """

    def assess(
        self,
        category: str,
        detections: List[DetectionBox],
        location_type: str = "urban_road",
        thresholds: Dict[str, List[float]] | None = None,
    ) -> SeverityResult:
        thresholds = thresholds or {
            "LOW": [0, 35],
            "MEDIUM": [35, 60],
            "HIGH": [60, 82],
            "CRITICAL": [82, 100],
        }

        base_hazard = CATEGORY_BASE_HAZARD.get(category, 20.0)
        defect_count = max(1, len(detections))
        total_area = sum(d.area_ratio for d in detections) if detections else 0.12
        max_area = max((d.area_ratio for d in detections), default=0.12)
        avg_conf = (
            sum(d.confidence for d in detections) / len(detections) if detections else 0.55
        )

        # 1. Defect size score (0..32)
        defect_size_score = min(32.0, (max_area * 95.0) + (total_area * 25.0))

        # 2. Multi-defect density bonus (0..14)
        cluster_bonus = min(14.0, (defect_count - 1) * 6.5)

        # 3. Traffic / pedestrian obstruction risk (0..20)
        obstruction_base = 14.0 if category in {"open_or_damaged_manhole", "pothole", "waterlogging", "damaged_road_sign"} else 8.0
        if max_area > 0.18:
            obstruction_base += 5.0
        traffic_obstruction_risk = min(20.0, obstruction_base)

        # 4. Location multiplier
        loc_mult = LOCATION_RISK_MULTIPLIER.get(location_type, 1.0)
        location_risk_factor = round(loc_mult, 2)

        # 5. Confidence reliability modifier (0.88 .. 1.05 — never treated as severity itself)
        confidence_factor = round(0.88 + (avg_conf * 0.17), 3)

        raw_score = (base_hazard + defect_size_score + cluster_bonus + traffic_obstruction_risk) * loc_mult * confidence_factor
        final_score = round(max(10.0, min(99.0, raw_score)), 1)

        level = "MEDIUM"
        for lvl in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            bounds = thresholds.get(lvl)
            if bounds and len(bounds) == 2:
                low_b, high_b = bounds
                if lvl == "CRITICAL" and final_score >= low_b:
                    level = "CRITICAL"
                    break
                if low_b <= final_score < high_b:
                    level = lvl
                    break

        reasoning: List[str] = [
            f"Base safety hazard for '{category.replace('_', ' ')}' contributed {base_hazard:.0f} risk points.",
            f"Estimated defect coverage ({total_area * 100:.1f}% of frame across {defect_count} detected region(s)) added {defect_size_score + cluster_bonus:.1f} points.",
            f"Traffic/pedestrian obstruction risk rated at {traffic_obstruction_risk:.1f}/20.",
            f"Location context '{location_type.replace('_', ' ')}' applied a {loc_mult:.2f}x risk factor.",
            f"Detection reliability factor ({confidence_factor:.2f}x from {avg_conf * 100:.0f}% mean CV confidence) adjusted final score to {final_score}/100 ({level}).",
        ]

        return SeverityResult(
            severity_level=level,
            score=final_score,
            defect_size_score=round(defect_size_score, 2),
            confidence_factor=confidence_factor,
            defect_count=defect_count,
            location_risk_factor=location_risk_factor,
            traffic_obstruction_risk=round(traffic_obstruction_risk, 2),
            reasoning=reasoning,
        )
