import uuid
import redis
from fastapi import FastAPI

r = redis.Redis(decode_responses=True)
app = FastAPI()

@app.post("/jobs")
def submit(url: str):
    job_id = uuid.uuid4().hex
    r.hset(f"job:{job_id}", mapping={"status": "queued", "url": url})
    r.lpush("jobs", job_id)
    return {"id": job_id}

@app.get("/jobs/{job_id}")
def status(job_id: str):
    return r.hgetall(f"job:{job_id}")
