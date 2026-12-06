
from app.database import SessionLocal
from app.models import Job
from app.queue import enqueue_job, HIGH_QUEUE
from app.worker import process_job, WORKER_ID
from app.redis_client import redis_client

db = SessionLocal()
job_id = None

try:
    job = Job(
        task="test_task",
        status="QUEUED",
        priority="HIGH",
        retry_count=0,
        max_retries=3
    )

    db.add(job)
    db.commit()
    db.refresh(job)
    job_id = job.id

    print("Created job:", job_id)

    enqueue_job(job_id, "HIGH")
    print("Job enqueued")

finally:
    db.close()

try:
    process_job(job_id)

    db = SessionLocal()
    completed_job = db.get(Job, job_id)

    print("Final status:", completed_job.status)
    print("Worker ID:", completed_job.worker_id)
    print("Completed at:", completed_job.completed_at)

    assert completed_job.status == "COMPLETED"
    assert completed_job.worker_id is None
    assert completed_job.completed_at is not None

    print("JOB EXECUTION TEST PASSED")

finally:
    if job_id is not None:
        redis_client.lrem(HIGH_QUEUE, 0, str(job_id))
    db.close()