from pathlib import Path
import shutil
import random

RAW_DIR = Path("aihub_raw")
OUT_DIR = Path("aihub_dataset")

random.seed(42)

# --------------------------------------------------
# 폴더 준비
# --------------------------------------------------

for split in ["train", "val"]:
    (OUT_DIR / "images" / split).mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "disp16" / split).mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "confidence" / split).mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 파일 찾기
# --------------------------------------------------

left_files = list(RAW_DIR.rglob("*_left.png"))

samples = []

for left_path in left_files:

    prefix = left_path.name.replace("_left.png", "")

    parent = left_path.parent

    disp16_path = parent / f"{prefix}_disp16.png"
    confidence_path = parent / f"{prefix}_confidence.png"

    if not disp16_path.exists():
        print(f"[SKIP] disp16 없음: {prefix}")
        continue

    if not confidence_path.exists():
        print(f"[SKIP] confidence 없음: {prefix}")
        continue

    samples.append(
        {
            "name": prefix,
            "image": left_path,
            "disp16": disp16_path,
            "confidence": confidence_path
        }
    )

print("=" * 60)
print(f"완전한 학습 세트 수: {len(samples)}")
print("=" * 60)

# --------------------------------------------------
# train / val 분할
# 샘플이 6개라 5개 train + 1개 val
# --------------------------------------------------

random.shuffle(samples)

val_count = max(1, int(len(samples) * 0.2))

val_samples = samples[:val_count]
train_samples = samples[val_count:]

# --------------------------------------------------
# 복사
# --------------------------------------------------

def copy_samples(items, split):

    for sample in items:

        name = sample["name"]

        shutil.copy2(
            sample["image"],
            OUT_DIR / "images" / split / f"{name}.png"
        )

        shutil.copy2(
            sample["disp16"],
            OUT_DIR / "disp16" / split / f"{name}.png"
        )

        shutil.copy2(
            sample["confidence"],
            OUT_DIR / "confidence" / split / f"{name}.png"
        )

        print(f"[{split}] {name}")

copy_samples(train_samples, "train")
copy_samples(val_samples, "val")

print()
print("=" * 60)
print("AI Hub 데이터 정리 완료")
print(f"train: {len(train_samples)}")
print(f"val  : {len(val_samples)}")
print(f"저장 위치: {OUT_DIR.resolve()}")
print("=" * 60)