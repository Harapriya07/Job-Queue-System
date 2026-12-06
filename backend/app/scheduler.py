
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Job
from app.outbox_service import add_enqueue_event

logger = logging.getLogger(__name__)


def release_scheduled_jobs(batch_size: int = 100) -> int:
    db = SessionLocal()
    released = 0

    try:
        jobs = db.execute(
            select(Job)
            .where(
                Job.status == "QUEUED",
                Job.scheduled_at.is_not(None),
                Job.scheduled_at <= datetime.now(timezone.utc)
            )
            .order_by(Job.scheduled_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        ).scalars().all()

        for job in jobs:
            add_enqueue_event(db, job)
            job.scheduled_at = None
            released += 1

        db.commit()
        return released

    except Exception:
        db.rollback()
        logger.exception("Scheduled job release failed")
        raise

    finally:
        db.close()


def run_scheduler():
    logger.info("Scheduler started.")

    while True:
        try:
            released = release_scheduled_jobs()
            if released:
                logger.info("Released %s scheduled jobs", released)
        except Exception:
            logger.exception("Scheduler loop failed")

        time.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_scheduler()
