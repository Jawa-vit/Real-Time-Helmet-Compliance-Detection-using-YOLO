from ultralytics import YOLO

model = YOLO("best.pt")

results = model.predict(
    source="dataset/test/images",
    conf=0.5,
    save=True
)

print("Detection Complete")