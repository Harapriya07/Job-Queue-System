from app.idempotency import (
    claim_execution,
    complete_execution,
    fail_execution,
    renew_execution
)
import uuid
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.idempotency import (
    claim_execution,
    complete_execution,
    fail_execution
)
from app.models import TaskExecution


def test_execution_lease_blocks_another_worker():
    key = f"lease-{uuid.uuid4()}"

    first = claim_execution(key, "echo", {"data": "hello"}, "worker-A")
    second = claim_execution(key, "echo", {"data": "hello"}, "worker-B")

    assert first["status"] == "NEW"
    assert second["status"] == "IN_PROGRESS"


def test_only_lease_owner_can_complete_execution():
    key = f"owner-{uuid.uuid4()}"

    claim_execution(key, "echo", {"data": "hello"}, "worker-A")

    assert complete_execution(key, "worker-B", {"result": "wrong"}) is False
    assert complete_execution(key, "worker-A", {"result": "correct"}) is True

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()

        assert execution.status == "COMPLETED"
        assert execution.result == {"result": "correct"}
    finally:
        db.delete(execution)
        db.commit()
        db.close()


def test_expired_execution_can_be_reclaimed():
    key = f"expired-{uuid.uuid4()}"

    claim_execution(key, "echo", {"data": "hello"}, "worker-A")

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()

        execution.lease_expires_at = (
            datetime.now(timezone.utc) - timedelta(seconds=10)
        )
        db.commit()
    finally:
        db.close()

    reclaimed = claim_execution(
        key, "echo", {"data": "hello"}, "worker-B"
    )

    assert reclaimed["status"] == "CLAIMED"

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()
        assert execution.lease_owner == "worker-B"
    finally:
        db.delete(execution)
        db.commit()
        db.close()


def test_old_worker_cannot_complete_after_lease_reclaimed():
    key = f"fencing-{uuid.uuid4()}"

    claim_execution(key, "echo", {"data": "hello"}, "worker-A")

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()
        execution.lease_expires_at = (
            datetime.now(timezone.utc) - timedelta(seconds=10)
        )
        db.commit()
    finally:
        db.close()

    claim_execution(key, "echo", {"data": "hello"}, "worker-B")

    assert complete_execution(key, "worker-A", {"result": "stale"}) is False
    assert complete_execution(key, "worker-B", {"result": "valid"}) is True

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()
        assert execution.result == {"result": "valid"}
    finally:
        db.delete(execution)
        db.commit()
        db.close()


def test_failed_execution_can_be_reclaimed():
    key = f"failed-{uuid.uuid4()}"

    claim_execution(key, "echo", {"data": "hello"}, "worker-A")

    assert fail_execution(key, "worker-A", "Temporary failure") is True

    reclaimed = claim_execution(
        key, "echo", {"data": "hello"}, "worker-B"
    )

    assert reclaimed["status"] == "CLAIMED"

def test_execution_lease_can_be_renewed():
    key = f"renew-{uuid.uuid4()}"

    claim_execution(key, "echo", {"data": "hello"}, "worker-A")

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()
        original_expiry = execution.lease_expires_at
    finally:
        db.close()

    assert renew_execution(key, "worker-A") is True
    assert renew_execution(key, "worker-B") is False

    db = SessionLocal()
    try:
        execution = db.query(TaskExecution).filter_by(
            idempotency_key=key
        ).one()
        assert execution.lease_expires_at > original_expiry
    finally:
        db.delete(execution)
        db.commit()
        db.close()