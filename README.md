# CrashProof Job Queue

A background job queue that makes image thumbnails and recovers jobs when a worker crashes.

## Architecture

```mermaid
flowchart LR
    U[User] -->|POST /jobs| A[API - vm-s]
    A --> R[(Redis - vm-s)]
    R --> W[3 workers - vm-wr]
    W -->|status and heartbeat| R
    S[Supervisor - vm-s] -->|requeues silent jobs| R
    A --> D[Dashboard]
```

## Features
- **Crash recovery:** workers send a heartbeat every 3s (expires after 10s). The supervisor requeues a job with no heartbeat on two checks, 5s apart.
- **Retries:** 3 tries, then the job moves to a dead list.
- **Auto restart:** systemd restarts a dead worker.
- **Dashboard:** live queue counts at `/`.

## API
- `POST /jobs?url=<image url>` adds a job
- `GET /jobs/{id}` shows its status
- `GET /stats` shows queue counts

## Load test (500 jobs, one run each)

| Workers | Time | Jobs per second |
|---|---|---|
| 1 | 162 s | 3.1 |
| 3 | 56 s | 8.9 |

About 2.9x faster with 3 workers.

## Limitations
- A job can run more than once after a crash (the same thumbnail is overwritten).
- Redis and the supervisor run on a single VM.
- Thumbnails are stored on the worker VM's disk.
- The API has no login.
