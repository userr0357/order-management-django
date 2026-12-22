from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def vnd(value) -> str:
    """Định dạng số tiền theo kiểu Việt Nam: 1.500.000 ₫ (giữ phần lẻ nếu có)."""
    if value is None or value == "":
        return "0 ₫"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return str(value)

    if amount == amount.to_integral_value():
        formatted = f"{int(amount):,}".replace(",", ".")
    else:
        int_part, frac_part = f"{amount:.2f}".split(".")
        formatted = f"{int(int_part):,}".replace(",", ".") + "," + frac_part

    return f"{formatted} ₫"
