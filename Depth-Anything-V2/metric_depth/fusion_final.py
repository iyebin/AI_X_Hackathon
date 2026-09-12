import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from depth_anything_v2.dpt import DepthAnythingV2


# =========================================================
# 경로 설정
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

IMAGE_PATH = Path("test_input/sidewalk.jpg")

DEPTH_CHECKPOINT = Path(
    "runs_aihub/depth_anything_v2_aihub_vits.pth"
)

YOLO_CHECKPOINT = (
    PROJECT_ROOT
    / "yolo-finetuning"
    / "runs"
    / "detect"
    / "runs"
    / "sidewalk_yolo_10epoch"
    / "weights"
    / "best.pt"
)

OUTPUT_DIR = Path("fusion_output")
OUTPUT_DIR.mkdir(exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "sidewalk_fusion.jpg"


# =========================================================
# Device
# =========================================================

DEVICE = (
    "cuda"
    if torch.cuda.is_available()
    else "mps"
    if hasattr(torch.backends, "mps")
    and torch.backends.mps.is_available()
    else "cpu"
)

print("Device:", DEVICE)


# =========================================================
# YOLO 모델
# =========================================================

print("YOLO loading...")

if not YOLO_CHECKPOINT.exists():
    raise FileNotFoundError(
        f"YOLO checkpoint 없음:\n{YOLO_CHECKPOINT}"
    )

yolo_model = YOLO(str(YOLO_CHECKPOINT))


# =========================================================
# Depth Anything V2 모델
# =========================================================

print("Depth model loading...")

model_configs = {
    "vits": {
        "encoder": "vits",
        "features": 64,
        "out_channels": [48, 96, 192, 384],
    }
}

depth_model = DepthAnythingV2(
    **{
        **model_configs["vits"],
        "max_depth": 80.0,
    }
)

depth_state = torch.load(
    DEPTH_CHECKPOINT,
    map_location="cpu",
)

depth_model.load_state_dict(
    depth_state,
    strict=True,
)

depth_model = depth_model.to(DEVICE).eval()


# =========================================================
# 입력 이미지
# =========================================================

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(
        f"이미지 없음: {IMAGE_PATH}"
    )

height, width = image.shape[:2]

print("Image size:", width, "x", height)


# =========================================================
# Depth 추론
# =========================================================

print("Depth inference...")

with torch.no_grad():
    depth_map = depth_model.infer_image(
        image,
        input_size=518
    )

print(
    "Depth:",
    float(np.nanmin(depth_map)),
    "~",
    float(np.nanmax(depth_map)),
    "m"
)


# =========================================================
# YOLO 추론
# =========================================================

print("YOLO inference...")

results = yolo_model.predict(
    source=image,
    conf=0.25,
    verbose=False,
)

result = results[0]


# =========================================================
# 객체별 거리 계산
# =========================================================

output = image.copy()

boxes = result.boxes

if boxes is None or len(boxes) == 0:
    print("탐지된 객체 없음")

else:

    for box in boxes:

        xyxy = box.xyxy[0].cpu().numpy()

        x1, y1, x2, y2 = map(
            int,
            xyxy
        )

        confidence = float(
            box.conf[0].cpu()
        )

        class_id = int(
            box.cls[0].cpu()
        )

        class_name = result.names[
            class_id
        ]

        # 좌표 안전 처리
        x1 = max(0, min(x1, width - 1))
        x2 = max(0, min(x2, width))
        y1 = max(0, min(y1, height - 1))
        y2 = max(0, min(y2, height))

        if x2 <= x1 or y2 <= y1:
            continue

        # -------------------------------------------------
        # bbox 전체보다는 중앙 영역을 사용
        # 배경 픽셀이 섞이는 것을 조금 줄이기 위함
        # -------------------------------------------------

        box_w = x2 - x1
        box_h = y2 - y1

        margin_x = int(box_w * 0.20)
        margin_y = int(box_h * 0.20)

        cx1 = x1 + margin_x
        cx2 = x2 - margin_x
        cy1 = y1 + margin_y
        cy2 = y2 - margin_y

        if cx2 <= cx1 or cy2 <= cy1:
            cx1, cy1, cx2, cy2 = (
                x1, y1, x2, y2
            )

        depth_region = depth_map[
            cy1:cy2,
            cx1:cx2
        ]

        valid_depth = depth_region[
            np.isfinite(depth_region)
            & (depth_region > 0.1)
            & (depth_region <= 80.0)
        ]

        if valid_depth.size == 0:
            distance = None
        else:
            distance = float(
                np.median(valid_depth)
            )

        # -------------------------------------------------
        # 표시
        # -------------------------------------------------

        cv2.rectangle(
            output,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )

        if distance is None:
            label = (
                f"{class_name} "
                f"{confidence:.2f} | distance N/A"
            )
        else:
            label = (
                f"{class_name} "
                f"{confidence:.2f} | "
                f"{distance:.2f} m"
            )

        cv2.putText(
            output,
            label,
            (x1, max(30, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2,
            cv2.LINE_AA
        )

        print(label)


# =========================================================
# 결과 저장
# =========================================================

cv2.imwrite(
    str(OUTPUT_PATH),
    output
)

print()
print("=" * 60)
print("YOLO + Depth 통합 완료")
print("저장 위치:", OUTPUT_PATH.resolve())
print("=" * 60)