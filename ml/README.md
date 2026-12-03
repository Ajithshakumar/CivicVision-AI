# CivicVision AI — Machine Learning & Computer Vision Module

This directory keeps trained model weights, datasets, training scripts, standalone inference, and evaluation separate from application source code.

## Directory Layout
- `models/` — Place custom-trained Ultralytics YOLO weights here as `civic_yolo.pt`.
- `datasets/` — YOLO-format dataset config (`civic_dataset.yaml`) and sample demonstration images (`sample_images/`).
- `training/` — `train_yolo.py` for training YOLOv8 on the 10 civic infrastructure classes.
- `inference/` — `predict.py` standalone CLI inference wrapper.
- `evaluation/` — `evaluate.py` mAP / precision / recall validation script.

## Pluggable Model Integration
1. Train or obtain a custom YOLOv8 model trained on the 10 civic classes:
   `pothole`, `road_crack`, `damaged_road_surface`, `broken_streetlight`, `overflowing_garbage_bin`, `garbage_accumulation`, `open_or_damaged_manhole`, `blocked_drainage`, `waterlogging`, `damaged_road_sign`.
2. Save the weights as `ml/models/civic_yolo.pt` (or set `YOLO_MODEL_PATH` in `.env`).
3. Install `ultralytics` and `torch` in `backend/.venv`.
4. Restart the backend — `get_civic_detector()` automatically switches from `DemoCVDetector` to `YOLOCivicDetector` without any API or UI changes.
