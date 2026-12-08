import hashlib
import hmac
import random

SECRET = b"whsec_demo"
RETRYABLE = {408, 429}


def sign(payload):
    return hmac.new(SECRET, payload, hashlib.sha256).hexdigest()


def is_retryable(status):
    return status in RETRYABLE or 500 <= status < 600


def backoff_delay(attempt, base=1.0, cap=30.0, retry_after=None, rand=random.random):
    delay = min(cap, base * (2 ** attempt))
    delay += rand() * delay * 0.1
    if retry_after is not None:
        delay = max(delay, float(retry_after))
    return delay