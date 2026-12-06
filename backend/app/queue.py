
import time

from app.redis_client import redis_client

HIGH_QUEUE = "high_priority_queue"
MEDIUM_QUEUE = "medium_priority_queue"
LOW_QUEUE = "low_priority_queue"
DELAYED_QUEUE = "delayed_jobs"

PRIORITY_QUEUES = {
    "HIGH": HIGH_QUEUE,
    "MEDIUM": MEDIUM_QUEUE,
    "LOW": LOW_QUEUE,
}


def get_queue_name(priority: str) -> str:
    priority = priority.upper()
    if priority not in PRIORITY_QUEUES:
        raise ValueError(f"Invalid priority: {priority}")
    return PRIORITY_QUEUES[priority]


def enqueue_job(job_id: int, priority: str) -> bool:
    queue_name = get_queue_name(priority)

    script = """
    local existing = redis.call('LPOS', KEYS[1], ARGV[1])
    if existing then
        return 0
    end
    redis.call('RPUSH', KEYS[1], ARGV[1])
    return 1
    """

    return bool(redis_client.eval(
        script, 1, queue_name, str(job_id)
    ))


def schedule_retry(job_id: int, priority: str, delay: int) -> None:
    run_at = time.time() + delay
    redis_client.zadd(
        DELAYED_QUEUE,
        {f"{job_id}:{priority.upper()}": run_at}
    )


def promote_due_retries() -> int:
    script = """
    local due = redis.call(
        'ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1]
    )
    local promoted = 0

    for _, entry in ipairs(due) do
        local job_id, priority = string.match(entry, '^(%d+):(%u+)$')
        if job_id and priority then
            local queue = ARGV[2]
            if priority == 'HIGH' then
                queue = ARGV[3]
            elseif priority == 'LOW' then
                queue = ARGV[4]
            end

            local existing = redis.call('LPOS', queue, job_id)
            if not existing then
                redis.call('RPUSH', queue, job_id)
            end

            redis.call('ZREM', KEYS[1], entry)
            promoted = promoted + 1
        end
    end

    return promoted
    """

    return redis_client.eval(
        script,
        1,
        DELAYED_QUEUE,
        time.time(),
        MEDIUM_QUEUE,
        HIGH_QUEUE,
        LOW_QUEUE
    )


def get_queue_lengths() -> dict:
    return {
        priority.lower(): redis_client.llen(queue_name)
        for priority, queue_name in PRIORITY_QUEUES.items()
    }
