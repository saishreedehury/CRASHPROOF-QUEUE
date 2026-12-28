import io
import os
import redis
import requests
from PIL import Image

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)
os.makedirs("thumbnails", exist_ok=True)
print("Worker ready", flush=True)

while True:
    job_id = r.blmove("jobs", "processing", 2, "RIGHT", "LEFT")
    if job_id is None:
        continue
    key = f"job:{job_id}"
    r.hset(key, "status", "running")
    try:
        res = requests.get(r.hget(key, "url"), timeout=20)
        res.raise_for_status()
        img = Image.open(io.BytesIO(res.content)).convert("RGB")
        img.thumbnail((200, 200))
        img.save(f"thumbnails/{job_id}.jpg")
        r.hset(key, "status", "done")
    except Exception as e:
        r.hset(key, mapping={"status": "failed", "error": str(e)})
    r.lrem("processing", 1, job_id)
