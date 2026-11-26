"""Integration tests against real Redis; remove only this run's unique keys."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import logging
import unittest
from unittest.mock import patch
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from app import auth, cost_guard, main, rate_limiter
from app.config import settings
from app.redis_client import r


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.prefix = "cp5-test-" + uuid.uuid4().hex
        self.config = replace(settings, redis_key_prefix=self.prefix,
                              rate_limit_per_minute=5, daily_budget_usd=0.000003)
        self.patches = [patch.object(module, "settings", self.config)
                        for module in (rate_limiter, cost_guard)]
        for item in self.patches:
            item.start()
        r.ping()

    def tearDown(self):
        keys = list(r.scan_iter(match=self.prefix + ":*"))
        if keys:
            r.delete(*keys)
        for item in reversed(self.patches):
            item.stop()

    def parallel(self, action):
        def call(_):
            try:
                action()
                return 200
            except HTTPException as error:
                if error.status_code == 429:
                    self.assertGreaterEqual(int(error.headers["Retry-After"]), 1)
                return error.status_code
        with ThreadPoolExecutor(max_workers=20) as pool:
            return list(pool.map(call, range(50)))

    def test_rate_limit_is_atomic_and_hides_key(self):
        secret = uuid.uuid4().hex
        statuses = self.parallel(lambda: rate_limiter.check_rate_limit(secret))
        self.assertEqual(statuses.count(200), 5)
        self.assertEqual(statuses.count(429), 45)
        keys = list(r.scan_iter(match=self.prefix + ":*"))
        self.assertEqual(len(keys), 1)
        self.assertNotIn(secret, keys[0])

    def test_shared_budget_is_atomic(self):
        statuses = self.parallel(lambda: cost_guard.check_budget(1, 1))
        self.assertEqual(statuses.count(200), 4)
        self.assertEqual(statuses.count(402), 46)
        key = next(r.scan_iter(match=self.prefix + ":*"))
        self.assertEqual(int(r.get(key)), 3000)

    def test_settlement_and_failure_refund(self):
        with patch.object(cost_guard, "settings", replace(self.config, daily_budget_usd=1)):
            reservation = cost_guard.check_budget(1, 100)
            actual = cost_guard.record_cost(1, 1, reservation)
            self.assertEqual(actual, 0.00000075)
            self.assertEqual(int(r.get(reservation.key)), 750)
            second = cost_guard.check_budget(2, 100)
            cost_guard.release_budget(second)
            self.assertEqual(int(r.get(reservation.key)), 750)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.secret = uuid.uuid4().hex
        self.key_patch = patch.object(auth, "settings", replace(settings, agent_api_key=self.secret))
        self.key_patch.start()
        self.client = TestClient(main.app, raise_server_exceptions=False)

    def tearDown(self):
        self.client.close()
        self.key_patch.stop()

    def test_invalid_input_and_credentials(self):
        for headers in ({}, {"X-API-Key": "wrong"}):
            self.assertEqual(self.client.post("/ask", json={"question": "hello"}, headers=headers).status_code, 401)
        headers = {"X-API-Key": self.secret}
        for question in ("", "   ", "x" * 2001):
            self.assertEqual(self.client.post("/ask", json={"question": question}, headers=headers).status_code, 422)
        self.assertEqual(self.client.post("/ask", content="{", headers={**headers, "Content-Type": "application/json"}).status_code, 422)

    def test_redis_failure_blocks_llm(self):
        with patch.object(main, "check_rate_limit", side_effect=ConnectionError("unavailable")), patch.object(main, "llm_ask") as llm:
            response = self.client.post("/ask", json={"question": "hello"}, headers={"X-API-Key": self.secret})
            self.assertEqual(response.status_code, 503)
            llm.assert_not_called()
            self.assertNotIn(self.secret, response.text)

    def test_json_log_escapes_quotes_and_newlines(self):
        record = logging.LogRecord("test", logging.INFO, "", 0, 'quote " and\nnewline', (), None)
        output = main.JsonFormatter().format(record)
        self.assertEqual(len(output.splitlines()), 1)
        self.assertEqual(json.loads(output)["event"], record.msg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
