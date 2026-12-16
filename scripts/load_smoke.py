"""Bounded sequential policy exercise, not a capacity benchmark."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sample.policy import can_approve  # noqa: E402


def main():
    actor = {"role": "manager", "tenant": "alpha"}
    accepted = 0
    for index in range(1000):
        tenant = "alpha" if index % 2 == 0 else "beta"
        request = {"tenant": tenant, "status": "pending", "amount": 10}
        allowed = can_approve(actor, request)
        if allowed != (tenant == "alpha"):
            raise ValueError(f"incorrect decision at item {index}")
        accepted += allowed
    print(f"1000 sequential decisions: {accepted} allowed, {1000 - accepted} denied")
    print("No HTTP traffic, persistent effects, throughput target or concurrency claim.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
