from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate

from .models import ALLOWED_TRANSITIONS, FINAL_STATUSES, Order, OrderStatus


def create_order(*, customer: str, item: str, quantity: int, unit_price: Decimal) -> Order:
    """Tạo đơn hàng mới: luôn ở trạng thái Mới, thành tiền do server tự tính."""
    order = Order(
        customer=customer,
        item=item,
        quantity=quantity,
        unit_price=unit_price,
        status=OrderStatus.NEW,
    )
    order.save()
    return order


def update_order(
    order_id: int,
    *,
    customer: str,
    item: str,
    quantity: int,
    unit_price: Decimal,
) -> Order:
    """Cập nhật thông tin đơn hàng (chỉ khi đơn đang ở trạng thái Mới)."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status in FINAL_STATUSES:
            raise ValidationError(
                "Đơn hàng đã giao hoặc đã hủy, không thể chỉnh sửa."
            )
        order.customer = customer
        order.item = item
        order.quantity = quantity
        order.unit_price = unit_price
        order.save()
        return order


def transition_order_status(order_id: int, target_status: str) -> Order:
    """Chuyển trạng thái đơn hàng theo đúng quy tắc: Mới -> Đã giao | Hủy."""
    if target_status not in OrderStatus.values:
        raise ValidationError(f"Trạng thái không hợp lệ: {target_status}.")

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status in FINAL_STATUSES:
            raise ValidationError(
                "Đơn hàng đã giao hoặc đã hủy, không thể đổi trạng thái."
            )
        allowed = ALLOWED_TRANSITIONS.get(order.status, set())
        if target_status not in allowed:
            raise ValidationError(
                f"Không thể chuyển trạng thái từ '{order.get_status_display()}' "
                f"sang '{OrderStatus(target_status).label}'."
            )
        order.status = target_status
        order.save()
        return order


def get_daily_revenue_report() -> dict:
    """
    Báo cáo doanh thu theo ngày tạo đơn (múi giờ cấu hình trong TIME_ZONE).
    Chỉ tính các đơn ở trạng thái Đã giao.
    """
    tz = ZoneInfo(settings.TIME_ZONE)
    rows = list(
        Order.objects.filter(status=OrderStatus.DELIVERED)
        .annotate(report_date=TruncDate("created_at", tzinfo=tz))
        .values("report_date")
        .annotate(
            order_count=Count("id"),
            total_revenue=Sum("total_amount"),
        )
        .order_by("-report_date")
    )

    total_orders = sum(row["order_count"] for row in rows)
    grand_total = sum((row["total_revenue"] for row in rows), Decimal("0.00"))

    return {
        "rows": rows,
        "total_orders": total_orders,
        "grand_total": grand_total,
    }
