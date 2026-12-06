"""Short-lived, single-use approvals bound to an immutable plan fingerprint."""

import hashlib
import json
import secrets
import time


class ConfirmedPlans:
    def __init__(self):
        self.pending = {}

    @staticmethod
    def fingerprint(snapshot):
        return hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    def issue(self, snapshot):
        now = time.monotonic()
        self.pending = {token: item for token, item in self.pending.items() if item[0] > now}
        if len(self.pending) >= 64:
            raise ValueError('Too many pending confirmations. Wait for old plans to expire.')
        token = secrets.token_urlsafe(32)
        self.pending[token] = (now + 120, self.fingerprint(snapshot))
        return token

    def consume(self, token, snapshot):
        item = self.pending.pop(token, None)
        if not item or item[0] <= time.monotonic() or item[1] != self.fingerprint(snapshot):
            raise ValueError('The flash plan expired or changed. Review and confirm a fresh plan.')
