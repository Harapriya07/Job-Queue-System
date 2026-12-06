# Job Queue System

A distributed-style background job processing system built with **FastAPI, PostgreSQL, Redis, and React**. It supports priority-based scheduling, delayed retries, failure handling, worker monitoring, and job recovery through a real-time dashboard.

<p align="center">
  <a href="https://job-queue-dashboard-m6r2.onrender.com">Live Dashboard</a> ·
  <a href="https://job-queue-api-ypc9.onrender.com/docs">API Documentation</a> ·
  <a href="https://github.com/Harapriya07/Job-Queue-System">GitHub Repository</a>
</p>

## Dashboard Preview

### Overview
![Dashboard](docs/screenshots/dashboard.png)

### Job Management
![Jobs](docs/screenshots/jobs.png)

### Queue and Worker Monitoring
![Queues](docs/screenshots/queues.png)

### Dead Letter Queue
![Dead Letter Queue](docs/screenshots/dead-letter-queue.png)

## Key Features

- **Priority-based scheduling:** Separate HIGH, MEDIUM, and LOW priority queues.
- **Delayed retries:** Failed jobs can be scheduled for another execution.
- **Dead Letter Queue:** Jobs that exhaust their retry attempts are moved to the DLQ.
- **Worker health monitoring:** Workers publish heartbeat signals to Redis.
- **Worker recovery:** Detects jobs left running by unavailable workers and recovers them.
- **Transactional outbox:** Persists queue events in PostgreSQL before publishing them to Redis.
- **Idempotency and execution leases:** Helps prevent duplicate job execution.
- **Job management:** Create, inspect, filter, retry, and cancel jobs through the API and dashboard.
- **Monitoring dashboard:** Tracks queue activity, job statistics, and worker health.

## Architecture

```mermaid
flowchart TD
    U[User] --> FE[React Dashboard]
    FE --> API[FastAPI Backend]

    API --> DB[(PostgreSQL)]
    API --> OB[Transactional Outbox]

    OB --> PUB[Outbox Publisher]
    PUB --> R[(Redis)]

    R --> HQ[High Priority Queue]
    R --> MQ[Medium Priority Queue]
    R --> LQ[Low Priority Queue]
    R --> DQ[Delayed Jobs]
    R --> DLQ[Dead Letter Queue]

    HQ --> W[Background Worker]
    MQ --> W
    LQ --> W
    DQ --> W

    W --> DB
    W --> R
```

### Job Lifecycle

```mermaid
flowchart TD
    A[Job Submitted] --> B[Persist Job in PostgreSQL]
    B --> C[Create Outbox Event]
    C --> D[Publish Event to Redis]
    D --> E[Select Priority Queue]
    E --> F[Worker Executes Job]
    F --> G{Execution Result}
    G -->|Success| H[Completed]
    G -->|Failure| I{Retries Remaining?}
    I -->|Yes| J[Schedule Delayed Retry]
    J --> D
    I -->|No| K[Dead Letter Queue]
```

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL, SQLAlchemy |
| Message Broker | Redis |
| API Validation | Pydantic |
| Testing | Pytest |
| Deployment | Render |

## Project Structure

```text
jobQueue/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── queue.py
│   │   ├── worker.py
│   │   ├── scheduler.py
│   │   ├── recovery.py
│   │   ├── outbox.py
│   │   ├── outbox_service.py
│   │   └── redis_client.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── docs/
│   └── screenshots/
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js and npm
- PostgreSQL
- Redis

### 1. Clone the repository

```bash
git clone https://github.com/Harapriya07/Job-Queue-System.git
cd Job-Queue-System
```

### 2. Configure the backend

Create and activate a virtual environment:

**Windows PowerShell**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r backend/requirements.txt
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql://username:password@localhost:5432/jobqueue
REDIS_URL=redis://localhost:6379/0
```

Replace the database credentials with your local PostgreSQL configuration.

### 3. Start the backend API

From the project root:

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API: http://localhost:8000

Swagger documentation: http://localhost:8000/docs

### 4. Start the background worker

Open another terminal:

```powershell
cd C:\path\to\jobQueue
.\venv\Scripts\Activate.ps1
cd backend
python -m app.worker
```

Keep the worker running while testing job execution.

### 5. Configure and start the frontend

Create `frontend/.env.local`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Install dependencies and start the development server:

```bash
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:5173

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API health check |
| POST | `/jobs` | Submit a new job |
| GET | `/jobs` | List and filter jobs |
| GET | `/jobs/{job_id}` | Get job details |
| GET | `/jobs/stats` | Job statistics |
| GET | `/jobs/dlq` | List dead-letter jobs |
| POST | `/jobs/{job_id}/retry` | Retry a failed job |
| POST | `/jobs/{job_id}/cancel` | Cancel a job |
| GET | `/monitoring` | Queue and worker monitoring |

## Running Tests

From the backend directory:

```bash
pytest -q
```

## Deployment

The application is deployed on Render.

| Component | Deployment |
|---|---|
| React Dashboard | https://job-queue-dashboard-m6r2.onrender.com |
| FastAPI Backend | https://job-queue-api-ypc9.onrender.com |
| Swagger API Docs | https://job-queue-api-ypc9.onrender.com/docs |

### Deployment Configuration

**Backend Web Service**
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command:

```bash
sh -c "python -m app.worker & exec uvicorn app.main:app --host 0.0.0.0 --port $PORT"
```

**Frontend Static Site**
- Root directory: `frontend`
- Build command: `npm install && npm run build`
- Publish directory: `dist`
- Environment variable:

```env
VITE_API_BASE_URL=https://job-queue-api-ypc9.onrender.com
```

Configure `DATABASE_URL` and `REDIS_URL` in the backend service's environment settings. Never commit actual credentials or `.env` files.

**Deployment note:** The current free-tier backend starts the worker and API in the same service. This is a practical deployment arrangement for the demo; a production deployment should run workers as independently managed services.

## Future Improvements

- Horizontal worker scaling and distributed coordination.
- Authentication and role-based access control.
- More advanced scheduling and rate limiting.
- Job execution logs and detailed performance metrics.
- Containerized deployment with Docker.

---

**Built as a hands-on exploration of asynchronous processing, distributed systems concepts, and reliable backend architecture.**