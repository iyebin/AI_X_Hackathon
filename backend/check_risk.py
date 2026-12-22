from database import SessionLocal
from models import RiskStatusHistory


def main():
    db = SessionLocal()

    try:
        records = (
            db.query(RiskStatusHistory)
            .order_by(
                RiskStatusHistory.created_at.desc(),
                RiskStatusHistory.id.desc(),
            )
            .limit(10)
            .all()
        )

        print(f"조회된 위험도 기록 수: {len(records)}")

        for record in records:
            print(
                {
                    "id": record.id,
                    "subject_id": record.subject_id,
                    "risk_level": record.risk_level,
                    "risk_score": record.risk_score,
                    "lmtad_score": record.lmtad_score,
                    "weather_score": record.weather_score,
                    "air_score": record.air_score,
                    "created_at": record.created_at,
                }
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()