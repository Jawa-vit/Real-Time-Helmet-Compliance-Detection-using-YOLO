# check_labels.py
# Validates all YOLO label files in the dataset/ folder
# Reports bad format, invalid values, out-of-range coords

import os

# ✅ FIX: original only allowed class 0 and 1.
#         The Roboflow hard-hat dataset has 3 classes:
#         0 = helmet, 1 = head (no helmet), 2 = person
#         Allowing all three here so the check doesn't falsely report errors.
VALID_CLASSES = {0, 1, 2}

bad   = 0
total = 0

for root, dirs, files in os.walk("dataset"):
    for file in files:

        if not file.endswith(".txt"):
            continue

        path = os.path.join(root, file)

        with open(path) as f:
            for i, line in enumerate(f, start=1):

                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                total += 1
                parts  = line.split()

                # Must have exactly 5 fields: class x y w h
                if len(parts) != 5:
                    print(f"BAD FORMAT    {path}:{i}  →  '{line}'")
                    bad += 1
                    continue

                cls_s, x_s, y_s, w_s, h_s = parts

                try:
                    cls = int(cls_s)
                    x   = float(x_s)
                    y   = float(y_s)
                    w   = float(w_s)
                    h   = float(h_s)
                except ValueError:
                    print(f"INVALID VALUE {path}:{i}  →  '{line}'")
                    bad += 1
                    continue

                if cls not in VALID_CLASSES:
                    print(f"BAD CLASS {cls} {path}:{i}")
                    bad += 1

                if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and
                        0.0 < w <= 1.0 and 0.0 < h <= 1.0):
                    print(f"OUT OF RANGE  {path}:{i}  →  x={x} y={y} w={w} h={h}")
                    bad += 1

print(f"\n{'='*40}")
print(f"Checked  : {total} labels")
print(f"Errors   : {bad}")
print(f"Status   : {'✅ All good!' if bad == 0 else '❌ Fix the errors above'}")