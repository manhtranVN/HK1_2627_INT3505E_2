import threading
import time
import uuid

from flask import Flask, request

app = Flask(__name__)

OPERATIONS = {}
JOBS = {}
JOB_RUNS = {}


def start_operation(job=None):
    oid = "op_" + uuid.uuid4().hex[:4]
    op = {"id": oid, "status": "queued", "job": job, "result": None}
    OPERATIONS[oid] = op

    def work():
        time.sleep(0.05)
        op["status"] = "running"
        time.sleep(0.05)
        op["status"] = "succeeded"
        op["result"] = {"url": f"https://example.org/exports/{oid}.csv"}

    threading.Thread(target=work, daemon=True).start()
    return op


@app.post("/exports")
def create_export():
    body = request.get_json(silent=True) or {}
    if not body.get("dataset"):
        return {"error": "dataset is required"}, 400
    op = start_operation()
    return {"id": op["id"], "status": op["status"]}, 202


@app.get("/operations/<oid>")
def get_operation(oid):
    op = OPERATIONS.get(oid)
    if op is None:
        return {"error": "operation not found"}, 404
    return op


@app.post("/jobs")
def create_job():
    body = request.get_json(silent=True) or {}
    if not isinstance(body.get("spec"), dict):
        return {"error": "spec is required"}, 400
    jid = "job_" + uuid.uuid4().hex[:4]
    job = {"id": jid, "spec": body["spec"],
           "schedule": body.get("schedule"), "state": "enabled"}
    JOBS[jid] = job
    JOB_RUNS[jid] = []
    return job, 201


@app.get("/jobs/<jid>")
def get_job(jid):
    job = JOBS.get(jid)
    if job is None:
        return {"error": "job not found"}, 404
    return job


@app.patch("/jobs/<jid>")
def patch_job(jid):
    job = JOBS.get(jid)
    if job is None:
        return {"error": "job not found"}, 404
    body = request.get_json(silent=True) or {}
    if "state" in body:
        job["state"] = body["state"]
    if "schedule" in body:
        job["schedule"] = body["schedule"]
    return job


@app.post("/jobs/<jid>:run")
def run_job(jid):
    if jid not in JOBS:
        return {"error": "job not found"}, 404
    op = start_operation(job=jid)
    JOB_RUNS[jid].append(op["id"])
    return {"id": op["id"], "status": op["status"], "job": jid}, 202


@app.get("/jobs/<jid>/runs")
def list_runs(jid):
    if jid not in JOBS:
        return {"error": "job not found"}, 404
    return {"runs": JOB_RUNS[jid]}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)