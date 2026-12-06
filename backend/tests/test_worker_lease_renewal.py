
import time
import uuid

import app.worker as worker

from app.database import SessionLocal
from app.idempotency import claim_execution
from app.models import TaskExecution


def test_worker_renews_lease_during_long_task(monkeypatch):
    key = f"worker-renew-{uuid.uuid4()}"
    worker_id = "renewal-integration-worker"

    try:
        claim_execution(
            key,
            "echo",
            {"message": "long task"},
            worker_id
        )

        db = SessionLocal()
        try:
            execution = db.query(TaskExecution).filter_by(
                idempotency_key=key
            ).one()
            original_expiry = execution.lease_expires_at
        finally:
            db.close()

        monkeypatch.setattr(
            worker,
            "LEASE_RENEW_INTERVAL",
            0.03
        )

        def slow_task(task, payload=None):
            time.sleep(0.15)
            return {"status": "completed"}

        monkeypatch.setattr(worker, "execute_task", slow_task)

        result, lease_lost = worker.execute_task_with_lease_renewal(
            task="echo",
            payload={"message": "long task"},
            idempotency_key=key,
            worker_id=worker_id
        )

        assert result == {"status": "completed"}
        assert lease_lost is False

        db = SessionLocal()
        try:
            execution = db.query(TaskExecution).filter_by(
                idempotency_key=key
            ).one()

            assert execution.lease_expires_at > original_expiry
        finally:
            db.close()

    finally:
        db = SessionLocal()
        try:
            db.query(TaskExecution).filter_by(
                idempotency_key=key
            ).delete()
            db.commit()
        finally:
            db.close()
