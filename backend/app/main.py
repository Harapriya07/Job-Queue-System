from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.exc import IntegrityError
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy import func, text
from sqlalchemy.orm import Session
from app.models import Job, TaskExecution
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine, SessionLocal
from fastapi.middleware.cors import CORSMiddleware
import app.models
from app.schemas import JobCreate, JobResponse
from app.redis_client import redis_client
from app.outbox_service import add_enqueue_event

app = FastAPI(title="Reliable Job Queue System")

@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)
allow_origins = [
    "http://localhost:5173",
    "https://job-queue-dashboard-m6r2.onrender.com",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def home():
    return {"message": "Job Queue System is running"}


@app.post("/jobs", response_model=JobResponse, status_code=201)
def create_job(job_data: JobCreate, db: Session = Depends(get_db)):
    job = Job(
        task=job_data.task,
        payload=job_data.payload,
        priority=job_data.priority,
        scheduled_at=job_data.scheduled_at,
        idempotency_key=job_data.idempotency_key
    )

    try:
        db.add(job)
        db.flush()

        if job.scheduled_at is None:
            add_enqueue_event(db, job)

        db.commit()
        db.refresh(job)
        return job
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This idempotency key has already been used"
        )
    except Exception:
        db.rollback()
        raise


@app.get("/jobs/dlq")
def get_dead_letter_jobs():
    job_ids = redis_client.lrange("dead_letter_queue", 0, -1)

    return {
        "count": len(job_ids),
        "jobs": [int(job_id) for job_id in job_ids]
    }


@app.post("/jobs/{job_id}/retry", response_model=JobResponse)
def retry_failed_job(job_id: int, db: Session = Depends(get_db)):
    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .with_for_update()
        .first()
    )

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "FAILED":
        raise HTTPException(
            status_code=400,
            detail=f"Only FAILED jobs can be retried. Current status: {job.status}"
        )

    try:
        job.status = "QUEUED"
        job.retry_count = 0
        job.error_message = None
        job.completed_at = None
        job.result = None

        add_enqueue_event(db, job)

        db.commit()
        db.refresh(job)

    except Exception:
        db.rollback()
        raise

    redis_client.lrem("dead_letter_queue", 0, str(job.id))
    return job


@app.get("/jobs/stats")
def get_job_stats(db: Session = Depends(get_db)):
    return {
        "total": db.query(Job).count(),
        "queued": db.query(Job).filter(Job.status == "QUEUED").count(),
        "running": db.query(Job).filter(Job.status == "RUNNING").count(),
        "completed": db.query(Job).filter(Job.status == "COMPLETED").count(),
        "failed": db.query(Job).filter(Job.status == "FAILED").count(),
        "cancelled": db.query(Job).filter(Job.status == "CANCELLED").count()
    }


@app.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return job


@app.post("/jobs/{job_id}/cancel", response_model=JobResponse)
def cancel_job(job_id: int, db: Session = Depends(get_db)):
    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .with_for_update()
        .first()
    )

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "QUEUED":
        raise HTTPException(
            status_code=400,
            detail=f"Job cannot be cancelled because it is {job.status}"
        )

    job.status = "CANCELLED"

    try:
        db.commit()
        db.refresh(job)
        return job
    except Exception:
        db.rollback()
        raise



@app.get("/jobs", response_model=list[JobResponse])
def get_jobs(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db)
):
    valid_statuses = {
        "QUEUED", "RUNNING", "COMPLETED",
        "FAILED", "CANCELLED"
    }
    valid_priorities = {"HIGH", "MEDIUM", "LOW"}

    if status and status.upper() not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")

    if priority and priority.upper() not in valid_priorities:
        raise HTTPException(status_code=400, detail="Invalid priority")

    sort_columns = {
        "id": Job.id,
        "created_at": Job.created_at,
        "completed_at": Job.completed_at,
        "priority": Job.priority,
        "status": Job.status,
        "retry_count": Job.retry_count,
        "scheduled_at": Job.scheduled_at
    }

    if sort_by not in sort_columns:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort field. Allowed fields: {', '.join(sort_columns)}"
        )

    sort_order = sort_order.lower()

    if sort_order not in {"asc", "desc"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid sort order. Use 'asc' or 'desc'"
        )

    query = db.query(Job)

    if status:
        query = query.filter(Job.status == status.upper())

    if priority:
        query = query.filter(Job.priority == priority.upper())

    sort_column = sort_columns[sort_by]
    ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()

    if sort_by != "id":
        query = query.order_by(ordering, Job.id.desc())
    else:
        query = query.order_by(ordering)

    return query.offset(offset).limit(limit).all()

@app.get("/monitoring")
def get_system_monitoring(db: Session = Depends(get_db)):
    monitoring = {
        "status": "healthy",
        "workers": None,
        "queues": None,
        "jobs": None,
        "executions": None,
        "execution_leases": None,
        "services": {
            "database": "unknown",
            "redis": "unknown"
        }
    }

    # Database health and execution statistics
    try:
        db.execute(text("SELECT 1"))
        monitoring["services"]["database"] = "healthy"

        job_counts = db.query(
            Job.status,
            func.count(Job.id)
        ).group_by(Job.status).all()

        execution_counts = db.query(
            TaskExecution.status,
            func.count(TaskExecution.id)
        ).group_by(TaskExecution.status).all()

        now = datetime.now(timezone.utc)

        in_progress = db.query(
            func.count(TaskExecution.id)
        ).filter(
            TaskExecution.status == "IN_PROGRESS"
        ).scalar()

        active_leases = db.query(
            func.count(TaskExecution.id)
        ).filter(
            TaskExecution.status == "IN_PROGRESS",
            TaskExecution.lease_expires_at > now
        ).scalar()

        expired_leases = db.query(
            func.count(TaskExecution.id)
        ).filter(
            TaskExecution.status == "IN_PROGRESS",
            TaskExecution.lease_expires_at <= now
        ).scalar()

        missing_expiry = db.query(
            func.count(TaskExecution.id)
        ).filter(
            TaskExecution.status == "IN_PROGRESS",
            TaskExecution.lease_expires_at.is_(None)
        ).scalar()

        monitoring["execution_leases"] = {
            "in_progress": in_progress,
            "active": active_leases,
            "expired": expired_leases,
            "missing_expiry": missing_expiry
        }

        monitoring["jobs"] = {
            status: count for status, count in job_counts
        }

        monitoring["executions"] = {
            status: count for status, count in execution_counts
        }

    except Exception:
        db.rollback()
        monitoring["services"]["database"] = "unavailable"
        monitoring["jobs"] = None
        monitoring["executions"] = None
        monitoring["execution_leases"] = None

    # Redis health, worker heartbeats and queue statistics
    try:
        redis_client.ping()
        monitoring["services"]["redis"] = "healthy"

        worker_keys = list(
            redis_client.scan_iter(match="worker:*:heartbeat")
        )

        monitoring["workers"] = {
            "active": len(worker_keys),
            "worker_ids": [
                key.split(":")[1] for key in worker_keys
            ]
        }

        monitoring["queues"] = {
            "high": redis_client.llen("high_priority_queue"),
            "medium": redis_client.llen("medium_priority_queue"),
            "low": redis_client.llen("low_priority_queue"),
            "delayed": redis_client.zcard("delayed_jobs"),
            "dead_letter": redis_client.llen("dead_letter_queue")
        }

    except Exception:
        monitoring["services"]["redis"] = "unavailable"
        monitoring["workers"] = None
        monitoring["queues"] = None

    if "unavailable" in monitoring["services"].values():
        monitoring["status"] = "degraded"

    return monitoring
