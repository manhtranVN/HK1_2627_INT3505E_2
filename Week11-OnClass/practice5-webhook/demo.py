import receiver
import sender


def main():
    merchant = receiver.app.test_client()

    def transport(url, payload, headers):
        resp = merchant.post("/notify", data=payload, headers=headers)
        return resp.status_code, dict(resp.headers)

    sender.TRANSPORT = transport
    gateway = sender.app.test_client()

    merchant.post("/control/fail", json={"times": 1})
    gateway.post("/webhooks", json={"url": "http://merchant/notify"})

    first = gateway.post("/payments", json={"amount": 120000},
                         headers={"Idempotency-Key": "pay_8f2a"})
    print("payment created:", first.get_json())
    print("ledger after first-send failure + retry:", merchant.get("/ledger").get_json())

    event = receiver.LEDGER[0]
    ok, attempts = sender.deliver(event, "http://merchant/notify", transport=transport)
    print("duplicate delivery accepted:", ok, "attempts:", attempts)
    print("ledger after duplicate (dedup):", merchant.get("/ledger").get_json())

    repeat = gateway.post("/payments", json={"amount": 120000},
                          headers={"Idempotency-Key": "pay_8f2a"})
    print("repeat same Idempotency-Key:", repeat.get_json())
    print("ledger unchanged:", merchant.get("/ledger").get_json())


if __name__ == "__main__":
    main()