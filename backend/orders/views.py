import json
from uuid import uuid4

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from pymongo.errors import PyMongoError

from . import catalog
from .models import Order
from .policies import OrderRejected, confirmation
from .services import place_order


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


@require_GET
def storefront(request):
    index = settings.FRONTEND_BUILD / "index.html"
    if not index.exists():
        return HttpResponse("Start the Vite dev server or build the frontend first.", status=503)
    return FileResponse(index.open("rb"), content_type="text/html")


@never_cache
@require_GET
def catalog_view(request):
    try:
        restaurants = catalog.list_restaurants()
    except PyMongoError:
        return error("The restaurant catalog is temporarily unavailable.", 503)
    if "visitor_id" not in request.session:
        request.session["visitor_id"] = str(uuid4())
    return JsonResponse({
        "areas": catalog.AREAS,
        "cuisines": catalog.CUISINES,
        "restaurants": restaurants,
        "csrfToken": get_token(request),
    })


def serialize(order):
    return {
        "id": order.pk,
        "restaurant": order.restaurant,
        "area": order.area,
        "items": order.items,
        "subtotal": order.subtotal,
        "fee": order.fee,
        "total": order.total,
        "fulfillment": order.fulfillment,
        "scheduledAt": order.scheduled_at.isoformat() if order.scheduled_at else None,
        "pickupLocation": order.pickup_location,
        "payment": order.payment,
        "confirmation": confirmation(order.pk, order.fulfillment, order.scheduled_at),
        "createdAt": order.created_at.isoformat(),
    }


def csrf_failure(request, reason=""):
    return error("Your browser session expired. Reload Morsel and try again.", 403)


@never_cache
@require_http_methods(["GET", "POST"])
def order_collection(request):
    visitor = request.session.get("visitor_id")
    if request.method == "GET":
        orders = Order.objects.filter(visitor_id=visitor)[:100] if visitor else []
        return JsonResponse({"orders": [serialize(order) for order in orders]})

    if not visitor:
        return error("Reload Morsel to start a session.", 403)
    try:
        payload = json.loads(request.body)
        order, created = place_order(visitor, payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return error("Invalid order details.")
    except OrderRejected as exc:
        return error(str(exc), exc.status)
    except PyMongoError:
        return error("The restaurant catalog is temporarily unavailable. Try again.", 503)
    return JsonResponse(serialize(order), status=201 if created else 200)
