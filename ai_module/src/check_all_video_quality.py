
import pandas as pd
from pathlib import Path

BASE_DIR = (
    Path(__file__).resolve().parents[1]
    / "outputs"
    / "rope"
    / "processed"
)

print("\nROPE VIDEO QUALITY SUMMARY")
print("=" * 90)

for folder in sorted(BASE_DIR.iterdir()):

    if not folder.is_dir():
        continue

    file_path = folder / "movement_features.csv"

    if not file_path.exists():
        continue

    df = pd.read_csv(file_path)

    speed = df["mean_joint_movement_speed"].dropna()

    print(f"\nVIDEO: {folder.name}")
    print("-" * 60)

    print("Total detected frames:", len(df))
    print("Missing movement speed:", df["mean_joint_movement_speed"].isna().sum())

    if len(speed) > 0:
        print("Mean movement speed:", round(speed.mean(), 2))
        print("Maximum movement speed:", round(speed.max(), 2))
        print("Frames above 500:", int((speed > 500).sum()))
        print("Frames above 1000:", int((speed > 1000).sum()))

print("\nQUALITY SUMMARY COMPLETED!")
