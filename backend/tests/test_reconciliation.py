
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.reconciliation import reconcile_queued_jobs


def test_reconciliation_creates_outbox_event():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="reconciliation_test",
            status="QUEUED",
            priority="MEDIUM",
            retry_count=0,
            max_retries=3
        )

        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

        repaired = reconcile_queued_jobs(job_id=job_id)

        assert repaired == 1

        events = db.query(QueueOutbox).filter(
            QueueOutbox.job_id == job_id,
            QueueOutbox.action == "ENQUEUE",
            QueueOutbox.published_at.is_(None)
        ).all()

        assert len(events) == 1

        print("RECONCILIATION TEST PASSED")

    finally:
        if job_id is not None:
            db.query(QueueOutbox).filter(
                QueueOutbox.job_id == job_id
            ).delete()

            db.query(Job).filter(
                Job.id == job_id
            ).delete()

            db.commit()

        db.close()
