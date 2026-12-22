from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import OrderForm
from .models import Order, OrderStatus
from .services import (
    create_order,
    get_daily_revenue_report,
    transition_order_status,
    update_order,
)


def _format_validation_error(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        parts = []
        for field_errors in exc.message_dict.values():
            parts.extend(field_errors)
        return " ".join(parts)
    return " ".join(exc.messages)


def order_list(request):
    status_filter = request.GET.get("status", "").strip().upper()
    orders = Order.objects.all().order_by("created_at", "id")

    if status_filter in OrderStatus.values:
        orders = orders.filter(status=status_filter)
    else:
        status_filter = ""

    raw_counts = Order.objects.values("status").annotate(total=Count("id"))
    counts = {row["status"]: row["total"] for row in raw_counts}
    total_count = sum(counts.values())

    context = {
        "orders": orders,
        "status_filter": status_filter,
        "statuses": OrderStatus.choices,
        "counts": {
            "ALL": total_count,
            OrderStatus.NEW: counts.get(OrderStatus.NEW, 0),
            OrderStatus.DELIVERED: counts.get(OrderStatus.DELIVERED, 0),
            OrderStatus.CANCELLED: counts.get(OrderStatus.CANCELLED, 0),
        },
    }
    return render(request, "orders/order_list.html", context)


def order_create(request):
    if request.method == "POST":
        form = OrderForm(request.POST)
        if form.is_valid():
            try:
                order = create_order(
                    customer=form.cleaned_data["customer"],
                    item=form.cleaned_data["item"],
                    quantity=form.cleaned_data["quantity"],
                    unit_price=form.cleaned_data["unit_price"],
                )
            except ValidationError as exc:
                form.add_error(None, _format_validation_error(exc))
                return render(
                    request,
                    "orders/order_form.html",
                    {"form": form, "mode": "create"},
                    status=400,
                )
            messages.success(
                request,
                f"Đã tạo đơn hàng #{order.pk} ở trạng thái Mới.",
            )
            return redirect("orders:detail", pk=order.pk)
        return render(
            request,
            "orders/order_form.html",
            {"form": form, "mode": "create"},
            status=400,
        )

    form = OrderForm()
    return render(request, "orders/order_form.html", {"form": form, "mode": "create"})


def order_detail(request, pk: int):
    order = get_object_or_404(Order, pk=pk)
    return render(
        request,
        "orders/order_detail.html",
        {"order": order, "OrderStatus": OrderStatus},
    )


def order_update(request, pk: int):
    order = get_object_or_404(Order, pk=pk)

    if order.is_locked:
        error_msg = (
            f"Đơn hàng #{order.pk} đang ở trạng thái '{order.get_status_display()}', "
            "không thể chỉnh sửa."
        )
        if request.method == "POST":
            messages.error(request, error_msg)
            return render(
                request,
                "orders/order_detail.html",
                {"order": order, "OrderStatus": OrderStatus},
                status=400,
            )
        messages.warning(request, error_msg)
        return redirect("orders:detail", pk=order.pk)

    if request.method == "POST":
        form = OrderForm(request.POST, instance=order)
        if form.is_valid():
            try:
                updated = update_order(
                    order.pk,
                    customer=form.cleaned_data["customer"],
                    item=form.cleaned_data["item"],
                    quantity=form.cleaned_data["quantity"],
                    unit_price=form.cleaned_data["unit_price"],
                )
            except ValidationError as exc:
                form.add_error(None, _format_validation_error(exc))
                return render(
                    request,
                    "orders/order_form.html",
                    {"form": form, "order": order, "mode": "edit"},
                    status=400,
                )
            messages.success(
                request,
                f"Đã cập nhật đơn hàng #{updated.pk} và tính lại thành tiền.",
            )
            return redirect("orders:detail", pk=updated.pk)
        return render(
            request,
            "orders/order_form.html",
            {"form": form, "order": order, "mode": "edit"},
            status=400,
        )

    form = OrderForm(instance=order)
    return render(
        request,
        "orders/order_form.html",
        {"form": form, "order": order, "mode": "edit"},
    )


@require_POST
def order_change_status(request, pk: int):
    target_status = request.POST.get("status", "").strip().upper()
    try:
        order = transition_order_status(pk, target_status)
    except Order.DoesNotExist:
        return get_object_or_404(Order, pk=pk)
    except ValidationError as exc:
        order = get_object_or_404(Order, pk=pk)
        messages.error(request, _format_validation_error(exc))
        return render(
            request,
            "orders/order_detail.html",
            {"order": order, "OrderStatus": OrderStatus},
            status=400,
        )

    messages.success(
        request,
        f"Đã chuyển đơn hàng #{order.pk} sang trạng thái '{order.get_status_display()}'.",
    )
    return redirect("orders:detail", pk=order.pk)


def revenue_report(request):
    report = get_daily_revenue_report()
    return render(request, "orders/revenue_report.html", report)
