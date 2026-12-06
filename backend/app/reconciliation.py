
import logging

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.queue import (
    HIGH_QUEUE,
    MEDIUM_QUEUE,
    LOW_QUEUE,
    DELAYED_QUEUE,
)
from app.outbox_service import add_enqueue_event
from app.redis_client import redis_client

logger = logging.getLogger(__name__)

READY_QUEUES = [
    HIGH_QUEUE,
    MEDIUM_QUEUE,
    LOW_QUEUE,
]


def job_exists_in_redis(job: Job) -> bool:
    job_id = str(job.id)

    for queue_name in READY_QUEUES:
        if redis_client.lpos(queue_name, job_id) is not None:
            return True

    delayed_member = f"{job.id}:{job.priority.upper()}"

    return redis_client.zscore(
        DELAYED_QUEUE,
        delayed_member
    ) is not None


def reconcile_queued_jobs(
    batch_size: int = 100,
    job_id: int | None = None
) -> int:
    if batch_size < 1:
        raise ValueError("batch_size must be positive")

    db = SessionLocal()
    last_id = 0
    repaired_count = 0

    try:
        while True:
            conditions = [
                Job.id > last_id,
                Job.status == "QUEUED",
                Job.scheduled_at.is_(None)
            ]

            if job_id is not None:
                conditions.append(Job.id == job_id)

            jobs = db.execute(
                select(Job)
                .where(*conditions)
                .order_by(Job.id)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            ).scalars().all()

            if not jobs:
                break

            for job in jobs:
                last_id = job.id

                pending_event = db.execute(
                    select(QueueOutbox.id)
                    .where(
                        QueueOutbox.job_id == job.id,
                        QueueOutbox.published_at.is_(None)
                    )
                    .limit(1)
                ).first()

                if pending_event:
                    continue

                if job_exists_in_redis(job):
                    continue

                add_enqueue_event(db, job)
                repaired_count += 1

                logger.warning(
                    "Reconciliation queued missing job %s",
                    job.id
                )

            db.commit()

            if job_id is not None:
                break

        logger.info(
            "Reconciliation completed. Jobs repaired: %s",
            repaired_count
        )

        return repaired_count

    except Exception:
        db.rollback()
        logger.exception("Queued-job reconciliation failed")
        raise

    finally:
        db.close()
