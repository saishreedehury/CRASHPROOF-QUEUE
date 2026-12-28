import os
import time
import redis

r = redis.Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True)

# Move the job back in one step, only if it is still in "processing"
requeue = r.register_script("""
if redis.call('LREM', KEYS[1], 1, ARGV[1]) == 1 then
  redis.call('RPUSH', KEYS[2], ARGV[1])
  redis.call('HSET', KEYS[3], 'status', 'queued')
  return 1
end
return 0
""")

suspects = set()
print("Supervisor ready", flush=True)
while True:
    silent = set()
    for job_id in r.lrange("processing", 0, -1):
        if r.exists(f"heartbeat:{job_id}"):
            continue
        if job_id not in suspects:
            silent.add(job_id)  # give it one more check
            continue
        key = f"job:{job_id}"
        if r.hget(key, "status") in ("done", "failed"):
            r.lrem("processing", 1, job_id)
        elif requeue(keys=["processing", "jobs", key], args=[job_id]):
            print(f"Requeued {job_id}", flush=True)
    suspects = silent
    time.sleep(5)
