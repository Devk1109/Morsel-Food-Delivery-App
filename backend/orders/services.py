import hashlib
import json
from uuid import UUID

from django.db import transaction

from . import catalog
from .models import Order


from .policies import ORDER_FACTORIES, PAYMENTS, OrderRejected, validate_schedule


def place_order(visitor, payload):
    try:
        if not isinstance(payload, dict):
            raise TypeError
        request_id = UUID(payload["requestId"])
        restaurant_id = payload["restaurantId"]
        area = payload["area"]
        selections = payload["items"]
        address = payload.get("address", "")
        fulfillment = payload.get("fulfillment", "delivery")
        timing = payload.get("timing", "now")
        payment_method = payload.get("paymentMethod", "upi")
        factory = ORDER_FACTORIES[timing]
        payment_strategy = PAYMENTS[payment_method]
    except (KeyError, ValueError, TypeError, AttributeError) as error:
        raise OrderRejected("Invalid order details.") from error

    if not isinstance(restaurant_id, str) or type(area) is not int:
        raise OrderRejected("Invalid restaurant or delivery area.")
    if fulfillment not in ("delivery", "pickup"):
        raise OrderRejected("Choose delivery or pickup.")
    if fulfillment == "delivery" and (
        not isinstance(address, str) or not 1 <= len(address.strip()) <= 180
    ):
        raise OrderRejected("Enter a sample delivery address of up to 180 characters.")
    if not isinstance(selections, dict) or not 1 <= len(selections) <= 50:
        raise OrderRejected("Add at least one menu item.")
    if any(type(quantity) is not int or not 1 <= quantity <= 20 for quantity in selections.values()):
        raise OrderRejected("Each item must have a quantity from 1 to 20.")

    scheduled_at = factory(payload.get("scheduledAt"))
    fingerprint = hashlib.sha256(
        json.dumps(
            [restaurant_id, area, selections, fulfillment, timing,
             scheduled_at.isoformat() if scheduled_at else None, payment_method],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    identity = {"visitor_id": visitor, "request_id": request_id}
    existing = Order.objects.filter(**identity).first()
    if existing:
        return check_retry(existing, fingerprint), False

    validate_schedule(scheduled_at)
    restaurant = catalog.get_restaurant(restaurant_id)
    if not restaurant:
        raise OrderRejected("This restaurant is unavailable.")
    if not 0 <= area < len(catalog.AREAS) or (fulfillment == "delivery" and area not in restaurant["areas"]):
        raise OrderRejected("This restaurant does not deliver to the selected area.")

    menu = {item["id"]: item for item in restaurant["menu"]}
    items = []
    for item_id, quantity in sorted(selections.items()):
        item = menu.get(item_id)
        if not item or not item.get("available", True):
            raise OrderRejected("One of the selected items is unavailable.")
        items.append({"id": item_id, "name": item["name"], "quantity": quantity, "unitPrice": item["price"]})

    subtotal = sum(item["quantity"] * item["unitPrice"] for item in items)
    fee = restaurant["fee"] if fulfillment == "delivery" else 0
    pickup_location = (restaurant.get("pickupAddress") or restaurant["name"]) if fulfillment == "pickup" else ""
    payment = payment_strategy.pay(subtotal + fee)
    with transaction.atomic():
        order, created = Order.objects.get_or_create(
            **identity,
            defaults={
                "fingerprint": fingerprint,
                "restaurant": restaurant["name"],
                "area": catalog.AREAS[area],
                "items": items,
                "subtotal": subtotal,
                "fee": fee,
                "total": subtotal + fee,
                "fulfillment": fulfillment,
                "scheduled_at": scheduled_at,
                "pickup_location": pickup_location,
                "payment": payment,
            },
        )
        return check_retry(order, fingerprint), created


def check_retry(order, fingerprint):
    if order.fingerprint != fingerprint:
        raise OrderRejected("This checkout request was already used for a different order.", 409)
    return order
