# CrashProof Job Queue
**Live dashboard:** http://13.70.62.111:8000 (only works while the demo VMs are running)

A background job queue that makes image thumbnails and recovers jobs when a worker crashes.

You send an image link. The API replies with a job ID straight away, and a worker makes the thumbnail (max 200×200) in the background.

## The idea: a food stall

| Food stall | In this project | File | Runs on |
|---|---|---|---|
| Counter taking orders | API (FastAPI) | `app.py` | vm-s |
| Order slips | Redis | | vm-s |
| Cooks | 3 workers | `worker.py` | vm-wr |
| Manager | Supervisor | `supervisor.py` | vm-s |
| Order display screen | Dashboard | `app.py` | vm-s |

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

## How one job travels

1. `POST /jobs` creates an ID, saves the job as `queued` and pushes the ID to the `jobs` list.
2. A free worker moves the ID from `jobs` to `processing` in one step (`BLMOVE`), so it is never in neither list.
3. The worker adds 1 to `tries`, starts a heartbeat and marks the job `running`.
4. It downloads the image and saves the thumbnail in `thumbnails/`.
5. It sets the final status, removes the job from `processing` and deletes the heartbeat, all in one Redis transaction.

## What is stored in Redis

| Key | Type | Holds |
|---|---|---|
| `jobs` | list | IDs waiting |
| `processing` | list | IDs being worked on |
| `dead` | list | IDs that failed for good |
| `job:<id>` | hash | `status`, `url`, `tries`, `worker`, `error` |
| `heartbeat:<id>` | string | worker name, expires after 10s |

## Crash recovery

- A busy worker renews its heartbeat every 3 seconds. The key expires after 10.
- The supervisor checks `processing` every 5 seconds.
- A job with no heartbeat on two checks in a row is put back in `jobs`. The second check gives a worker that has just picked up a job time to create its heartbeat.
- The requeue is a Lua script, so it runs as one step and only moves the job if it is still in `processing`.
- A requeued job goes to the front of the line.

There are two different recoveries: **systemd** restarts the dead worker process, and the **supervisor** rescues the unfinished job.

## Retries and the dead list

- Each job gets 3 tries. After the third failure it is marked `failed` and moved to `dead`.
- `tries` is counted when a job is picked up, so a job that keeps crashing workers also stops after 3 tries.
- A job already marked `done` is skipped.

## API

| Request | What it does |
|---|---|
| `POST /jobs?url=<image url>` | adds a job and returns its ID |
| `GET /jobs/{id}` | shows the job's details |
| `GET /stats` | shows queue counts and busy workers |
| `GET /` | live dashboard, refreshes every 2s |

## Running it

On each machine:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export REDIS_HOST=<redis private IP>
export REDIS_PASSWORD=<password>
```

API and supervisor (vm-s), each in its own terminal:

```bash
.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000
.venv/bin/python supervisor.py
```

Worker (vm-wr):

```bash
.venv/bin/python worker.py
```

In the deployed setup these run as systemd services, with settings read from `/etc/crashproof.env`.

To make a crash easy to test, set `JOB_DELAY` (seconds) on a worker, send a job and kill the worker while it is busy.

## Load test (500 jobs, one run each)

```bash
.venv/bin/python loadtest.py
```

| Workers | Time | Jobs per second |
|---|---|---|
| 1 | 162 s | 3.1 |
| 3 | 56 s | 8.9 |

About 2.9x faster with 3 workers. The time includes submitting the jobs.

## Design choices

- **Why a queue?** The user gets a reply immediately instead of waiting for the download and resize.
- **Why Redis?** Both machines can reach it, and it has atomic list operations.
- **Can a job run twice?** Yes, for example if a worker dies after saving the thumbnail but before marking the job done. Running it again only overwrites the same file. This is called at-least-once processing.

## Limitations

- Redis and the supervisor run on a single VM, so it is a single point of failure.
- Thumbnails are stored on the worker VM's disk.
- The API has no login and will fetch any URL it is given.
- `/stats` scans every job key, so it gets slower as jobs pile up.
