
from app.database import SessionLocal
from app.models import Job
from app import worker
from app.worker import claim_job, complete_job


def create_test_job(task="echo", payload=None):
    db = SessionLocal()
    try:
        job = Job(
            task=task,
            payload=payload or {},
            status="QUEUED",
            priority="HIGH",
            retry_count=0,
            max_retries=3
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job.id
    finally:
        db.close()


def delete_test_job(job_id):
    db = SessionLocal()
    try:
        db.query(Job).filter(Job.id == job_id).delete()
        db.commit()
    finally:
        db.close()


def test_only_owner_can_complete_job():
    job_id = create_test_job()

    try:
        claimed = claim_job(job_id, worker_id="worker-A")

        assert claimed is not None
        assert claimed["id"] == job_id

        assert complete_job(
            job_id,
            {"message": "wrong owner"},
            worker_id="worker-B"
        ) is False

        assert complete_job(
            job_id,
            {"message": "correct owner"},
            worker_id="worker-A"
        ) is True

        db = SessionLocal()
        try:
            job = db.get(Job, job_id)
            assert job.status == "COMPLETED"
            assert job.result == {"message": "correct owner"}
        finally:
            db.close()

        print("WORKER OWNERSHIP TEST PASSED")

    finally:
        delete_test_job(job_id)


def test_completed_job_cannot_be_claimed_again():
    job_id = create_test_job()

    try:
        claimed = claim_job(job_id, worker_id="worker-A")
        assert claimed is not None

        assert complete_job(
            job_id,
            {"done": True},
            worker_id="worker-A"
        ) is True

        assert claim_job(job_id, worker_id="worker-B") is None

        print("COMPLETED JOB RECLAIM TEST PASSED")

    finally:
        delete_test_job(job_id)


def test_duplicate_processing_does_not_execute_twice(monkeypatch):
    job_id = create_test_job()

    execution_count = {"value": 0}

    def fake_execute_task(task, payload):
        execution_count["value"] += 1
        return {"executed": True}

    monkeypatch.setattr(
        worker,
        "execute_task",
        fake_execute_task
    )

    try:
        worker.process_job(job_id)
        worker.process_job(job_id)

        assert execution_count["value"] == 1

        db = SessionLocal()
        try:
            job = db.get(Job, job_id)
            assert job.status == "COMPLETED"
            assert job.result == {"executed": True}
        finally:
            db.close()

        print("DUPLICATE PROCESSING TEST PASSED")

    finally:
        delete_test_job(job_id)
