import os

for root, dirs, files in os.walk("dataset"):
    for file in files:

        if not file.endswith(".txt"):
            continue

        path = os.path.join(root, file)

        cleaned = []

        with open(path, "r") as f:

            for line in f:

                line = line.strip()

                if not line:
                    continue

                # Ignore comments
                if line.startswith("#"):
                    continue

                parts = line.split()

                try:
                    cls = int(parts[0])
                except:
                    continue

                # Remove person class
                if cls == 2:
                    continue

                cleaned.append(line + "\n")

        with open(path, "w") as f:
            f.writelines(cleaned)

print("✅ All class-2 labels removed")