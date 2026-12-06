
import pytest

from app.task_registry import execute_registered_task


def test_add_numbers():
    result = execute_registered_task(
        "add_numbers",
        {"a": 10, "b": 20}
    )

    assert result["sum"] == 30
    assert result["operation"] == "addition"


def test_echo():
    payload = {"message": "hello"}

    result = execute_registered_task("echo", payload)

    assert result["data"] == payload


def test_unknown_task():
    with pytest.raises(ValueError, match="Unknown task"):
        execute_registered_task("unknown_task", {})


def test_invalid_addition_payload():
    with pytest.raises(ValueError, match="numeric"):
        execute_registered_task(
            "add_numbers",
            {"a": "ten", "b": 20}
        )


def test_boolean_is_not_valid_number():
    with pytest.raises(ValueError, match="numeric"):
        execute_registered_task(
            "add_numbers",
            {"a": True, "b": 20}
        )


def test_payload_must_be_dictionary():
    with pytest.raises(ValueError, match="JSON object"):
        execute_registered_task("echo", ["hello"])


def test_intentional_failure():
    with pytest.raises(RuntimeError, match="intentionally"):
        execute_registered_task("fail", {})
