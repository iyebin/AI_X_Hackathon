from pathlib import Path
from collections import Counter

import cv2
import numpy as np
import torch

from ultralytics import YOLO
from depth_anything_v2.dpt import DepthAnythingV2


# =========================================================
# 1. 경로 설정
# =========================================================

VIDEO_PATH = Path("테스트영상.mp4")

DEPTH_CHECKPOINT = Path(
    "runs_aihub/depth_anything_v2_aihub_vits.pth"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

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

OUTPUT_DIR = Path("fusion_video_output")
OUTPUT_DIR.mkdir(exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "walking_result_summary.mp4"


# =========================================================
# 2. Device
# =========================================================

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

print("Device:", DEVICE)


# =========================================================
# 3. YOLO 모델
# =========================================================

print("YOLO loading...")

if not YOLO_CHECKPOINT.exists():
    raise FileNotFoundError(
        f"YOLO 모델을 찾을 수 없음:\n{YOLO_CHECKPOINT}"
    )

yolo_model = YOLO(str(YOLO_CHECKPOINT))

print("YOLO loaded!")


# =========================================================
# 4. Depth Anything V2 모델
# =========================================================

print("Depth model loading...")

depth_model = DepthAnythingV2(
    encoder="vits",
    features=64,
    out_channels=[48, 96, 192, 384],
    max_depth=80.0,
)

if not DEPTH_CHECKPOINT.exists():
    raise FileNotFoundError(
        f"Depth 모델을 찾을 수 없음:\n{DEPTH_CHECKPOINT}"
    )

depth_state = torch.load(
    DEPTH_CHECKPOINT,
    map_location="cpu"
)

depth_model.load_state_dict(
    depth_state,
    strict=True
)

depth_model = depth_model.to(DEVICE).eval()

print("Depth model loaded!")


# =========================================================
# 5. 영상 열기
# =========================================================

cap = cv2.VideoCapture(str(VIDEO_PATH))

if not cap.isOpened():
    raise RuntimeError(
        f"영상을 열 수 없음: {VIDEO_PATH}"
    )

fps = cap.get(cv2.CAP_PROP_FPS)

width = int(
    cap.get(cv2.CAP_PROP_FRAME_WIDTH)
)

height = int(
    cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
)

frame_count = int(
    cap.get(cv2.CAP_PROP_FRAME_COUNT)
)

print()
print("Video information")
print("resolution:", width, "x", height)
print("fps:", fps)
print("frames:", frame_count)


# =========================================================
# 6. 결과 영상 저장 준비
# =========================================================

fourcc = cv2.VideoWriter_fourcc(*"mp4v")

writer = cv2.VideoWriter(
    str(OUTPUT_PATH),
    fourcc,
    fps,
    (width, height)
)

if not writer.isOpened():
    raise RuntimeError(
        "결과 영상 writer 생성 실패"
    )


# =========================================================
# 7. 영상 분석 시작
# =========================================================

frame_index = 0

print()
print("영상 분석 시작!")


while True:

    ret, frame = cap.read()

    if not ret:
        break

    frame_index += 1

    print(
        f"\rProcessing {frame_index}/{frame_count}",
        end="",
        flush=True
    )


    # =====================================================
    # Depth 추론
    # =====================================================

    with torch.no_grad():

        depth_map = depth_model.infer_image(
            frame,
            input_size=518
        )


    # =====================================================
    # YOLO + ByteTrack
    # =====================================================

    results = yolo_model.track(
        source=frame,
        tracker="bytetrack.yaml",
        persist=True,
        conf=0.25,
        verbose=False
    )

    result = results[0]

    output = frame.copy()

    boxes = result.boxes


    # =====================================================
    # 현재 프레임 객체 개수 저장
    # =====================================================

    class_counter = Counter()


    # =====================================================
    # 객체 처리
    # =====================================================

    if boxes is not None and len(boxes) > 0:

        for box in boxes:

            # -------------------------------------------------
            # Bounding Box
            # -------------------------------------------------

            x1, y1, x2, y2 = map(
                int,
                box.xyxy[0].cpu().numpy()
            )

            x1 = max(
                0,
                min(x1, width - 1)
            )

            x2 = max(
                0,
                min(x2, width)
            )

            y1 = max(
                0,
                min(y1, height - 1)
            )

            y2 = max(
                0,
                min(y2, height)
            )

            if x2 <= x1 or y2 <= y1:
                continue


            # -------------------------------------------------
            # 클래스
            # -------------------------------------------------

            class_id = int(
                box.cls[0].cpu()
            )

            class_name = result.names[
                class_id
            ]


            # 현재 프레임 클래스 개수 증가
            class_counter[class_name] += 1


            # -------------------------------------------------
            # Confidence
            # -------------------------------------------------

            confidence = float(
                box.conf[0].cpu()
            )


            # -------------------------------------------------
            # ByteTrack ID
            # -------------------------------------------------

            if box.id is not None:

                track_id = int(
                    box.id[0].cpu()
                )

            else:

                track_id = -1


            # -------------------------------------------------
            # Bounding Box 중앙 영역 계산
            # -------------------------------------------------

            box_width = x2 - x1
            box_height = y2 - y1

            margin_x = int(
                box_width * 0.20
            )

            margin_y = int(
                box_height * 0.20
            )

            cx1 = x1 + margin_x
            cx2 = x2 - margin_x

            cy1 = y1 + margin_y
            cy2 = y2 - margin_y


            if (
                cx2 <= cx1
                or cy2 <= cy1
            ):

                cx1 = x1
                cx2 = x2
                cy1 = y1
                cy2 = y2


            # -------------------------------------------------
            # Depth 영역 추출
            # -------------------------------------------------

            depth_region = depth_map[
                cy1:cy2,
                cx1:cx2
            ]

            valid_depth = depth_region[
                np.isfinite(depth_region)
                & (depth_region > 0.1)
                & (depth_region <= 80.0)
            ]


            # -------------------------------------------------
            # 거리 계산
            # -------------------------------------------------

            if valid_depth.size > 0:

                distance = float(
                    np.median(valid_depth)
                )

                distance_text = (
                    f"{distance:.2f}m"
                )

            else:

                distance = None
                distance_text = "N/A"


            # -------------------------------------------------
            # Bounding Box 그리기
            # -------------------------------------------------

            cv2.rectangle(
                output,
                (x1, y1),
                (x2, y2),
                (0, 255, 0),
                2
            )


            # -------------------------------------------------
            # 객체 Label
            # -------------------------------------------------

            label = (
                f"ID:{track_id} "
                f"{class_name} "
                f"{confidence:.2f} "
                f"| {distance_text}"
            )


            cv2.putText(
                output,
                label,
                (
                    x1,
                    max(
                        18,
                        y1 - 7
                    )
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (0, 255, 0),
                1,
                cv2.LINE_AA
            )


    # =====================================================
    # 좌측 상단 요약 패널
    # =====================================================

    total_objects = sum(
        class_counter.values()
    )


    summary_lines = [
        f"Objects: {total_objects}"
    ]


    for (
        class_name,
        count
    ) in class_counter.most_common():

        summary_lines.append(
            f"{class_name}: {count}"
        )


    # -----------------------------------------------------
    # 패널 위치 / 크기
    # -----------------------------------------------------

    panel_x = 10
    panel_y = 10

    panel_width = 185

    line_height = 21

    panel_height = (
        14
        + line_height
        * len(summary_lines)
    )


    # -----------------------------------------------------
    # 반투명 검은 배경
    # -----------------------------------------------------

    overlay = output.copy()

    cv2.rectangle(
        overlay,
        (
            panel_x,
            panel_y
        ),
        (
            panel_x + panel_width,
            panel_y + panel_height
        ),
        (0, 0, 0),
        -1
    )


    output = cv2.addWeighted(
        overlay,
        0.60,
        output,
        0.40,
        0
    )


    # -----------------------------------------------------
    # 요약 글씨
    # -----------------------------------------------------

    for i, text in enumerate(
        summary_lines
    ):

        text_y = (
            panel_y
            + 21
            + i * line_height
        )

        cv2.putText(
            output,
            text,
            (
                panel_x + 9,
                text_y
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )


    # =====================================================
    # 결과 프레임 저장
    # =====================================================

    writer.write(output)


# =========================================================
# 8. 종료
# =========================================================

cap.release()
writer.release()


print()
print()
print("=" * 60)

print(
    "YOLO + Depth + ByteTrack "
    "+ 객체 요약 영상 분석 완료!"
)

print("결과 영상:")

print(
    OUTPUT_PATH.resolve()
)

print("=" * 60)