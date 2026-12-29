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
    if s["waiting"] == 0 and s["processing"] == 0:
        break
    time.sleep(2)

print("seconds:", round(time.time() - start))
print("done:", s["done"] - before["done"], "failed:", s["failed"] - before["failed"])
