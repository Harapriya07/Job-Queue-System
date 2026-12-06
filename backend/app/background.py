
import logging
import threading

from app.scheduler import release_scheduled_jobs
from app.outbox import publish_pending_events
from app.queue import promote_due_retries
from app.reconciliation import reconcile_queued_jobs

logger = logging.getLogger(__name__)

STOP_EVENT = threading.Event()


def background_loop():
    logger.info("Background queue service started")

    while not STOP_EVENT.is_set():
        try:
            released = release_scheduled_jobs()
            published = publish_pending_events()
            promoted = promote_due_retries()
            repaired = reconcile_queued_jobs()

            if released or published or promoted or repaired:
                logger.info(
                    "Queue maintenance: released=%s published=%s "
                    "promoted=%s repaired=%s",
                    released, published, promoted, repaired
                )

        except Exception:
            logger.exception("Background queue maintenance failed")

        STOP_EVENT.wait(5)


def start_background_service():
    STOP_EVENT.clear()

    thread = threading.Thread(
        target=background_loop,
        name="queue-background-service",
        daemon=True
    )
    thread.start()
    return thread


def stop_background_service(thread):
    STOP_EVENT.set()
    thread.join(timeout=10)
    logger.info("Background queue service stopped")
