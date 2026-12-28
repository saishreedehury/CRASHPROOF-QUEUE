import os
import uuid
import redis
from fastapi import FastAPI

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)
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

from fastapi.responses import HTMLResponse

@app.get("/stats")
def stats():
    counts = {"done": 0, "failed": 0}
    for key in r.scan_iter("job:*", count=500):
        status = r.hget(key, "status")
        if status in counts:
            counts[status] += 1
    busy = [r.get(k) for k in r.scan_iter("heartbeat:*")]
    return {"waiting": r.llen("jobs"), "processing": r.llen("processing"),
            **counts, "dead_list": r.llen("dead"), "busy_workers": busy}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <body style="font-family:sans-serif;padding:30px">
    <h1>CrashProof Job Queue</h1>
    <table id="t" border="1" cellpadding="10" style="border-collapse:collapse;font-size:20px"></table>
    <script>
    async function load() {
      const data = await (await fetch('/stats')).json();
      document.getElementById('t').innerHTML = Object.entries(data)
        .map(([name, value]) => `<tr><td>${name}</td><td>${value}</td></tr>`).join('');
    }
    load(); setInterval(load, 2000);
    </script></body>
    """
