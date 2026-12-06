
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE


client = TestClient(app)


def test_duplicate_idempotency_key_is_rejected():
    key = f"api-test-{uuid.uuid4()}"
    job_id = None

    try:
        payload = {
            "task": "add_numbers",
            "payload": {"a": 10, "b": 20},
            "priority": "HIGH",
            "idempotency_key": key
        }

        first = client.post("/jobs", json=payload)

        assert first.status_code == 201
        job_id = first.json()["id"]

        second = client.post("/jobs", json=payload)

        assert second.status_code == 409

        print("API IDEMPOTENCY TEST PASSED")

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
