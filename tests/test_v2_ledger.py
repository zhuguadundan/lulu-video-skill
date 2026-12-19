"""Local-only event contract. Every request starts a fresh production process."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import hashlib
import json

from offline import OfflineCase


class Ledger(OfflineCase):
    def setUp(self):
        super().setUp()
        self.project = self.work / "project.json"
        self.project.write_text('{"dailyLimit":100,"revision":1}', encoding="utf-8")
        self.ledger = self.work / "attempts.jsonl"

    def request(self, event, **fields):
        data = json.dumps(dict(event=event, **fields))
        return self.script("ledger.py", self.project, self.ledger, stdin=data)

    def append(self, event, **fields):
        previous = self.ledger.read_bytes() if self.ledger.exists() else b""
        result = self.request(event, **fields)
        self.assertEqual(result.returncode, 0, result.stderr)
        current = self.ledger.read_bytes()
        self.assertTrue(current.startswith(previous), "已落盘事件被改写")
        self.assertTrue(current.endswith(b"\n"))
        row, = current[len(previous):].splitlines()
        record = json.loads(row)
        for key, value in dict(event=event, **fields).items():
            self.assertEqual(record[key], value)
        self.assertTrue(record["attemptId"])
        self.assertEqual(json.loads(result.stdout)["attemptId"], record["attemptId"])
        return record["attemptId"]

    def reserve(self, identity, estimate):
        return self.append("reserve", inputId=identity, estimate=estimate)

    def charge(self, identity, estimate, paid):
        attempt = self.reserve(identity, estimate)
        self.append("charged", attemptId=attempt, amount=paid)
        return attempt

    def balances(self, charged, reserved):
        result = self.request("today")
        self.assertEqual(result.returncode, 0, result.stderr)
        totals = json.loads(result.stdout)
        self.assertEqual((totals["charged"], totals["reserved"]), (charged, reserved))

    def denied(self, identity, estimate, code="BUDGET_EXCEEDED"):
        before = self.ledger.read_bytes()
        result = self.request("reserve", inputId=identity, estimate=estimate)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), code)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_paid_plus_in_flight(self):
        self.charge("A", 65, 60)
        self.reserve("B", 30)
        self.balances(60, 30)
        self.denied("C", 20)
        self.reserve("C", 10)
        self.balances(60, 40)

    def test_pending_refund_is_not_credit(self):
        attempt = self.charge("A", 60, 60)
        self.append("pendingRefund", attemptId=attempt, amount=30)
        self.balances(60, 0)
        self.denied("B", 50)
        self.reserve("B", 40)

    def test_unknown_blocks_duplicate(self):
        attempt = self.reserve("A", 20)
        self.append("unknown", attemptId=attempt)
        self.denied("A", 20, "UNKNOWN_RECEIPT")
        self.reserve("B", 20)
        self.balances(0, 40)

    def test_project_rollback(self):
        original = self.project.read_bytes()
        self.project.write_text('{"dailyLimit":100,"revision":2}', encoding="utf-8")
        self.charge("A", 60, 60)
        self.balances(60, 0)
        history = self.ledger.read_bytes()
        self.project.write_bytes(original)
        self.balances(60, 0)
        self.assertEqual(self.ledger.read_bytes(), history)
        self.denied("B", 50)

    def test_redraw_needs_new_attempt_and_budget(self):
        first = self.charge("A", 40, 40)
        second = self.charge("A", 40, 40)
        self.assertNotEqual(first, second)
        self.balances(80, 0)
        self.denied("A", 40)

    def limits(self, **limits):
        self.project.write_text(json.dumps(dict(dailyLimit=100, **limits)), encoding="utf-8")

    def test_per_attempt_and_invalid_limits(self):
        self.limits(perAttemptLimit=0.3)
        self.reserve("A", 0.3)
        self.denied("B", 0.301)
        for key, value in (("perAttemptLimit", -1), ("totalLimit", None),
                           ("maxAttempts", True), ("maxAttempts", 1.5)):
            self.limits(**{key: value})
            self.denied("B", 0, "UNKNOWN_LIMIT")

    def test_cross_day_total_and_retries(self):
        self.limits(totalLimit=70, maxAttempts=3)
        self.charge("A", 60, 50)
        self.reserve("B", 10)
        # Recreate yesterday's complete hash chain without changing the system clock.
        previous = ""
        rows = self.ledger.read_text().splitlines()
        with self.ledger.open("wb") as file:
            for raw in rows:
                row = json.loads(raw)
                row.pop("digest")
                row["day"] = (date.today() - timedelta(days=1)).isoformat()
                payload = json.dumps(row, sort_keys=True, separators=(",", ":"))
                previous = hashlib.sha256((previous + payload).encode()).hexdigest()
                file.write(json.dumps(dict(row, digest=previous)).encode() + b"\n")
        self.balances(0, 10)
        self.denied("A", 11)
        self.charge("A", 10, 0)
        self.denied("A", 0)
        totals = json.loads(self.request("today").stdout)
        self.assertEqual((totals["totalCharged"], totals["attempts"]), (50, 3))

    def test_estimates_hold_until_confirmed(self):
        self.limits(totalLimit=80)
        first = self.reserve("A", 40)
        self.append("unknown", attemptId=first)
        self.append("estimated", attemptId=first, amount=30)
        second = self.reserve("B", 20)
        self.append("estimatedCharge", attemptId=second, amount=35)
        self.balances(0, 75)
        self.assertEqual(json.loads(self.request("today").stdout)["estimatedCharge"], 65)
        self.denied("A", 1, "IN_FLIGHT")
        self.denied("C", 6)
        self.append("actual", attemptId=first, amount=25)
        self.balances(25, 35)
        self.append("charged", attemptId=second, amount=20)
        self.assertEqual(json.loads(self.request("today").stdout)["estimatedCharge"], 0)
        self.reserve("A", 35)
        self.balances(45, 35)

    def test_excess_actual_and_duplicate_settlement(self):
        self.limits(perAttemptLimit=10, totalLimit=30)
        attempt = self.reserve("A", 10)
        self.append("actual", attemptId=attempt, amount=110)
        self.balances(110, 0)
        self.denied("B", 0)
        before = self.ledger.read_bytes()
        for event in ("charged", "estimated", "actual"):
            result = self.request(event, attemptId=attempt, amount=0)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr.strip(), "INVALID_TRANSITION")
        self.assertEqual(before, self.ledger.read_bytes())

    def test_last_attempt_serialized(self):
        self.limits(maxAttempts=1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda name: self.request("reserve", inputId=name, estimate=10), "AB"))
        self.assertCountEqual([r.stderr.strip() for r in results], ["", "BUDGET_EXCEEDED"])
        self.balances(0, 10)
