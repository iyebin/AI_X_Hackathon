from pyproj import Transformer


GRID_SIZE_M = 25

# LMTAD 학습 데이터 생성 당시 사용한 기준 좌표
TRAIN_X_MIN = 922715.6460828016
TRAIN_Y_MIN = 1930202.4520962609


transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:5179",
    always_xy=True,
)


def gps_to_grid_token(
    latitude: float,
    longitude: float,
) -> str:
    x, y = transformer.transform(
        longitude,
        latitude,
    )

    x_d = int(
        (x - TRAIN_X_MIN) // GRID_SIZE_M
    ) + 1

    y_d = int(
        (y - TRAIN_Y_MIN) // GRID_SIZE_M
    ) + 1

    # 학습 코드 core_runner.py와 동일한 토큰 계산식
    token = x_d + y_d

    # vocab JSON의 키가 문자열이므로 문자열로 반환
    return str(token)


def records_to_gps_tokens(
    records,
    maximum_tokens: int,
) -> list[str]:
    records = sorted(
        records,
        key=lambda row: row.measured_at,
    )

    tokens: list[str] = []

    for record in records:
        token = gps_to_grid_token(
            latitude=record.latitude,
            longitude=record.longitude,
        )

        # 연속된 동일 위치는 한 번만 입력
        if not tokens or tokens[-1] != token:
            tokens.append(token)

    return tokens[-maximum_tokens:]