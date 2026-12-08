import json

from flask import Flask, request

from resilience import sign

app = Flask(__name__)

PROCESSED = set()
LEDGER = []
FAIL_TIMES = 0


@app.post("/control/fail")
def set_fail():
    global FAIL_TIMES
    FAIL_TIMES = (request.get_json(silent=True) or {}).get("times", 0)
    return {"fail_times": FAIL_TIMES}


@app.post("/notify")
def notify():
    global FAIL_TIMES
    raw = request.get_data()
    if request.headers.get("X-Webhook-Signature") != sign(raw):
        return {"error": "bad signature"}, 401
    if FAIL_TIMES > 0:
        FAIL_TIMES -= 1
        return {"error": "receiver down"}, 500
    event = json.loads(raw)
    eid = event["id"]
    if eid in PROCESSED:
        return {"duplicate": True}, 200
    PROCESSED.add(eid)
    LEDGER.append(event)
    return {"processed": True}, 200


@app.get("/ledger")
def ledger():
    return {"processed": [e["id"] for e in LEDGER],
            "revenue": sum(e["data"].get("amount", 0) for e in LEDGER)}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001)