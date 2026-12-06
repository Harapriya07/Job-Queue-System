
import time

from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.worker import process_job, DLQ
from app.redis_client import redis_client
from app.queue import (
    HIGH_QUEUE,
    DELAYED_QUEUE,
    promote_due_retries
)
from app.outbox import publish_pending_events


def test_worker_retries_and_dlq():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="fail",
            status="QUEUED",
            priority="HIGH",
            retry_count=0,
            max_retries=2
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

    finally:
        db.close()

    try:
        # Attempt 1: first retry.
        process_job(job_id)
        publish_pending_events()

        db = SessionLocal()
        job = db.get(Job, job_id)
        assert job.status == "QUEUED"
        assert job.retry_count == 1
        db.close()

        time.sleep(1.2)
        promote_due_retries()
        redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

        # Attempt 2: second retry.
        process_job(job_id)
        publish_pending_events()

        db = SessionLocal()
        job = db.get(Job, job_id)
        assert job.status == "QUEUED"
        assert job.retry_count == 2
        db.close()

        time.sleep(2.2)
        promote_due_retries()
        redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

        # Attempt 3: retries exhausted.
        process_job(job_id)
        publish_pending_events()

        db = SessionLocal()
        job = db.get(Job, job_id)

        assert job.status == "FAILED"
        assert job.retry_count == 3
        db.close()

        dlq_jobs = redis_client.lrange(DLQ, 0, -1)
        assert str(job_id) in [str(value) for value in dlq_jobs]

        print("RETRY AND DLQ TEST PASSED")

    finally:
        if job_id is not None:
            redis_client.zrem(DELAYED_QUEUE, f"{job_id}:HIGH")
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))
            redis_client.lrem(DLQ, 0, str(job_id))

            db = SessionLocal()
            try:
                db.query(QueueOutbox).filter(
                    QueueOutbox.job_id == job_id
                ).delete()

                db.query(Job).filter(Job.id == job_id).delete()
                db.commit()
            finally:
                db.close()
