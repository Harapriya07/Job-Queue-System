
import uuid

import pytest

from app.database import SessionLocal
from app.models import TaskExecution
from app.idempotency import register_execution


def unique_key():
    return f"test-{uuid.uuid4()}"


def cleanup(key):
    db = SessionLocal()
    try:
        db.query(TaskExecution).filter(
            TaskExecution.idempotency_key == key
        ).delete()
        db.commit()
    finally:
        db.close()


def test_first_execution_is_registered():
    key = unique_key()

    try:
        result = register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        assert result["status"] == "NEW"
        assert result["execution_id"] is not None
        assert result["result"] is None

        print("NEW EXECUTION REGISTRATION PASSED")

    finally:
        cleanup(key)


def test_duplicate_execution_is_detected():
    key = unique_key()

    try:
        first = register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        second = register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        assert first["status"] == "NEW"
        assert second["status"] == "IN_PROGRESS"
        assert first["execution_id"] == second["execution_id"]

        print("DUPLICATE EXECUTION DETECTION PASSED")

    finally:
        cleanup(key)


def test_key_cannot_be_reused_with_different_payload():
    key = unique_key()

    try:
        register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        with pytest.raises(ValueError):
            register_execution(
                key,
                "add_numbers",
                {"a": 100, "b": 200}
            )

        print("IDEMPOTENCY PAYLOAD VALIDATION PASSED")

    finally:
        cleanup(key)


def test_completed_execution_returns_cached_result():
    key = unique_key()

    try:
        first = register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        db = SessionLocal()
        try:
            execution = db.get(
                TaskExecution,
                first["execution_id"]
            )

            execution.status = "COMPLETED"
            execution.result = {"sum": 30}
            db.commit()
        finally:
            db.close()

        second = register_execution(
            key,
            "add_numbers",
            {"a": 10, "b": 20}
        )

        assert second["status"] == "COMPLETED"
        assert second["result"] == {"sum": 30}
        assert second["execution_id"] == first["execution_id"]

        print("CACHED RESULT TEST PASSED")

    finally:
        cleanup(key)
