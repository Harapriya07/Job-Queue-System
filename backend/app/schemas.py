
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field, field_validator, ConfigDict


class JobCreate(BaseModel):
    task: str = Field(min_length=1, max_length=200)
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: str = Field(default="MEDIUM")
    scheduled_at: datetime | None = None
    idempotency_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )

    @field_validator("task")
    @classmethod
    def validate_task(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Task cannot be empty or whitespace")

        return value

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value):
        value = value.strip().upper()

        if value not in {"HIGH", "MEDIUM", "LOW"}:
            raise ValueError("Priority must be HIGH, MEDIUM, or LOW")

        return value


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task: str
    payload: dict[str, Any]
    result: dict[str, Any] | None = None
    priority: str
    status: str
    retry_count: int
    max_retries: int
    worker_id: str | None = None
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
