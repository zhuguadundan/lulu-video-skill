"""Local-only event contract. Every request starts a fresh production process."""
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
