
from app.database import SessionLocal
from app.models import Job
from app.worker import process_job
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE


def test_task_result_is_persisted():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="add_numbers",
            payload={"a": 10, "b": 20},
            status="QUEUED",
            priority="HIGH",
            retry_count=0,
            max_retries=3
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
        completed_job = db.get(Job, job_id)

        assert completed_job.status == "COMPLETED"
        assert completed_job.result == {
            "operation": "addition",
            "a": 10,
            "b": 20,
            "sum": 30
        }
        assert completed_job.worker_id is None
        assert completed_job.completed_at is not None

        print("TASK RESULT PERSISTENCE TEST PASSED")

    finally:
        if job_id is not None:
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

            db = SessionLocal()
            try:
                db.query(Job).filter(Job.id == job_id).delete()
                db.commit()
            finally:
                db.close()
