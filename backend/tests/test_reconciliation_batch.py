
from app.database import SessionLocal
from app.models import Job, QueueOutbox
from app.reconciliation import reconcile_queued_jobs


def test_reconciliation_repairs_multiple_jobs():
    db = SessionLocal()
    job_ids = []

    try:
        jobs = [
            Job(
                task=f"reconciliation_batch_{i}",
                status="QUEUED",
                priority="MEDIUM",
                retry_count=0,
                max_retries=3,
            )
            for i in range(3)
        ]

        db.add_all(jobs)
        db.commit()

        for job in jobs:
            db.refresh(job)
            job_ids.append(job.id)

        repaired = reconcile_queued_jobs(batch_size=10)

        events = (
            db.query(QueueOutbox)
            .filter(
                QueueOutbox.job_id.in_(job_ids),
                QueueOutbox.action == "ENQUEUE",
                QueueOutbox.published_at.is_(None),
            )
            .all()
        )

        assert repaired >= 3
        assert len(events) == 3

        print("BATCH RECONCILIATION TEST PASSED")

    finally:
        if job_ids:
            db.query(QueueOutbox).filter(
                QueueOutbox.job_id.in_(job_ids)
            ).delete(synchronize_session=False)

            db.query(Job).filter(
                Job.id.in_(job_ids)
            ).delete(synchronize_session=False)

            db.commit()

        db.close()
