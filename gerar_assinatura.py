
import hashlib
import hmac
import json
from pathlib import Path

import httpx

env = Path(".env").read_text(encoding="utf-8")

secret = next(
    line.split("=", 1)[1].strip()
    for line in env.splitlines()
    if line.startswith("WEBHOOK_SECRET=")
)

payload = {
    "event_id": "evt_teste_004",
    "type": "payment.updated",
    "data": {
        "id": "payments_inexistente_999",
        "status": "approved",
    },
}

body = json.dumps(
    payload,
    separators=(",", ":"),
).encode("utf-8")

signature = hmac.new(
    secret.encode("utf-8"),
    body,
    hashlib.sha256,
).hexdigest()

response = httpx.post(
    "http://localhost:8000/webhooks/juntosefaz",
    content=body,
    headers={
        "Content-Type": "application/json",
        "X-Signature": f"sha256={signature}",
    },
)

print("HTTP:", response.status_code)
print("Resposta:", response.text)
