"""Model evaluation script for CivicVision AI custom YOLO weights."""
import argparse


def main():
    parser = argparse.ArgumentParser(description="Evaluate trained CivicVision YOLO weights")
    parser.add_argument("--weights", default="ml/models/civic_yolo.pt")
    parser.add_argument("--data", default="ml/datasets/civic_dataset.yaml")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.weights)
    metrics = model.val(data=args.data)
    print(f"mAP50: {metrics.box.map50:.4f}")
    print(f"mAP50-95: {metrics.box.map:.4f}")


if __name__ == "__main__":
    main()
