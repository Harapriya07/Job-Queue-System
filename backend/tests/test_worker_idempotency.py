
import uuid
from app.database import SessionLocal
from app.models import Job, QueueOutbox, TaskExecution
from app.idempotency import claim_execution, complete_execution
from app.worker import process_job
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE


def test_worker_uses_cached_execution_result(monkeypatch):
    key = f"cached-{uuid.uuid4()}"
    job_id = None
    execution_id = None

    try:
        db = SessionLocal()
        try:
            job = Job(
                task="echo",
                payload={"data": "original"},
                priority="HIGH",
                status="QUEUED",
                idempotency_key=key
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            job_id = job.id
        finally:
            db.close()

        registered = claim_execution(
            key,
            "echo",
            {"data": "original"},
            "previous-worker"
        )

        execution_id = registered["execution_id"]
        assert registered["status"] == "NEW"

        assert complete_execution(
            key,
            "previous-worker",
            {"status": "completed", "data": "cached-result"}
        ) is True

        def unexpected_execution(task, payload=None):
            raise AssertionError(
                "Task executed again instead of using cache"
            )

        monkeypatch.setattr(
            "app.worker.execute_task",
            unexpected_execution
        )

        process_job(job_id)

        db = SessionLocal()
        try:
            completed_job = db.get(Job, job_id)

            assert completed_job.status == "COMPLETED"
            assert completed_job.result == {
                "status": "completed",
                "data": "cached-result"
            }
        finally:
            db.close()

    finally:
        if job_id is not None:
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

        db = SessionLocal()
        try:
            if execution_id is not None:
                db.query(TaskExecution).filter(
                    TaskExecution.id == execution_id
                ).delete()

            if job_id is not None:
                db.query(QueueOutbox).filter(
                    QueueOutbox.job_id == job_id
                ).delete()

                db.query(Job).filter(
                    Job.id == job_id
                ).delete()

            db.commit()
        finally:
            db.close()
