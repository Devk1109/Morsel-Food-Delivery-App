from dataclasses import dataclass
from datetime import UTC, timedelta
from typing import Protocol

from django.utils import timezone
from django.utils.dateparse import parse_datetime


class OrderRejected(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def now_order(scheduled_at):
    if scheduled_at is not None:
        raise OrderRejected("Remove the scheduled time for an immediate order.")
    return None


def scheduled_order(scheduled_at):
    try:
        value = parse_datetime(scheduled_at) if isinstance(scheduled_at, str) else None
    except ValueError:
        value = None
    if value is None or timezone.is_naive(value):
        raise OrderRejected("Choose a scheduled time with a time zone.")
    return value.astimezone(UTC)


ORDER_FACTORIES = {"now": now_order, "scheduled": scheduled_order}


def validate_schedule(scheduled_at):
    now = timezone.now()
    if scheduled_at is not None and not now < scheduled_at <= now + timedelta(days=7):
        raise OrderRejected("Choose a future time within the next seven days.")


class PaymentStrategy(Protocol):
    def pay(self, amount: int) -> dict: ...


@dataclass(frozen=True)
class DemoPayment:
    method: str
    label: str

    def pay(self, amount):
        return {
            "method": self.method,
            "label": self.label,
            "status": "simulated",
            "amount": amount,
        }


PAYMENTS: dict[str, PaymentStrategy] = {
    method: DemoPayment(method, label)
    for method, label in [
        ("upi", "UPI"),
        ("card", "Credit card"),
        ("net_banking", "Net banking"),
    ]
}


def confirmation(order_id, fulfillment, scheduled_at):
    event = "scheduled" if scheduled_at else "placed"
    return f"Demo {fulfillment} order #{order_id} {event}."
