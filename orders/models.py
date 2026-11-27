from django.db import models


class Order(models.Model):
    visitor_id = models.UUIDField()
    request_id = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    restaurant = models.CharField(max_length=100)
    area = models.CharField(max_length=100)
    items = models.JSONField()
    subtotal = models.PositiveIntegerField()
    fee = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["visitor_id", "request_id"],
                name="unique_visitor_order_request",
            ),
            models.CheckConstraint(
                condition=models.Q(total=models.F("subtotal") + models.F("fee")),
                name="order_total_matches_components",
            ),
        ]
