import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import Client, TestCase, override_settings
from django.utils import timezone
from pymongo.errors import ConnectionFailure

from .models import Order


@override_settings(MONGODB_URI="")
class CheckoutTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.token = self.client.get("/api/catalog/").json()["csrfToken"]
        self.payload = {
            "requestId": str(uuid4()),
            "restaurantId": "ferment",
            "area": 0,
            "items": {"0": 2},
            "address": "Sample flat, Example Road",
            "total": 1,
        }

    def checkout(self):
        return self.client.post(
            "/api/orders/",
            data=json.dumps(self.payload),
            content_type="application/json",
            headers={"X-CSRFToken": self.token},
        )

    def test_server_prices_order_and_preserves_snapshot_on_retry(self):
        first = self.checkout()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()["total"], 787)
        with patch("backend.orders.catalog.get_restaurant", side_effect=ConnectionFailure):
            retry = self.checkout()
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json(), first.json())
        self.assertEqual(Order.objects.count(), 1)
        self.payload["items"]["0"] = 3
        self.assertEqual(self.checkout().status_code, 409)

    def test_order_history_belongs_to_the_signed_session(self):
        order = self.checkout().json()
        self.assertEqual(self.client.get("/api/orders/").json(), {"orders": [order]})
        stranger = Client()
        stranger.get("/api/catalog/")
        self.assertEqual(stranger.get("/api/orders/").json(), {"orders": []})

    def test_unserviceable_orders_and_unknown_menu_items_are_rejected(self):
        self.payload["area"] = 1
        self.assertEqual(self.checkout().status_code, 400)
        self.payload["area"] = 0
        self.payload["items"] = {"unknown": 2}
        self.assertEqual(self.checkout().status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_csrf_and_catalog_outage_leave_no_order(self):
        denied = self.client.post("/api/orders/", data=self.payload, content_type="application/json")
        self.assertEqual(denied.status_code, 403)
        with patch("backend.orders.catalog.get_restaurant", side_effect=ConnectionFailure):
            self.assertEqual(self.checkout().status_code, 503)
        self.assertFalse(Order.objects.exists())

    def test_scheduled_pickup_uses_payment_strategy_and_omits_delivery_fee(self):
        scheduled_at = timezone.now() + timedelta(hours=2)
        self.payload.update(
            fulfillment="pickup",
            address="",
            area=1,
            timing="scheduled",
            scheduledAt=scheduled_at.isoformat(),
            paymentMethod="card",
        )
        response = self.checkout()
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["fulfillment"], "pickup")
        self.assertEqual(data["scheduledAt"], scheduled_at.isoformat())
        self.assertEqual(data["fee"], 0)
        self.assertEqual(data["total"], 738)
        self.assertEqual(data["payment"]["method"], "card")
        self.assertEqual(data["payment"]["status"], "simulated")
        self.assertIn("scheduled", data["confirmation"])
        self.assertTrue(data["pickupLocation"])
        self.assertEqual(self.checkout().json(), data)

    def test_invalid_schedule_and_payment_leave_no_order(self):
        self.payload.update(timing="scheduled", scheduledAt=timezone.now().isoformat())
        self.assertEqual(self.checkout().status_code, 400)
        self.payload.update(timing="now", scheduledAt=None, paymentMethod="unsupported")
        self.assertEqual(self.checkout().status_code, 400)
        self.assertFalse(Order.objects.exists())
