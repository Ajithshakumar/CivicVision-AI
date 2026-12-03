"""Standalone inference script for verifying CivicVision CV detector on sample images."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.detector import get_civic_detector


def main():
    parser = argparse.ArgumentParser(description="Run CivicVision CV detection on a single image")
    parser.add_argument("image_path", help="Path to JPG/PNG/WebP image")
    args = parser.parse_args()

    detector = get_civic_detector()
    out_dir = ROOT / "storage" / "annotated"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = detector.detect(Path(args.image_path), out_dir)
    print(f"Model: {res.model_name} (Demo Mode: {res.is_demo_mode})")
    print(f"Primary: {res.primary_category} ({res.primary_confidence:.2%})")
    for i, b in enumerate(res.detections, 1):
        print(f"  Box {i}: {b.detected_class} conf={b.confidence:.2f} bbox=({b.bbox_x1}, {b.bbox_y1}, {b.bbox_x2}, {b.bbox_y2})")
    print(f"Annotated saved: storage/{res.annotated_image_rel_path}")


if __name__ == "__main__":
    main()
