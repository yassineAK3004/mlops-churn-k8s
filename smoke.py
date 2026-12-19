"""Test HTTP du Service Kubernetes ou du conteneur local."""
import json
import sys
import time
from urllib.request import Request, urlopen

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:30080"


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload else None
    request = Request(url + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=8) as response:
        result = json.load(response)
    print(path, result)
    return result


for attempt in range(30):
    try:
        startup = call("/startup")
        break
    except OSError:
        if attempt == 29:
            raise
        time.sleep(2)

model = startup["current_model"]
assert model and startup["status"] == "ok"
assert call("/health") == {"status": "ok", "current_model": model}
assert call("/ready") == {"status": "ready", "current_model": model}
for name, months, complaints, minutes in [
    ("req-safe", 48, 0, 60),
    ("req-medium", 24, 2, 35),
    ("req-risk", 2, 6, 10),
]:
    result = call("/predict", dict(tenure_months=months, num_complaints=complaints,
                  avg_session_minutes=minutes, plan_type="premium", region="EU",
                  request_id=name))
    assert result["request_id"] == name and result["model_version"] == model
    assert result["prediction"] in (0, 1) and 0 <= result["probability"] <= 1
