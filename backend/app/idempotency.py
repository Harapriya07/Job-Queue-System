
import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from app.database import SessionLocal
from app.models import TaskExecution

LEASE_SECONDS = 60


def calculate_payload_hash(task: str, payload: dict) -> str:
    serialized = json.dumps(
        {"task": task, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def claim_execution(
    idempotency_key: str,
    task: str,
    payload: dict,
    worker_id: str
):
    if not idempotency_key or not idempotency_key.strip():
        raise ValueError("Idempotency key cannot be empty")
    if len(idempotency_key) > 255:
        raise ValueError("Idempotency key cannot exceed 255 characters")
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dictionary")
    if not worker_id or not worker_id.strip():
        raise ValueError("Worker ID cannot be empty")
    if len(worker_id) > 100:
        raise ValueError("Worker ID cannot exceed 100 characters")

    payload_hash = calculate_payload_hash(task, payload)
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        statement = (
            insert(TaskExecution)
            .values(
                idempotency_key=idempotency_key,
                task=task,
                payload_hash=payload_hash,
                status="IN_PROGRESS",
                lease_owner=worker_id,
                lease_expires_at=now + timedelta(seconds=LEASE_SECONDS)
            )
            .on_conflict_do_nothing(
                index_elements=["idempotency_key"]
            )
            .returning(TaskExecution.id)
        )

        inserted_id = db.execute(statement).scalar_one_or_none()

        if inserted_id is not None:
            db.commit()
            return {
                "status": "NEW",
                "execution_id": inserted_id,
                "result": None
            }

        existing = db.execute(
            select(TaskExecution)
            .where(TaskExecution.idempotency_key == idempotency_key)
            .with_for_update()
        ).scalar_one()

        execution_id = existing.id

        if existing.task != task or existing.payload_hash != payload_hash:
            raise ValueError(
                "Idempotency key already used with a different task or payload"
            )

        if existing.status == "COMPLETED":
            result = existing.result
            db.commit()
            return {
                "status": "COMPLETED",
                "execution_id": execution_id,
                "result": result
            }

        lease_active = (
            existing.status == "IN_PROGRESS"
            and existing.lease_expires_at is not None
            and existing.lease_expires_at > now
        )

        if lease_active:
            db.commit()
            return {
                "status": "IN_PROGRESS",
                "execution_id": execution_id,
                "result": None
            }

        # Reclaim expired or previously failed executions.
        existing.status = "IN_PROGRESS"
        existing.lease_owner = worker_id
        existing.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
        existing.error_message = None
        existing.completed_at = None

        db.commit()

        return {
            "status": "CLAIMED",
            "execution_id": execution_id,
            "result": None
        }

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def renew_execution(
    idempotency_key: str,
    worker_id: str
) -> bool:
    """Extend an active execution lease owned by this worker."""
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        updated = db.execute(
            update(TaskExecution)
            .where(
                TaskExecution.idempotency_key == idempotency_key,
                TaskExecution.lease_owner == worker_id,
                TaskExecution.status == "IN_PROGRESS",
                TaskExecution.lease_expires_at > now
            )
            .values(
                lease_expires_at=now + timedelta(seconds=LEASE_SECONDS),
                updated_at=now
            )
        )

        db.commit()
        return updated.rowcount == 1

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()



def complete_execution(
    idempotency_key: str,
    worker_id: str,
    result: dict
) -> bool:
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        updated = db.execute(
            update(TaskExecution)
            .where(
                TaskExecution.idempotency_key == idempotency_key,
                TaskExecution.lease_owner == worker_id,
                TaskExecution.status == "IN_PROGRESS",
                TaskExecution.lease_expires_at > now
            )
            .values(
                status="COMPLETED",
                result=result,
                error_message=None,
                completed_at=now,
                updated_at=now,
                lease_owner=None,
                lease_expires_at=None
            )
        )

        db.commit()
        return updated.rowcount == 1

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()



def fail_execution(
    idempotency_key: str,
    worker_id: str,
    error_message: str
) -> bool:
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        updated = db.execute(
            update(TaskExecution)
            .where(
                TaskExecution.idempotency_key == idempotency_key,
                TaskExecution.lease_owner == worker_id,
                TaskExecution.status == "IN_PROGRESS",
                TaskExecution.lease_expires_at > now
            )
            .values(
                status="FAILED",
                error_message=error_message,
                updated_at=now,
                lease_owner=None,
                lease_expires_at=None
            )
        )

        db.commit()
        return updated.rowcount == 1

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Backward-compatible interface for the existing tests.
def register_execution(
    idempotency_key: str,
    task: str,
    payload: dict
):
    return claim_execution(
        idempotency_key=idempotency_key,
        task=task,
        payload=payload,
        worker_id="legacy-register"
    )
