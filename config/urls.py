from django.urls import path

from orders import views

urlpatterns = [
    path("", views.storefront),
    path("api/catalog/", views.catalog_view),
    path("api/orders/", views.order_collection),
]
