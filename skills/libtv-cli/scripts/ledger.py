"""Local append-only budget ledger. Read one JSON event from stdin. Never submit a job."""
from datetime import date
from decimal import Decimal, Inexact, getcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

# Never round a debit or a reservation down to fit a limit.
getcontext().traps[Inexact] = True


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def decode(raw):
    data = json.loads(raw, parse_float=Decimal, object_pairs_hook=unique_keys)
    if not isinstance(data, dict):
        raise ValueError("expected object")
    return data


def encode(row):
    # Ledger events and responses are flat. Preserve decimal amounts as JSON numbers.
    def value(item):
        return str(item) if isinstance(item, Decimal) else json.dumps(item, allow_nan=False)
    return ("{" + ",".join(json.dumps(k) + ":" + value(row[k]) for k in sorted(row)) + "}").encode()


def amount(value, code):
    if type(value) not in (int, Decimal) or value < 0:
        raise SystemExit(code)
    return Decimal(value)


def fingerprint(identity):
    if not isinstance(identity, str) or not identity.strip():
        raise SystemExit("INVALID_INPUT")
    return hashlib.sha256(identity.encode()).hexdigest()


class Budget:
    def __init__(self, today):
        self.today = today
        self.charged = self.reserved = Decimal(0)
        self.attempts = {}
        self.active = {}

    def apply(self, row, limit=None):
        event = row["event"]
        attempt = row["attemptId"]
        day = date.fromisoformat(row["day"])
        if day > self.today or str(uuid.UUID(attempt)) != attempt:
            raise SystemExit("INVALID_EVENT")
        if event == "reserve":
            key = fingerprint(row["inputId"])
            estimate = amount(row.get("estimate"), "UNKNOWN_QUOTE")
            if attempt in self.attempts or key != row["fingerprint"]:
                raise SystemExit("INVALID_EVENT")
            if key in self.active:
                prior = self.attempts[self.active[key]]
                raise SystemExit("UNKNOWN_RECEIPT" if prior["event"] == "unknown" else "IN_FLIGHT")
            if limit is not None and self.charged + self.reserved + estimate > limit:
                raise SystemExit("BUDGET_EXCEEDED")
            self.active[key] = attempt
            self.reserved += estimate
        else:
            prior = self.attempts.get(attempt)
            if not prior or day < date.fromisoformat(prior["day"]):
                raise SystemExit("INVALID_ATTEMPT")
            if event == "pendingRefund" and prior["event"] == "charged":
                if amount(row.get("amount"), "INVALID_REFUND") > prior["amount"]:
                    raise SystemExit("INVALID_REFUND")
                # No credit until a refund actually arrives.
            elif event == "unknown" and prior["event"] == "reserve":
                row = {**prior, **row}
            elif event == "charged" and prior["event"] in ("reserve", "unknown"):
                paid = amount(row.get("amount"), "UNKNOWN_RECEIPT")
                del self.active[prior["fingerprint"]]
                self.reserved -= prior["estimate"]
                if day == self.today:
                    self.charged += paid
            else:
                raise SystemExit("INVALID_TRANSITION")
        self.attempts[attempt] = row


def lock(file):
    # Lock the ledger itself from before replay through fsync. Close releases the lock.
    file.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl
        fcntl.flock(file, fcntl.LOCK_EX)


def replay(file, budget):
    previous = b""
    for raw in file:
        try:
            row = decode(raw)
            digest = row.pop("digest")
            if (not raw.endswith(b"\n") or
                    hashlib.sha256(previous + encode(row)).hexdigest() != digest):
                raise ValueError("incomplete or damaged entry")
            budget.apply(row)
            previous = digest.encode()
        except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError, SystemExit):
            raise SystemExit("LEDGER_CORRUPT")
    return previous


def request(project, ledger, data):
    event = data["event"]
    fields = {"reserve": {"inputId", "estimate"}, "unknown": {"attemptId"},
              "charged": {"attemptId", "amount"}, "pendingRefund": {"attemptId", "amount"},
              "today": set()}
    if event not in fields or data.keys() - fields[event] - {"event"}:
        raise SystemExit("INVALID_EVENT")
    if project.resolve() == ledger.resolve() or (ledger.exists() and project.samefile(ledger)):
        raise SystemExit("LEDGER_PATH")
    if event == "today" and not ledger.exists():
        return dict(charged=0, reserved=0)
    with ledger.open("rb" if event == "today" else "a+b") as file:
        lock(file)
        budget = Budget(date.today())
        previous = replay(file, budget)
        if event == "today":
            return dict(charged=budget.charged, reserved=budget.reserved)
        row = dict(data, day=budget.today.isoformat())
        limit = None
        if event == "reserve":
            limit = amount(decode(project.read_bytes()).get("dailyLimit"), "UNKNOWN_LIMIT")
            row.update(attemptId=str(uuid.uuid4()), fingerprint=fingerprint(row.get("inputId")))
        budget.apply(row, limit)
        row["digest"] = hashlib.sha256(previous + encode(row)).hexdigest()
        record = encode(row) + b"\n"
        file.seek(0, os.SEEK_END)
        if os.write(file.fileno(), record) != len(record):
            raise SystemExit("LEDGER_IO")
        os.fsync(file.fileno())
        return dict(attemptId=row["attemptId"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python ledger.py project.json attempts.jsonl")
    try:
        response = request(Path(sys.argv[1]), Path(sys.argv[2]), decode(sys.stdin.read()))
        print(encode(response).decode())
    except OSError:
        sys.exit("LEDGER_IO")
    except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
        sys.exit("INVALID_EVENT")
