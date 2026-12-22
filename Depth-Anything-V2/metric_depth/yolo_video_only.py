from pathlib import Path
from collections import Counter

import cv2
from ultralytics import YOLO


# =========================================================
# 경로
# =========================================================

VIDEO_PATH = Path("테스트영상.mp4")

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

OUTPUT_PATH = OUTPUT_DIR / "walking_result_yolo_only.mp4"


# =========================================================
# YOLO 로드
# =========================================================

print("YOLO loading...")

if not YOLO_CHECKPOINT.exists():
    raise FileNotFoundError(
        f"YOLO 모델을 찾을 수 없음:\n{YOLO_CHECKPOINT}"
    )

model = YOLO(str(YOLO_CHECKPOINT))

print("YOLO loaded!")


# =========================================================
# 영상 열기
# =========================================================

cap = cv2.VideoCapture(str(VIDEO_PATH))

if not cap.isOpened():
    raise RuntimeError(f"영상 열기 실패: {VIDEO_PATH}")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))


# =========================================================
# 결과 영상
# =========================================================

fourcc = cv2.VideoWriter_fourcc(*"mp4v")

writer = cv2.VideoWriter(
    str(OUTPUT_PATH),
    fourcc,
    fps,
    (width, height)
)

if not writer.isOpened():
    raise RuntimeError("결과 영상 생성 실패")


print()
print("YOLO ONLY 영상 분석 시작!")


# =========================================================
# 프레임 분석
# =========================================================

frame_index = 0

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

    # YOLO 객체 탐지만 실행
    results = model.predict(
        source=frame,
        conf=0.25,
        verbose=False
    )

    result = results[0]

    output = frame.copy()

    class_counter = Counter()

    boxes = result.boxes

    if boxes is not None:

        for box in boxes:

            x1, y1, x2, y2 = map(
                int,
                box.xyxy[0].cpu().numpy()
            )

            class_id = int(
                box.cls[0].cpu()
            )

            class_name = result.names[class_id]

            confidence = float(
                box.conf[0].cpu()
            )

            class_counter[class_name] += 1


            # Bounding Box
            cv2.rectangle(
                output,
                (x1, y1),
                (x2, y2),
                (0, 255, 0),
                2
            )


            # YOLO ONLY이므로
            # 거리 / Track ID 없음
            label = (
                f"{class_name} "
                f"{confidence:.2f}"
            )

            cv2.putText(
                output,
                label,
                (x1, max(18, y1 - 7)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (0, 255, 0),
                1,
                cv2.LINE_AA
            )


    # =====================================================
    # 좌측 상단 요약
    # =====================================================

    total_objects = sum(class_counter.values())

    summary_lines = [
        "YOLO ONLY",
        f"Objects: {total_objects}"
    ]

    for class_name, count in class_counter.most_common():

        summary_lines.append(
            f"{class_name}: {count}"
        )


    panel_x = 10
    panel_y = 10
    panel_width = 185
    line_height = 21

    panel_height = (
        14
        + line_height * len(summary_lines)
    )


    overlay = output.copy()

    cv2.rectangle(
        overlay,
        (panel_x, panel_y),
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


    for i, text in enumerate(summary_lines):

        y = panel_y + 21 + i * line_height

        cv2.putText(
            output,
            text,
            (panel_x + 9, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )


    writer.write(output)


# =========================================================
# 종료
# =========================================================

cap.release()
writer.release()


print()
print()
print("=" * 60)
print("YOLO ONLY 영상 분석 완료!")
print("결과 영상:")
print(OUTPUT_PATH.resolve())
print("=" * 60)