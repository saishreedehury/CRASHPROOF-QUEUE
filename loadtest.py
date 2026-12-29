import time
import requests

API = "http://localhost:8000"
before = requests.get(f"{API}/stats").json()
start = time.time()
for i in range(500):
    requests.post(f"{API}/jobs", params={"url": "https://picsum.photos/800"})
print("500 jobs sent")

while True:
    s = requests.get(f"{API}/stats").json()
    if s["queued"] == 0 and s["running"] == 0:
        break
    time.sleep(2)

seconds = time.time() - start
print("seconds:", round(seconds), "jobs per minute:", round(500 * 60 / seconds))
print("done:", s["done"] - before["done"], "dead:", s["dead"] - before["dead"])
