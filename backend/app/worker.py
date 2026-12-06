from app.idempotency import (
    claim_execution,
    complete_execution,
    fail_execution,
    renew_execution,
    LEASE_SECONDS,
)
import signal
import logging
import threading
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.database import Base, engine, SessionLocal
import app.models
from app.models import Job
from app.queue import (
    HIGH_QUEUE,
    MEDIUM_QUEUE,
    LOW_QUEUE,
    promote_due_retries,
)
from app.redis_client import redis_client
from app.outbox import publish_pending_events
from app.reconciliation import reconcile_queued_jobs
from app.recovery import recover_stuck_jobs
from app.task_registry import execute_registered_task
from app.idempotency import (
    claim_execution,
    complete_execution,
    fail_execution,
)

logger = logging.getLogger(__name__)

DLQ = "dead_letter_queue"

WORKER_ID = str(uuid.uuid4())
HEARTBEAT_KEY = f"worker:{WORKER_ID}:heartbeat"

HEARTBEAT_INTERVAL = 5
HEARTBEAT_TTL = 15

high_count = 0
lower_turn = 0
LEASE_RENEW_INTERVAL = max(1, LEASE_SECONDS // 3)

def send_heartbeat():
    redis_client.set(HEARTBEAT_KEY, "alive", ex=HEARTBEAT_TTL)


def heartbeat_loop(stop_event):
    while not stop_event.is_set():
        try:
            send_heartbeat()
        except Exception:
            logger.exception("Heartbeat update failed")

        stop_event.wait(HEARTBEAT_INTERVAL)


def get_next_job():
    global high_count, lower_turn

    if lower_turn:
        job_id = redis_client.lpop(LOW_QUEUE)
        lower_turn = 0

        if job_id is not None:
            high_count = 0
            return (LOW_QUEUE, job_id)

        high_count = 0

    if high_count < 3:
        job_id = redis_client.lpop(HIGH_QUEUE)

        if job_id is not None:
            high_count += 1
            return (HIGH_QUEUE, job_id)

    job_id = redis_client.lpop(MEDIUM_QUEUE)

    if job_id is not None:
        lower_turn = 1
        return (MEDIUM_QUEUE, job_id)

    job_id = redis_client.lpop(LOW_QUEUE)

    if job_id is not None:
        high_count = 0
        return (LOW_QUEUE, job_id)

    job_id = redis_client.lpop(HIGH_QUEUE)

    if job_id is not None:
        high_count = 1
        return (HIGH_QUEUE, job_id)

    return None



def claim_job(job_id: int, worker_id: str | None = None):
    worker_id = WORKER_ID if worker_id is None else worker_id
    db = SessionLocal()

    try:
        job = db.execute(
            select(Job)
            .where(Job.id == job_id)
            .with_for_update()
        ).scalar_one_or_none()

        if not job or job.status != "QUEUED":
            db.rollback()
            return None

        job.status = "RUNNING"
        job.worker_id = worker_id

        claimed_job = {
            "id": job.id,
            "task": job.task,
            "payload": job.payload or {},
            "priority": job.priority,
            "retry_count": job.retry_count,
            "max_retries": job.max_retries,
            "idempotency_key": job.idempotency_key,
        }

        db.commit()
        return claimed_job

    except Exception:
        db.rollback()
        logger.exception("Could not claim job %s", job_id)
        raise

    finally:
        db.close()



def execute_task(task: str, payload: dict | None = None):
    return execute_registered_task(task, payload or {})


def execute_task_with_lease_renewal(
    task: str,
    payload: dict,
    idempotency_key: str,
    worker_id: str
):
    stop_event = threading.Event()
    lease_lost = threading.Event()

    def renewal_loop():
        while not stop_event.wait(LEASE_RENEW_INTERVAL):
            try:
                renewed = renew_execution(
                    idempotency_key,
                    worker_id
                )

                if not renewed:
                    logger.warning(
                        "Execution lease lost for %s",
                        idempotency_key
                    )
                    lease_lost.set()
                    return

                logger.debug(
                    "Execution lease renewed for %s",
                    idempotency_key
                )

            except Exception:
                logger.exception(
                    "Lease renewal failed for %s",
                    idempotency_key
                )

    renewal_thread = threading.Thread(
        target=renewal_loop,
        daemon=True
    )
    renewal_thread.start()

    try:
        result = execute_task(task, payload)
    finally:
        stop_event.set()
        renewal_thread.join()

    return result, lease_lost.is_set()


def complete_job(
    job_id: int,
    task_result: dict,
    worker_id: str | None = None
):
    worker_id = WORKER_ID if worker_id is None else worker_id
    db = SessionLocal()

    try:
        result = db.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "RUNNING",
                Job.worker_id == worker_id
            )
            .values(
                status="COMPLETED",
                completed_at=datetime.now(timezone.utc),
                worker_id=None,
                error_message=None,
                result=task_result
            )
        )

        db.commit()
        return result.rowcount == 1

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()



