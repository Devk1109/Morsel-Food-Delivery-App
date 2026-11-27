import hashlib
import json
from uuid import UUID

from django.db import transaction

from . import catalog
from .models import Order


class OrderRejected(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def place_order(visitor, payload):
    try:
        if not isinstance(payload, dict):
            raise TypeError
        request_id = UUID(payload["requestId"])
        restaurant_id = payload["restaurantId"]
        area = payload["area"]
        selections = payload["items"]
        address = payload["address"]
    except (KeyError, ValueError, TypeError, AttributeError) as error:
        raise OrderRejected("Invalid order details.") from error

    if not isinstance(restaurant_id, str) or type(area) is not int:
        raise OrderRejected("Invalid restaurant or delivery area.")
    if not isinstance(address, str) or not 1 <= len(address.strip()) <= 180:
        raise OrderRejected("Enter a sample delivery address of up to 180 characters.")
    if not isinstance(selections, dict) or not 1 <= len(selections) <= 50:
        raise OrderRejected("Add at least one menu item.")
    if any(type(quantity) is not int or not 1 <= quantity <= 20 for quantity in selections.values()):
        raise OrderRejected("Each item must have a quantity from 1 to 20.")

    fingerprint = hashlib.sha256(
        json.dumps([restaurant_id, area, selections], sort_keys=True).encode()
    ).hexdigest()
    identity = {"visitor_id": visitor, "request_id": request_id}
    existing = Order.objects.filter(**identity).first()
    if existing:
        return check_retry(existing, fingerprint), False

    restaurant = catalog.get_restaurant(restaurant_id)
    if not restaurant:
        raise OrderRejected("This restaurant is unavailable.")
    if area not in restaurant["areas"]:
        raise OrderRejected("This restaurant does not deliver to the selected area.")

    menu = {item["id"]: item for item in restaurant["menu"]}
    items = []
    for item_id, quantity in sorted(selections.items()):
        item = menu.get(item_id)
        if not item or not item.get("available", True):
            raise OrderRejected("One of the selected items is unavailable.")
        items.append({"id": item_id, "name": item["name"], "quantity": quantity, "unitPrice": item["price"]})

    subtotal = sum(item["quantity"] * item["unitPrice"] for item in items)
    fee = restaurant["fee"]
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
            },
        )
        return check_retry(order, fingerprint), created


def check_retry(order, fingerprint):
    if order.fingerprint != fingerprint:
        raise OrderRejected("This checkout request was already used for a different order.", 409)
    return order
