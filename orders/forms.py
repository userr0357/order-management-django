from django import forms

from .models import Order


class OrderForm(forms.ModelForm):
    """Chỉ cho phép nhập 4 trường nghiệp vụ; không mở status và total_amount."""

    class Meta:
        model = Order
        fields = ["customer", "item", "quantity", "unit_price"]
        widgets = {
            "customer": forms.TextInput(
                attrs={"placeholder": "Ví dụ: Công ty TNHH ABC", "autocomplete": "off"}
            ),
            "item": forms.TextInput(
                attrs={"placeholder": "Ví dụ: Giấy in A4 Double A", "autocomplete": "off"}
            ),
            "quantity": forms.NumberInput(
                attrs={"min": 1, "step": 1, "placeholder": "1"}
            ),
            "unit_price": forms.NumberInput(
                attrs={"min": "0.01", "step": "0.01", "placeholder": "100000"}
            ),
        }
        error_messages = {
            "customer": {"required": "Vui lòng nhập tên khách hàng."},
            "item": {"required": "Vui lòng nhập tên mặt hàng."},
            "quantity": {
                "required": "Vui lòng nhập số lượng.",
                "invalid": "Số lượng phải là số nguyên hợp lệ.",
            },
            "unit_price": {
                "required": "Vui lòng nhập đơn giá.",
                "invalid": "Đơn giá phải là số hợp lệ.",
            },
        }
