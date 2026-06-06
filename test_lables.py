from pathlib import Path

folders = [
    "dataset/train/labels",
    "dataset/test/labels"
]

total_removed = 0

for folder in folders:

    for txt_file in Path(folder).glob("*.txt"):

        with open(txt_file, "r") as f:
            lines = f.readlines()

        new_lines = []

        for line in lines:

            cls = line.split()[0]

            if cls == "2":
                total_removed += 1
                continue

            new_lines.append(line)

        with open(txt_file, "w") as f:
            f.writelines(new_lines)

print(f"Removed {total_removed} person labels.")