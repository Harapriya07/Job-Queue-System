
import logging
import time
from typing import Callable

logger = logging.getLogger(__name__)

TASK_REGISTRY: dict[str, Callable] = {}


def register_task(name: str):
    def decorator(func: Callable):
        if name in TASK_REGISTRY:
            raise ValueError(f"Task already registered: {name}")

        TASK_REGISTRY[name] = func
        logger.info("Registered task: %s", name)
        return func

    return decorator


def execute_registered_task(task_name: str, payload: dict):
    handler = TASK_REGISTRY.get(task_name)

    if handler is None:
        raise ValueError(f"Unknown task: {task_name}")

    if not isinstance(payload, dict):
        raise ValueError("Task payload must be a JSON object")

    return handler(payload)


@register_task("test_task")
def test_task(payload: dict):
    return {
        "status": "completed",
        "task": "test_task",
        "payload": payload
    }


@register_task("echo")
def echo_task(payload: dict):
    return {
        "status": "completed",
        "data": payload
    }


@register_task("add_numbers")
def add_numbers(payload: dict):
    a = payload.get("a")
    b = payload.get("b")

    if (
        not isinstance(a, (int, float))
        or isinstance(a, bool)
        or not isinstance(b, (int, float))
        or isinstance(b, bool)
    ):
        raise ValueError("Payload must contain numeric a and b values")

    return {
        "operation": "addition",
        "a": a,
        "b": b,
        "sum": a + b
    }


@register_task("long_task")
def long_task(payload: dict):
    duration = payload.get("duration", 15)

    if (
        not isinstance(duration, (int, float))
        or isinstance(duration, bool)
        or not 0 <= duration <= 300
    ):
        raise ValueError("Duration must be between 0 and 300 seconds")

    time.sleep(duration)

    return {
        "status": "completed",
        "duration": duration
    }


@register_task("fail")
def fail_task(payload: dict):
    raise RuntimeError("Task failed intentionally")
