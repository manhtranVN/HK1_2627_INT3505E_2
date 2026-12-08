import json
import time
import urllib.error
import urllib.request
import uuid

from flask import Flask, request

from resilience import backoff_delay, is_retryable, sign

app = Flask(__name__)

PAYMENTS = {}
IDEMPOTENCY = {}
WEBHOOKS = []


def http_transport(url, payload, headers):
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers)
    except Exception:
        return 503, {}


TRANSPORT = http_transport


def deliver(event, url, transport=None, sleep=time.sleep, max_attempts=4, base=0.05):
    transport = transport or TRANSPORT
    payload = json.dumps(event).encode()
    headers = {"Content-Type": "application/json", "X-Webhook-Signature": sign(payload)}
    for attempt in range(max_attempts):
        status, resp_headers = transport(url, payload, headers)
        if 200 <= status < 300:
            return True, attempt + 1
        if not is_retryable(status):
            return False, attempt + 1
        if attempt + 1 < max_attempts:
            sleep(backoff_delay(attempt, base=base,
                                retry_after=resp_headers.get("Retry-After")))
    return False, max_attempts


@app.post("/webhooks")
def register_webhook():
    url = (request.get_json(silent=True) or {}).get("url")
    if not url:
        return {"error": "url is required"}, 400
    WEBHOOKS.append(url)
    return {"url": url}, 201


@app.post("/payments")
def create_payment():
    key = request.headers.get("Idempotency-Key")
    if key and key in IDEMPOTENCY:
        status, stored = IDEMPOTENCY[key]
        return stored, status
    body = request.get_json(silent=True) or {}
    pid = "p_" + str(len(PAYMENTS) + 1)
    PAYMENTS[pid] = {"id": pid, **body}
    event = {"id": "evt_" + uuid.uuid4().hex[:6], "type": "payment.paid",
             "data": {"payment": pid, "amount": body.get("amount", 0)}}
    for url in WEBHOOKS:
        deliver(event, url)
    resp = {"id": pid}
    if key:
        IDEMPOTENCY[key] = (201, resp)
    return resp, 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)