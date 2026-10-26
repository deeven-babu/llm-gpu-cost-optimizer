"""Final live verification: simple + complex prompts through the app."""
import json
import sys
import time

import requests

BASE = "http://127.0.0.1:5000"
s = requests.Session()

r = s.post(
    f"{BASE}/login",
    data={"username": "manager", "password": "manager123"},
    allow_redirects=False,
    timeout=10,
)
print("login:", r.status_code)

CASES = [
    ("simple", "Name one primary color. One word answer.", 40),
    ("complex_fibonacci",
     "Write a Python function that calculates Fibonacci numbers "
     "and explain its time complexity.",
     50),
]

failures = 0
for label, prompt, quality in CASES:
    t0 = time.time()
    r = s.post(
        f"{BASE}/api/optimize",
        json={"prompt": prompt, "required_quality": quality},
        timeout=700,
    )
    dt = time.time() - t0
    payload = r.json()
    routing = payload.get("routing") or {}
    summary = {
        "case": label,
        "status": r.status_code,
        "seconds": round(dt, 1),
        "success": payload.get("success"),
        "error": payload.get("error"),
        "model": routing.get("ollama_model"),
        "response_preview": (payload.get("response") or "")[:150],
    }
    print(json.dumps(summary, indent=2))
    if not payload.get("success"):
        failures += 1

print("RESULT:", "ALL_OK" if failures == 0 else f"{failures} FAILURES")
sys.exit(1 if failures else 0)

