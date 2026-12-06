
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import QueueOutbox
from app.queue import enqueue_job, schedule_retry
from app.redis_client import redis_client

logger = logging.getLogger(__name__)
DLQ = "dead_letter_queue"


def publish_pending_events(batch_size: int = 100) -> int:
    db = SessionLocal()
    published = 0

    try:
        events = db.execute(
            select(QueueOutbox)
            .where(QueueOutbox.published_at.is_(None))
            .order_by(QueueOutbox.id)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        ).scalars().all()

        for event in events:
            if event.action == "ENQUEUE":
                enqueue_job(event.job_id, event.priority)

            elif event.action == "RETRY":
                delay = max(
                    0,
                    int(
                        (event.available_at - datetime.now(timezone.utc))
                        .total_seconds()
                    )
                )
                schedule_retry(event.job_id, event.priority, delay)

            elif event.action == "DEAD_LETTER":
                redis_client.rpush(DLQ, event.job_id)

            else:
                logger.error(
                    "Unknown outbox action %s for event %s",
                    event.action, event.id
                )
                continue

            event.published_at = datetime.now(timezone.utc)
            published += 1

        db.commit()
        return published

    except Exception:
        db.rollback()
        logger.exception("Outbox publishing failed")
        raise

    finally:
        db.close()
