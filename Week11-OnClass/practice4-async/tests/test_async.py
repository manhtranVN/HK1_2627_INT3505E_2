import importlib
import time

import pytest


@pytest.fixture
def mod():
    import app

    return importlib.reload(app)


def wait_succeeded(client, oid, timeout=3):
    deadline = time.time() + timeout
    while time.time() < deadline:
        op = client.get(f"/operations/{oid}").get_json()
        if op["status"] in ("succeeded", "failed"):
            return op
        time.sleep(0.02)
    raise AssertionError("operation did not finish in time")


def test_export_accepted_202_queued(mod):
    resp = mod.app.test_client().post(
        "/exports", json={"dataset": "orders", "since": "2026-01-01"}
    )
    assert resp.status_code == 202
    body = resp.get_json()
    assert body["status"] == "queued"
    assert body["id"].startswith("op_")


def test_operation_poll_reaches_succeeded_with_result(mod):
    client = mod.app.test_client()
    oid = client.post("/exports", json={"dataset": "orders"}).get_json()["id"]
    op = wait_succeeded(client, oid)
    assert op["status"] == "succeeded"
    assert op["result"]["url"].endswith(f"{oid}.csv")


def test_unknown_operation_404(mod):
    assert mod.app.test_client().get("/operations/op_nope").status_code == 404


def test_job_create_enabled_with_schedule(mod):
    resp = mod.app.test_client().post(
        "/jobs", json={"spec": {"type": "report"}, "schedule": "0 2 * * SUN"}
    )
    assert resp.status_code == 201
    job = resp.get_json()
    assert job["state"] == "enabled"
    assert job["schedule"] == "0 2 * * SUN"


def test_job_patch_disable(mod):
    client = mod.app.test_client()
    jid = client.post("/jobs", json={"spec": {"type": "report"}}).get_json()["id"]
    resp = client.patch(f"/jobs/{jid}", json={"state": "disabled"})
    assert resp.get_json()["state"] == "disabled"


def test_each_run_own_operation(mod):
    client = mod.app.test_client()
    jid = client.post("/jobs", json={"spec": {"type": "report"}}).get_json()["id"]
    a = client.post(f"/jobs/{jid}:run").get_json()["id"]
    b = client.post(f"/jobs/{jid}:run").get_json()["id"]
    assert a != b
    runs = client.get(f"/jobs/{jid}/runs").get_json()["runs"]
    assert runs == [a, b]
    assert wait_succeeded(client, a)["status"] == "succeeded"
    assert wait_succeeded(client, b)["status"] == "succeeded"