def handle_job_failure(job, error_message, worker_id=None):
    worker_id = WORKER_ID if worker_id is None else worker_id
    from app.outbox_service import (
        add_retry_event,
        add_dead_letter_event
    )

    db = SessionLocal()

    try:
        current = db.execute(
            select(Job)
            .where(
                Job.id == job["id"],
                Job.status == "RUNNING",
                Job.worker_id == worker_id
            )
            .with_for_update()
        ).scalar_one_or_none()

        if current is None:
            db.rollback()
            logger.warning(
                "Job %s is no longer owned by this worker",
                job["id"]
            )
            return

        current.retry_count += 1
        current.error_message = error_message
        current.worker_id = None
        current.result = None

        if current.retry_count <= current.max_retries:
            retry_count = current.retry_count
            delay = 2 ** (retry_count - 1)
            current.status = "QUEUED"

            add_retry_event(db, current, delay)
            db.commit()

            logger.info(
                "Job %s scheduled for retry %s/%s in %s seconds",
                current.id,
                retry_count,
                current.max_retries,
                delay
            )

        else:
            current.status = "FAILED"
            add_dead_letter_event(db, current)
            db.commit()

            logger.error(
                "Job %s permanently failed; DLQ event recorded",
                current.id
            )

    except Exception:
        db.rollback()
        logger.exception(
            "Failure handling failed for job %s",
            job["id"]
        )
        raise

    finally:
        db.close()



def process_job(job_id: int):
    job = claim_job(job_id)

    if job is None:
        logger.info(
            "Job %s skipped because it is no longer queued",
            job_id
        )
        return

    worker_id = WORKER_ID
    idempotency_key = (
        job.get("idempotency_key") or f"job:{job_id}"
    )
    execution_claimed = False

    logger.info(
        "Worker %s processing job %s (%s)",
        worker_id,
        job_id,
        job["task"]
    )

    try:
        execution = claim_execution(
            idempotency_key=idempotency_key,
            task=job["task"],
            payload=job["payload"],
            worker_id=worker_id
        )

        # Another worker may have an active lease from a previous
        # attempt. Wait until it completes or its lease expires.
        while execution["status"] == "IN_PROGRESS":
            logger.info(
                "Execution %s is leased by another worker; waiting",
                idempotency_key
            )
            time.sleep(1)

            execution = claim_execution(
                idempotency_key=idempotency_key,
                task=job["task"],
                payload=job["payload"],
                worker_id=worker_id
            )

        if execution["status"] == "COMPLETED":
            task_result = execution["result"]
            logger.info(
                "Using cached result for execution %s",
                idempotency_key
            )

        else:
            if execution["status"] not in {"NEW", "CLAIMED"}:
                raise RuntimeError(
                    f"Unexpected execution status: {execution['status']}"
                )

            execution_claimed = True

            task_result, lease_lost = execute_task_with_lease_renewal(
                task=job["task"],
                payload=job["payload"],
                idempotency_key=idempotency_key,
                worker_id=worker_id
            )

            if lease_lost:
                logger.warning(
                    "Job %s stopped from completing because its execution lease was lost",
                     job_id
                )
                return

            if not isinstance(task_result, dict):
                raise ValueError(
                    "Task handler must return a dictionary"
                )

            ledger_completed = complete_execution(
                idempotency_key=idempotency_key,
                worker_id=worker_id,
                result=task_result
            )

            if not ledger_completed:
                logger.warning(
                    "Execution %s completion rejected: lease ownership lost",
                    idempotency_key
                )
                return

            execution_claimed = False

        if not isinstance(task_result, dict):
            raise ValueError(
                "Cached execution result must be a dictionary"
            )

        if complete_job(
            job_id,
            task_result,
            worker_id=worker_id
        ):
            logger.info("Job %s completed successfully", job_id)
        else:
            logger.warning(
                "Job %s completion ignored: worker no longer owns it",
                job_id
            )

    except Exception as exc:
        logger.exception("Job %s execution failed", job_id)

        if execution_claimed:
            ledger_failed = fail_execution(
                idempotency_key=idempotency_key,
                worker_id=worker_id,
                error_message=str(exc)
            )

            if not ledger_failed:
                logger.warning(
                    "Execution %s failure ignored: lease ownership lost",
                    idempotency_key
                )
                return

        handle_job_failure(
            job,
            str(exc),
            worker_id=worker_id
        )

def run_worker():
    Base.metadata.create_all(bind=engine)
    logger.info("Worker started: %s", WORKER_ID)

    stop_event = threading.Event()

    def request_shutdown(signum, frame):
        logger.info("Shutdown signal received")
        stop_event.set()

    previous_handler = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, request_shutdown)

    heartbeat_thread = threading.Thread(
        target=heartbeat_loop,
        args=(stop_event,),
        daemon=True
    )
    heartbeat_thread.start()

    try:
        recover_stuck_jobs()
        last_recovery = time.monotonic()

        reconcile_queued_jobs()
        last_reconciliation = time.monotonic()

        while not stop_event.is_set():
            try:
                publish_pending_events()
                promote_due_retries()

                now = time.monotonic()

                if now - last_recovery >= 10:
                    recover_stuck_jobs()
                    last_recovery = now

                if now - last_reconciliation >= 30:
                    reconcile_queued_jobs()
                    last_reconciliation = now

                result = get_next_job()

                if result is None:
                    stop_event.wait(0.2)
                    continue

                # Finish the current job before shutting down.
                process_job(int(result[1]))

            except Exception:
                logger.exception("Worker loop encountered an error")
                stop_event.wait(2)

    finally:
        stop_event.set()

        heartbeat_thread.join(
            timeout=HEARTBEAT_INTERVAL + 2
        )

        redis_client.delete(HEARTBEAT_KEY)
        signal.signal(signal.SIGINT, previous_handler)

        logger.info("Worker stopped: %s", WORKER_ID)

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    run_worker()
