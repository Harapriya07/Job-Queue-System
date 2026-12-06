
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE

client = TestClient(app)


def test_create_and_read_structured_job():
    job_id = None

    try:
        response = client.post(
            "/jobs",
            json={
                "task": "add_numbers",
                "payload": {"a": 15, "b": 25},
                "priority": "HIGH"
            }
        )

        assert response.status_code == 201

        created = response.json()
        job_id = created["id"]

        assert created["task"] == "add_numbers"
        assert created["payload"] == {"a": 15, "b": 25}
        assert created["result"] is None
        assert created["priority"] == "HIGH"
        assert created["status"] == "QUEUED"

        read_response = client.get(f"/jobs/{job_id}")

        assert read_response.status_code == 200
        assert read_response.json()["payload"] == {
            "a": 15,
            "b": 25
        }

        print("STRUCTURED JOB API TEST PASSED")

    finally:
        if job_id is not None:
            redis_client.lrem(HIGH_QUEUE, 0, str(job_id))

            db = SessionLocal()
            try:
                db.query(QueueOutbox).filter(
                    QueueOutbox.job_id == job_id
                ).delete()

                db.query(Job).filter(
                    Job.id == job_id
                ).delete()

                db.commit()
            finally:
                db.close()


def test_invalid_task_payload_type():
    response = client.post(
        "/jobs",
        json={
            "task": "echo",
            "payload": ["not", "an", "object"]
        }
    )

    assert response.status_code == 422


def test_invalid_priority():
    response = client.post(
        "/jobs",
        json={
            "task": "echo",
            "payload": {},
            "priority": "URGENT"
        }
    )

    assert response.status_code == 422
