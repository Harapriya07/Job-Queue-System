import pytest
import uuid
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE
from app.recovery import recover_stuck_jobs
from app.outbox import publish_pending_events


def test_worker_recovery():
    db = SessionLocal()
    job_id = None
    worker_id = f"recovery-test-{uuid.uuid4()}"
    heartbeat_key = f"worker:{worker_id}:heartbeat"

    try:
        job = Job(
            task="recovery_test",
            status="RUNNING",
            priority="HIGH",
            retry_count=0,
            max_retries=3,
            worker_id=worker_id
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

        redis_client.delete(heartbeat_key)

        print("Created abandoned job:", job_id)

        recovered = recover_stuck_jobs()
        print("Recovered jobs:", recovered)

        publish_pending_events()

        db.expire_all()
        recovered_job = db.get(Job, job_id)

        assert recovered_job.status == "QUEUED"
        assert recovered_job.worker_id is None

        queued = redis_client.lrange(HIGH_QUEUE, 0, -1)
        assert str(job_id) in [str(value) for value in queued]

        print("WORKER RECOVERY TEST PASSED")

    finally:
        if job_id is not None:
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

            db.query(QueueOutbox).filter(
                QueueOutbox.job_id == job_id
            ).delete()

            db.query(Job).filter(Job.id == job_id).delete()
            db.commit()

        redis_client.delete(heartbeat_key)
        db.close()
def test_worker_recovery_skips_active_worker():
    db = SessionLocal()
    job_id = None
    worker_id = f"active-worker-{uuid.uuid4()}"
    heartbeat_key = f"worker:{worker_id}:heartbeat"

    try:
        job = Job(
            task="recovery_active_test",
            status="RUNNING",
            priority="HIGH",
            retry_count=0,
            max_retries=3,
            worker_id=worker_id
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

        redis_client.set(heartbeat_key, "alive", ex=60)

        recover_stuck_jobs()

        db.expire_all()
        recovered_job = db.get(Job, job_id)

        assert recovered_job.status == "RUNNING"
        assert recovered_job.worker_id == worker_id

    finally:
        if job_id is not None:
            db.query(QueueOutbox).filter(
                QueueOutbox.job_id == job_id
            ).delete()
            db.query(Job).filter(Job.id == job_id).delete()
            db.commit()

        redis_client.delete(heartbeat_key)
        db.close()

def test_worker_recovery_recovers_missing_worker_id():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="recovery_missing_worker_test",
            status="RUNNING",
            priority="HIGH",
            retry_count=0,
            max_retries=3,
            worker_id=None
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

        recovered = recover_stuck_jobs()
        assert recovered >=1

        db.expire_all()
        recovered_job = db.get(Job, job_id)

        assert recovered_job.status == "QUEUED"
        assert recovered_job.worker_id is None

    finally:
        if job_id is not None:
            db.query(QueueOutbox).filter(
                QueueOutbox.job_id == job_id
            ).delete()
            db.query(Job).filter(Job.id == job_id).delete()
            db.commit()

        db.close()
def test_worker_recovery_checks_jobs_beyond_first_batch():
    db = SessionLocal()
    job_ids = []
    worker_ids = []
    heartbeat_keys = []

    try:
        # Create two active jobs with lower IDs.
        for _ in range(2):
            worker_id = f"batch-active-{uuid.uuid4()}"
            heartbeat_key = f"worker:{worker_id}:heartbeat"

            job = Job(
                task="batch_active_test",
                status="RUNNING",
                priority="HIGH",
                retry_count=0,
                max_retries=3,
                worker_id=worker_id
            )

            db.add(job)
            db.flush()

            job_ids.append(job.id)
            heartbeat_keys.append(heartbeat_key)

            redis_client.set(heartbeat_key, "alive", ex=60)

        # Create an orphaned job after the active jobs.
        orphan = Job(
            task="batch_orphan_test",
            status="RUNNING",
            priority="HIGH",
            retry_count=0,
            max_retries=3,
            worker_id=None
        )

        db.add(orphan)
        db.commit()
        db.refresh(orphan)
        job_ids.append(orphan.id)

        recovered = recover_stuck_jobs(batch_size=2)

        db.expire_all()
        recovered_orphan = db.get(Job, orphan.id)

        assert recovered == 1
        assert recovered_orphan.status == "QUEUED"

    finally:
        for key in heartbeat_keys:
            redis_client.delete(key)

        for job_id in job_ids:
            db.query(QueueOutbox).filter(
                QueueOutbox.job_id == job_id
            ).delete()
            db.query(Job).filter(Job.id == job_id).delete()

        db.commit()
        db.close()
def test_worker_recovery_rejects_invalid_batch_size():
    with pytest.raises(ValueError, match="batch_size must be greater than zero"):
        recover_stuck_jobs(batch_size=0)

    with pytest.raises(ValueError, match="batch_size must be greater than zero"):
        recover_stuck_jobs(batch_size=-1)
