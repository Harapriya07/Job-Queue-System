
from fastapi.testclient import TestClient

from app.main import app
from app.worker import process_job
from app.outbox import publish_pending_events
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.redis_client import redis_client
from app.queue import HIGH_QUEUE

client = TestClient(app)


def test_full_job_lifecycle():
    job_id = None

    try:
        response = client.post(
            "/jobs",
            json={
                "task": "add_numbers",
                "payload": {"a": 100, "b": 250},
                "priority": "HIGH"
            }
        )

        assert response.status_code == 201

        job_id = response.json()["id"]

        published = publish_pending_events()
        assert published >= 1

        process_job(job_id)

        response = client.get(f"/jobs/{job_id}")

        assert response.status_code == 200

        completed = response.json()

        assert completed["status"] == "COMPLETED"
        assert completed["result"] == {
            "operation": "addition",
            "a": 100,
            "b": 250,
            "sum": 350
        }

        assert completed["worker_id"] is None
        assert completed["completed_at"] is not None

        print("FULL JOB LIFECYCLE TEST PASSED")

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
