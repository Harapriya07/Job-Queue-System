
from datetime import datetime, timedelta, timezone

from app.models import Job, QueueOutbox


def add_enqueue_event(db, job: Job):
    db.add(QueueOutbox(
        job_id=job.id,
        action="ENQUEUE",
        priority=job.priority.upper(),
        available_at=datetime.now(timezone.utc)
    ))


def add_retry_event(db, job: Job, delay: int):
    db.add(QueueOutbox(
        job_id=job.id,
        action="RETRY",
        priority=job.priority.upper(),
        available_at=datetime.now(timezone.utc) + timedelta(seconds=delay)
    ))


def add_dead_letter_event(db, job: Job):
    db.add(QueueOutbox(
        job_id=job.id,
        action="DEAD_LETTER",
        priority=job.priority.upper(),
        available_at=datetime.now(timezone.utc)
    ))
