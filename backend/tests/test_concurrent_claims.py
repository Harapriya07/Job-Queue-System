
import threading
from app.database import SessionLocal
from app.models import Job
from app.worker import claim_job


def test_only_one_worker_claims_a_job():
    db = SessionLocal()
    job_id = None

    try:
        job = Job(
            task="concurrent_claim_test",
            status="QUEUED",
            priority="HIGH",
            retry_count=0,
            max_retries=3,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id
    finally:
        db.close()

    results = []
    barrier = threading.Barrier(2)

    def attempt_claim():
        barrier.wait()
        results.append(claim_job(job_id))

    threads = [
        threading.Thread(target=attempt_claim),
        threading.Thread(target=attempt_claim),
    ]

    try:
        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=10)
            assert not thread.is_alive(), "Claim attempt timed out"

        successful_claims = [result for result in results if result is not None]

        assert len(results) == 2
        assert len(successful_claims) == 1

        print("CONCURRENT CLAIM TEST PASSED")

    finally:
        db = SessionLocal()
        try:
            if job_id is not None:
                db.query(Job).filter(Job.id == job_id).delete()
                db.commit()
        finally:
            db.close()
