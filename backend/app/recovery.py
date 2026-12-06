
import logging

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Job
from app.redis_client import redis_client
from app.outbox_service import add_enqueue_event

logger = logging.getLogger(__name__)


def recover_stuck_jobs(batch_size: int = 100) -> int:
    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")

    db = SessionLocal()
    recovered_count = 0
    last_seen_id = 0

    try:
        while True:
            jobs = db.execute(
                select(Job)
                .where(
                    Job.status == "RUNNING",
                    Job.id > last_seen_id
                )
                .order_by(Job.id)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            ).scalars().all()

            if not jobs:
                break

            last_seen_id = jobs[-1].id

            for job in jobs:
                if job.worker_id:
                    heartbeat_key = f"worker:{job.worker_id}:heartbeat"

                    if redis_client.exists(heartbeat_key):
                        continue

                    logger.warning(
                        "Worker %s unavailable. Recovering job %s",
                        job.worker_id,
                        job.id
                    )
                else:
                    logger.warning(
                        "Recovering orphaned RUNNING job %s: missing worker ID",
                        job.id
                    )

                job.status = "QUEUED"
                job.worker_id = None

                add_enqueue_event(db, job)
                recovered_count += 1

            db.commit()

        logger.info(
            "Recovery completed. Total recovered: %s",
            recovered_count
        )

        return recovered_count

    except Exception:
        db.rollback()
        logger.exception("Job recovery failed")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Recovered:", recover_stuck_jobs())
