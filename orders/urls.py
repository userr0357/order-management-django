from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.order_list, name="list"),
    path("orders/new/", views.order_create, name="create"),
    path("orders/<int:pk>/", views.order_detail, name="detail"),
    path("orders/<int:pk>/edit/", views.order_update, name="edit"),
    path("orders/<int:pk>/status/", views.order_change_status, name="change_status"),
    path("reports/daily-revenue/", views.revenue_report, name="revenue_report"),
]
