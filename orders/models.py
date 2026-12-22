from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class OrderStatus(models.TextChoices):
    NEW = "NEW", "Mới"
    DELIVERED = "DELIVERED", "Đã giao"
    CANCELLED = "CANCELLED", "Hủy"


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    OrderStatus.NEW: {OrderStatus.DELIVERED, OrderStatus.CANCELLED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}

FINAL_STATUSES: set[str] = {OrderStatus.DELIVERED, OrderStatus.CANCELLED}


class Order(models.Model):
    customer = models.CharField("Khách hàng", max_length=200)
    item = models.CharField("Mặt hàng", max_length=200)
    quantity = models.PositiveIntegerField(
        "Số lượng",
        validators=[MinValueValidator(1, message="Số lượng phải lớn hơn 0.")],
    )
    unit_price = models.DecimalField(
        "Đơn giá",
        max_digits=15,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"), message="Đơn giá phải lớn hơn 0.")
        ],
    )
    total_amount = models.DecimalField(
        "Thành tiền",
        max_digits=18,
        decimal_places=2,
        editable=False,
    )
    status = models.CharField(
        "Trạng thái",
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.NEW,
    )
    created_at = models.DateTimeField("Ngày tạo", auto_now_add=True)
    updated_at = models.DateTimeField("Cập nhật lần cuối", auto_now=True)

    class Meta:
        verbose_name = "Đơn hàng"
        verbose_name_plural = "Đơn hàng"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="order_quantity_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gt=0),
                name="order_unit_price_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gt=0),
                name="order_total_amount_gt_0",
            ),
        ]

    def __str__(self) -> str:
        return f"Đơn #{self.pk} - {self.customer} ({self.get_status_display()})"

    @property
    def is_locked(self) -> bool:
        """Đơn ở trạng thái Đã giao hoặc Hủy không còn sửa/đổi trạng thái được."""
        return self.status in FINAL_STATUSES

    def calculate_total(self) -> Decimal:
        """Tính thành tiền ở phía server bằng Decimal để tránh sai số số thực."""
        return (Decimal(self.quantity) * Decimal(self.unit_price)).quantize(
            Decimal("0.01")
        )

    def clean(self) -> None:
        errors: dict[str, str] = {}

        if not self.customer or not self.customer.strip():
            errors["customer"] = "Vui lòng nhập tên khách hàng."
        else:
            self.customer = self.customer.strip()

        if not self.item or not self.item.strip():
            errors["item"] = "Vui lòng nhập tên mặt hàng."
        else:
            self.item = self.item.strip()

        if self.quantity is None or self.quantity <= 0:
            errors["quantity"] = "Số lượng phải lớn hơn 0."

        if self.unit_price is None or self.unit_price <= 0:
            errors["unit_price"] = "Đơn giá phải lớn hơn 0."

        if self._state.adding:
            if self.status != OrderStatus.NEW:
                errors["status"] = "Đơn hàng mới tạo bắt buộc ở trạng thái Mới."
        else:
            previous = Order.objects.filter(pk=self.pk).first()
            if previous is not None:
                if previous.status in FINAL_STATUSES:
                    raise ValidationError(
                        "Đơn hàng đã giao hoặc đã hủy, không thể sửa hoặc đổi trạng thái."
                    )
                if self.status != previous.status:
                    allowed = ALLOWED_TRANSITIONS.get(previous.status, set())
                    if self.status not in allowed:
                        target_label = OrderStatus(self.status).label if self.status in OrderStatus.values else self.status
                        errors["status"] = (
                            f"Không thể chuyển trạng thái từ '{previous.get_status_display()}' "
                            f"sang '{target_label}'."
                        )

        if errors:
            raise ValidationError(errors)

        self.total_amount = self.calculate_total()

    def save(self, *args, **kwargs) -> None:
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"total_amount", "updated_at"}

        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        current_status = (
            Order.objects.filter(pk=self.pk).values_list("status", flat=True).first()
        )
        if current_status in FINAL_STATUSES:
            raise ValidationError(
                "Không thể xóa đơn hàng đã giao hoặc đã hủy."
            )
        return super().delete(*args, **kwargs)
