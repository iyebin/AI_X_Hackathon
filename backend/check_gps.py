# backend/check_gps.py

from database import SessionLocal
from models import GPSRecord


def main():
    db = SessionLocal()

    try:
        records = (
<<<<<<< HEAD
            db.query(GPSRecord)
            .order_by(
                GPSRecord.measured_at.desc(),
                GPSRecord.id.desc(),
=======
            db.query(RiskStatusHistory)
            .order_by(
                RiskStatusHistory.created_at.desc(),
                RiskStatusHistory.id.desc(),
>>>>>>> c0a8ea2 (Backup local hackathon changes)
            )
            .limit(10)
            .all()
        )

<<<<<<< HEAD
        print(f"조회된 GPS 수: {len(records)}")
=======
        print(f"조회된 위험도 기록 수: {len(records)}")
>>>>>>> c0a8ea2 (Backup local hackathon changes)

        for record in records:
            print(
                {
                    "id": record.id,
                    "subject_id": record.subject_id,
<<<<<<< HEAD
                    "latitude": record.latitude,
                    "longitude": record.longitude,
                    "measured_at": record.measured_at,
                }
            )
=======
                    "risk_level": record.risk_level,
                    "risk_score": record.risk_score,
                    "lmtad_score": record.lmtad_score,
                    "weather_score": record.weather_score,
                    "air_score": record.air_score,
                    "created_at": record.created_at,
                }
            )

>>>>>>> c0a8ea2 (Backup local hackathon changes)
    finally:
        db.close()


if __name__ == "__main__":
<<<<<<< HEAD
    main()
=======
    main()
>>>>>>> c0a8ea2 (Backup local hackathon changes)
