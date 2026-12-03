"""
YOLOv8 Custom Training Script for CivicVision AI (10 Civic Infrastructure Classes).
Run with: python ml/training/train_yolo.py --data ml/datasets/civic_dataset.yaml --epochs 50
"""
import argparse


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8 on CivicVision 10-class civic dataset")
    parser.add_argument("--data", default="ml/datasets/civic_dataset.yaml", help="Path to YOLO dataset YAML")
    parser.add_argument("--base-model", default="yolov8n.pt", help="Pretrained base checkpoint")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--output", default="ml/models/civic_yolo.pt")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.base_model)
    results = model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, project="ml/runs", name="civic_yolo")
    print("Training complete:", results)
    print(f"Copy best weights to {args.output} to enable production YOLO mode.")


if __name__ == "__main__":
    main()
