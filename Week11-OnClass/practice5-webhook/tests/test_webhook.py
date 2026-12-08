import importlib

import pytest

import resilience


@pytest.fixture
def mods():
    import receiver
    import sender

    return importlib.reload(sender), importlib.reload(receiver)


def wire(sender, receiver):
    client = receiver.app.test_client()

    def transport(url, payload, headers):
        resp = client.post("/notify", data=payload, headers=headers)
        return resp.status_code, dict(resp.headers)

    sender.TRANSPORT = transport
    return client, transport


def test_idempotency_key_reuses_result(mods):
    sender, receiver = mods
    client, _ = wire(sender, receiver)
    gateway = sender.app.test_client()
    gateway.post("/webhooks", json={"url": "http://m/notify"})
    a = gateway.post("/payments", json={"amount": 100},
                     headers={"Idempotency-Key": "pay_8f2a"})
    b = gateway.post("/payments", json={"amount": 100},
                     headers={"Idempotency-Key": "pay_8f2a"})
    assert a.status_code == b.status_code == 201
    assert a.get_json()["id"] == b.get_json()["id"] == "p_1"
    assert len(sender.PAYMENTS) == 1
    assert len(client.get("/ledger").get_json()["processed"]) == 1


def test_first_send_down_then_retry_processes_once(mods):
    sender, receiver = mods
    client, transport = wire(sender, receiver)
    client.post("/control/fail", json={"times": 1})
    event = {"id": "evt_1", "type": "payment.paid", "data": {"amount": 5}}
    ok, attempts = sender.deliver(event, "http://m/notify", transport=transport)
    assert ok and attempts == 2
    assert client.get("/ledger").get_json()["processed"] == ["evt_1"]


def test_duplicate_delivery_dedup_by_event_id(mods):
    sender, receiver = mods
    client, transport = wire(sender, receiver)
    event = {"id": "evt_2", "type": "payment.paid", "data": {"amount": 7}}
    sender.deliver(event, "http://m/notify", transport=transport)
    ok, attempts = sender.deliver(event, "http://m/notify", transport=transport)
    assert ok and attempts == 1
    ledger = client.get("/ledger").get_json()
    assert ledger["processed"] == ["evt_2"]
    assert ledger["revenue"] == 7


def test_bad_signature_rejected(mods):
    sender, receiver = mods
    client, _ = wire(sender, receiver)

    def unsigned(url, payload, headers):
        resp = client.post("/notify", data=payload,
                           headers={"Content-Type": "application/json"})
        return resp.status_code, dict(resp.headers)

    event = {"id": "evt_3", "type": "payment.paid", "data": {"amount": 1}}
    ok, attempts = sender.deliver(event, "http://m/notify", transport=unsigned)
    assert not ok and attempts == 1
    assert client.get("/ledger").get_json()["processed"] == []


def test_non_retryable_not_retried(mods):
    sender, _ = mods
    ok, attempts = sender.deliver({"id": "e"}, "http://m/notify",
                                  transport=lambda *a: (400, {}), sleep=lambda s: None)
    assert not ok and attempts == 1


def test_retryable_exhausts_attempt_cap(mods):
    sender, _ = mods
    sleeps = []
    ok, attempts = sender.deliver({"id": "e"}, "http://m/notify",
                                  transport=lambda *a: (503, {}), sleep=sleeps.append)
    assert not ok and attempts == 4
    assert len(sleeps) == 3


def test_retry_after_respected(mods):
    sender, _ = mods
    sleeps = []
    sender.deliver({"id": "e"}, "http://m/notify",
                   transport=lambda *a: (503, {"Retry-After": "2"}), sleep=sleeps.append)
    assert sleeps[0] >= 2


def test_backoff_exponential_with_jitter_and_retry_after():
    d0 = resilience.backoff_delay(0, base=1, rand=lambda: 0.5)
    d1 = resilience.backoff_delay(1, base=1, rand=lambda: 0.5)
    d2 = resilience.backoff_delay(2, base=1, rand=lambda: 0.5)
    assert d0 < d1 < d2
    assert d0 == pytest.approx(1.05)
    assert resilience.backoff_delay(0, base=1, retry_after=10, rand=lambda: 0) == 10