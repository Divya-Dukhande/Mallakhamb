
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

VIDEO_FOLDER = (
    PROJECT_ROOT
    / "ai_module"
    / "outputs"
    / "rope"
    / "processed"
    / "M03_jump_and_catch"
)

files = [
    "pose_landmarks.csv",
    "posture_analysis.csv",
    "movement_features.csv"
]

for filename in files:

    print("\n" + "=" * 60)
    print(filename)
    print("=" * 60)

    file_path = VIDEO_FOLDER / filename

    df = pd.read_csv(file_path)

    print("Shape:", df.shape)
    print("\nColumns:")
    print(df.columns.tolist())

    print("\nMissing values:")
    print(df.isna().sum().to_string())

print("\nM03 DATA VERIFICATION COMPLETED!")

