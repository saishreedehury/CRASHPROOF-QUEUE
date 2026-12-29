import io
import os
import socket
import threading
import time
import redis
import requests
from PIL import Image

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)
WORKER = f"{socket.gethostname()}:{os.getpid()}"
DELAY = float(os.getenv("JOB_DELAY", "0"))
MAX_TRIES = 3
REPORT_SECONDS = float(os.getenv("REPORT_SECONDS", "180"))

def heartbeat(job_id, stop):
    while not stop.wait(3):
        r.set(f"heartbeat:{job_id}", WORKER, ex=10)

def finish(job_id, fields=None, move_to=None):
    pipe = r.pipeline()  # all these steps happen together
    if fields:
        pipe.hset(f"job:{job_id}", mapping=fields)
    pipe.lrem("processing", 1, job_id)
    pipe.delete(f"heartbeat:{job_id}")
    if move_to:
        pipe.lpush(move_to, job_id)
    pipe.execute()

print("Worker ready", flush=True)
while True:
    job_id = r.blmove("jobs", "processing", 2, "RIGHT", "LEFT")
    if job_id is None:
        continue
    key = f"job:{job_id}"
    if r.hget(key, "status") == "done":  # already finished, don't redo it
        finish(job_id)
        continue
    tries = r.hincrby(key, "tries", 1)
    if tries > MAX_TRIES:
        finish(job_id, {"status": "dead"}, "dead")
        continue
    r.set(f"heartbeat:{job_id}", WORKER, ex=10)
    stop = threading.Event()
    beat = threading.Thread(target=heartbeat, args=(job_id, stop), daemon=True)
    beat.start()
    r.hset(key, mapping={"status": "running", "worker": WORKER})
    print(f"Started {job_id} try {tries}", flush=True)
    fields, move_to = {"status": "done"}, None
    try:
        time.sleep(DELAY)
        if r.hget(key, "type") == "report":
            time.sleep(REPORT_SECONDS)  # stands in for heavy work; the heartbeat keeps running
            r.set(f"report:{job_id}", f"Report for job {job_id}")
        else:
            res = requests.get(r.hget(key, "url"), timeout=20)
            res.raise_for_status()
            img = Image.open(io.BytesIO(res.content)).convert("RGB")
            img.thumbnail((200, 200))
            out = io.BytesIO()
            img.save(out, "JPEG")
            r.set(f"thumb:{job_id}", out.getvalue())  # one key per job, so a re-run overwrites it
    except Exception as e:
        again = tries < MAX_TRIES
        fields = {"status": "failed" if again else "dead", "error": str(e)}
        move_to = "jobs" if again else "dead"
    stop.set()
    beat.join()
    finish(job_id, fields, move_to)
    print(f"Finished {job_id}: {fields['status']}", flush=True)
