import io
import os
import socket
import threading
import time
import redis
import requests
from PIL import Image

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)
os.makedirs("thumbnails", exist_ok=True)
WORKER = f"{socket.gethostname()}:{os.getpid()}"
DELAY = float(os.getenv("JOB_DELAY", "0"))

def heartbeat(job_id, stop):
    while not stop.wait(3):
        r.set(f"heartbeat:{job_id}", WORKER, ex=10)

print("Worker ready", flush=True)
while True:
    job_id = r.blmove("jobs", "processing", 2, "RIGHT", "LEFT")
    if job_id is None:
        continue
    key = f"job:{job_id}"
    r.set(f"heartbeat:{job_id}", WORKER, ex=10)
    stop = threading.Event()
    threading.Thread(target=heartbeat, args=(job_id, stop), daemon=True).start()
    r.hset(key, mapping={"status": "running", "worker": WORKER})
    print(f"Started {job_id}", flush=True)
    try:
        time.sleep(DELAY)
        res = requests.get(r.hget(key, "url"), timeout=20)
        res.raise_for_status()
        img = Image.open(io.BytesIO(res.content)).convert("RGB")
        img.thumbnail((200, 200))
        img.save(f"thumbnails/{job_id}.jpg")
        r.hset(key, "status", "done")
    except Exception as e:
        r.hset(key, mapping={"status": "failed", "error": str(e)})
    stop.set()
    r.lrem("processing", 1, job_id)
    r.delete(f"heartbeat:{job_id}")
    print(f"Finished {job_id}", flush=True)
