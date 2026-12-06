
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.worker import process_job
from app.queue import HIGH_QUEUE, DELAYED_QUEUE
from app.redis_client import redis_client


def test_unknown_task_follows_failure_policy():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="unregistered_task",
            payload={},
            status="QUEUED",
            priority="HIGH",
            retry_count=0,
            max_retries=0
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

    finally:
        db.close()

    try:
        process_job(job_id)

        db = SessionLocal()
        job = db.get(Job, job_id)

        assert job.status == "FAILED"
        assert job.retry_count == 1
        assert "Unknown task" in job.error_message

        db.close()

        print("UNKNOWN TASK FAILURE TEST PASSED")

    finally:
        if job_id is not None:
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))
            redis_client.zrem(DELAYED_QUEUE, f"{job_id}:HIGH")

            db = SessionLocal()
            try:
                db.query(QueueOutbox).filter(
                    QueueOutbox.job_id == job_id
                ).delete()
                db.query(Job).filter(
                    Job.id == job_id
                ).delete()
                db.commit()
            finally:
                db.close()
