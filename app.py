import os
import uuid
import redis
from fastapi import FastAPI, HTTPException, Response

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)
raw = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"))
app = FastAPI()

@app.post("/jobs")
def submit(url: str = "", type: str = "thumbnail"):
    if type not in ("thumbnail", "report") or (type == "thumbnail" and not url):
        raise HTTPException(400, "send url=<image url>, or type=report")
    job_id = uuid.uuid4().hex
    r.hset(f"job:{job_id}", mapping={"status": "queued", "type": type, "url": url})
    r.lpush("jobs", job_id)
    return {"id": job_id}

@app.get("/jobs/{job_id}")
def status(job_id: str):
    return r.hgetall(f"job:{job_id}")

@app.get("/jobs/{job_id}/thumbnail")
def thumbnail(job_id: str):
    data = raw.get(f"thumb:{job_id}")
    if data is None:
        raise HTTPException(404, "no thumbnail")
    return Response(data, media_type="image/jpeg")

from fastapi.responses import HTMLResponse

@app.get("/stats")
def stats():
    # read the queues first, so a job finishing meanwhile is still counted below
    queued, running_ids = r.llen("jobs"), r.lrange("processing", 0, -1)
    counts = {"done": 0, "failed": 0}
    for key in r.scan_iter("job:*", count=500):
        status = r.hget(key, "status")
        if status in counts:
            counts[status] += 1
    running = [{"job": i, "type": r.hget(f"job:{i}", "type"), "worker": r.hget(f"job:{i}", "worker")}
               for i in running_ids]
    return {"queued": queued, "running": len(running_ids), **counts,
            "dead": r.llen("dead"), "workers": running}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <body style="font-family:sans-serif;padding:30px">
    <h1>CrashProof Job Queue</h1>
    <table id="t" border="1" cellpadding="10" style="border-collapse:collapse;font-size:20px"></table>
    <h2>Who is running what</h2>
    <table id="w" border="1" cellpadding="8" style="border-collapse:collapse"></table>
    <script>
    async function load() {
      const data = await (await fetch('/stats')).json();
      document.getElementById('t').innerHTML = ['queued','running','done','failed','dead']
        .map(n => `<tr><td>${n}</td><td>${data[n]}</td></tr>`).join('');
      document.getElementById('w').innerHTML = '<tr><th>worker</th><th>job</th><th>type</th></tr>' +
        data.workers.map(j => `<tr><td>${j.worker ?? '-'}</td><td>${j.job}</td><td>${j.type ?? '-'}</td></tr>`).join('');
    }
    load(); setInterval(load, 2000);
    </script></body>
    """
