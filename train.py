"""
Train YOLOv8 on the Hard Hat dataset from Roboflow
Run once → produces best.pt → then use detector.py
"""

from ultralytics import YOLO
from roboflow import Roboflow
import torch
from pathlib import Path


def download_dataset(api_key: str, save_dir: str = "dataset") -> str:
    """Download Hard Hat Workers dataset from Roboflow."""
    rf = Roboflow(api_key=api_key)
    project = rf.workspace("joseph-nelson").project("hard-hat-workers")
    dataset = project.version(1).download("yolov8", location=save_dir)
    print(f"✅ Dataset downloaded to: {save_dir}")
    return dataset.location


def train(data_yaml: str, epochs: int = 50, img_size: int = 640):
    """Train YOLOv8n on the dataset."""

    print(f"\n🚀 Starting training")
    print(f"   GPU available : {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"   GPU           : {torch.cuda.get_device_name(0)}")

    model = YOLO("yolov8n.pt")   # nano — fast; swap to yolov8m.pt for better accuracy

    # ✅ FIX: indentation was broken in original — entire call was outside the function
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=img_size,
        batch=4,                   # increase to 8/16 if your GPU has enough VRAM
        workers=0,                 # set to 0 on Windows to avoid multiprocessing issues
        device=0 if torch.cuda.is_available() else "cpu",
        name="helmet_detector",
        patience=10,               # early stopping
        augment=True,
        mosaic=1.0,
        verbose=True,
    )

    # ✅ FIX: was hardcoded to "runs/detect3/" which only worked by accident
    #         ultralytics auto-increments: detect/, detect2/, detect3/ etc.
    #         Use results.save_dir instead so it always points to the right folder
    best_weights = Path(results.save_dir) / "weights" / "best.pt"

    print(f"\n✅ Training complete!")
    print(f"   Best weights : {best_weights}")

    map50 = results.results_dict.get("metrics/mAP50(B)", None)
    if map50 is not None:
        print(f"   mAP50        : {map50:.4f}")

    return best_weights


def validate(weights_path: str, data_yaml: str):
    """Validate the trained model and print metrics."""
    model   = YOLO(weights_path)
    metrics = model.val(data=data_yaml)

    print(f"\n📊 Validation Results:")
    print(f"   mAP50     : {metrics.box.map50:.4f}")
    print(f"   mAP50-95  : {metrics.box.map:.4f}")
    print(f"   Precision : {metrics.box.mp:.4f}")
    print(f"   Recall    : {metrics.box.mr:.4f}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train helmet detection model")
    parser.add_argument("--api-key",       required=True,       help="Roboflow API key (get free at roboflow.com)")
    parser.add_argument("--epochs",        type=int, default=50, help="Number of training epochs")
    parser.add_argument("--img-size",      type=int, default=640)
    parser.add_argument("--skip-download", action="store_true",  help="Skip dataset download (use existing dataset/)")
    args = parser.parse_args()

    if not args.skip_download:
        dataset_dir = download_dataset(args.api_key)
        data_yaml   = f"{dataset_dir}/data.yaml"
    else:
        data_yaml = "dataset/data.yaml"

    weights = train(data_yaml, epochs=args.epochs, img_size=args.img_size)
    validate(str(weights), data_yaml)