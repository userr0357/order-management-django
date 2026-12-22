from datetime import datetime, timezone as dt_timezone
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Order, OrderStatus
from .services import (
    create_order,
    get_daily_revenue_report,
    transition_order_status,
    update_order,
)


class OrderModelAndServiceTests(TestCase):
    def test_create_order_sets_new_and_calculates_total(self):
        order = create_order(
            customer="Công ty A",
            item="Giấy A4",
            quantity=3,
            unit_price=Decimal("75000.50"),
        )
        self.assertEqual(order.status, OrderStatus.NEW)
        self.assertEqual(order.total_amount, Decimal("225001.50"))

    def test_model_save_recomputes_tampered_total(self):
        order = Order(
            customer="Khách B",
            item="Bút bi",
            quantity=4,
            unit_price=Decimal("5000.00"),
            total_amount=Decimal("1.00"),
            status=OrderStatus.NEW,
        )
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal("20000.00"))

    def test_create_rejects_non_positive_quantity_or_price(self):
        with self.assertRaises(ValidationError):
            create_order(
                customer="A", item="B", quantity=0, unit_price=Decimal("1000.00")
            )

        with self.assertRaises(ValidationError):
            create_order(
                customer="A", item="B", quantity=2, unit_price=Decimal("0.00")
            )

        with self.assertRaises(ValidationError):
            create_order(
                customer="A", item="B", quantity=2, unit_price=Decimal("-500.00")
            )

    def test_create_rejects_non_new_status_at_model_level(self):
        order = Order(
            customer="A",
            item="B",
            quantity=1,
            unit_price=Decimal("10000.00"),
            status=OrderStatus.DELIVERED,
        )
        with self.assertRaises(ValidationError):
            order.save()

    def test_update_new_order_recalculates_total(self):
        order = create_order(
            customer="A", item="B", quantity=2, unit_price=Decimal("10000.00")
        )
        updated = update_order(
            order.pk,
            customer="A Updated",
            item="B2",
            quantity=5,
            unit_price=Decimal("12000.00"),
        )
        self.assertEqual(updated.customer, "A Updated")
        self.assertEqual(updated.total_amount, Decimal("60000.00"))

    def test_valid_transitions_from_new(self):
        order1 = create_order(
            customer="A", item="B", quantity=1, unit_price=Decimal("10000.00")
        )
        transition_order_status(order1.pk, OrderStatus.DELIVERED)
        order1.refresh_from_db()
        self.assertEqual(order1.status, OrderStatus.DELIVERED)

        order2 = create_order(
            customer="C", item="D", quantity=1, unit_price=Decimal("20000.00")
        )
        transition_order_status(order2.pk, OrderStatus.CANCELLED)
        order2.refresh_from_db()
        self.assertEqual(order2.status, OrderStatus.CANCELLED)

    def test_delivered_order_cannot_be_edited_transitioned_or_deleted(self):
        order = create_order(
            customer="A", item="B", quantity=1, unit_price=Decimal("10000.00")
        )
        transition_order_status(order.pk, OrderStatus.DELIVERED)

        with self.assertRaises(ValidationError):
            update_order(
                order.pk,
                customer="Sửa",
                item="B",
                quantity=2,
                unit_price=Decimal("10000.00"),
            )

        with self.assertRaises(ValidationError):
            transition_order_status(order.pk, OrderStatus.CANCELLED)

        with self.assertRaises(ValidationError):
            transition_order_status(order.pk, OrderStatus.NEW)

        order.refresh_from_db()
        with self.assertRaises(ValidationError):
            order.delete()

        order.quantity = 99
        with self.assertRaises(ValidationError):
            order.save()

    def test_cancelled_order_cannot_be_edited_transitioned_or_deleted(self):
        order = create_order(
            customer="A", item="B", quantity=1, unit_price=Decimal("10000.00")
        )
        transition_order_status(order.pk, OrderStatus.CANCELLED)

        with self.assertRaises(ValidationError):
            update_order(
                order.pk,
                customer="Sửa",
                item="B",
                quantity=2,
                unit_price=Decimal("10000.00"),
            )

        with self.assertRaises(ValidationError):
            transition_order_status(order.pk, OrderStatus.DELIVERED)

        order.refresh_from_db()
        with self.assertRaises(ValidationError):
            order.delete()


class DailyRevenueReportTests(TestCase):
    def test_empty_report(self):
        report = get_daily_revenue_report()
        self.assertEqual(report["rows"], [])
        self.assertEqual(report["total_orders"], 0)
        self.assertEqual(report["grand_total"], Decimal("0.00"))

    def test_report_groups_delivered_only_by_vietnam_created_date(self):
        o1 = create_order(
            customer="K1", item="M1", quantity=2, unit_price=Decimal("50000.00")
        )
        o2 = create_order(
            customer="K2", item="M2", quantity=1, unit_price=Decimal("30000.00")
        )
        o3 = create_order(
            customer="K3", item="M3", quantity=3, unit_price=Decimal("20000.00")
        )
        o_new = create_order(
            customer="K4", item="M4", quantity=1, unit_price=Decimal("999000.00")
        )
        o_cancel = create_order(
            customer="K5", item="M5", quantity=1, unit_price=Decimal("888000.00")
        )

        Order.objects.filter(pk=o1.pk).update(
            created_at=datetime(2026, 12, 20, 18, 0, tzinfo=dt_timezone.utc)
        )
        Order.objects.filter(pk=o2.pk).update(
            created_at=datetime(2026, 12, 21, 5, 0, tzinfo=dt_timezone.utc)
        )
        Order.objects.filter(pk=o3.pk).update(
            created_at=datetime(2026, 12, 22, 3, 0, tzinfo=dt_timezone.utc)
        )
        Order.objects.filter(pk=o_new.pk).update(
            created_at=datetime(2026, 12, 22, 4, 0, tzinfo=dt_timezone.utc)
        )
        Order.objects.filter(pk=o_cancel.pk).update(
            created_at=datetime(2026, 12, 22, 5, 0, tzinfo=dt_timezone.utc)
        )

        transition_order_status(o1.pk, OrderStatus.DELIVERED)
        transition_order_status(o2.pk, OrderStatus.DELIVERED)
        transition_order_status(o3.pk, OrderStatus.DELIVERED)
        transition_order_status(o_cancel.pk, OrderStatus.CANCELLED)

        report = get_daily_revenue_report()
        rows = report["rows"]
        self.assertEqual(len(rows), 2)

        self.assertEqual(str(rows[0]["report_date"]), "2026-12-22")
        self.assertEqual(rows[0]["order_count"], 1)
        self.assertEqual(rows[0]["total_revenue"], Decimal("60000.00"))

        self.assertEqual(str(rows[1]["report_date"]), "2026-12-21")
        self.assertEqual(rows[1]["order_count"], 2)
        self.assertEqual(rows[1]["total_revenue"], Decimal("130000.00"))

        self.assertEqual(report["total_orders"], 3)
        self.assertEqual(report["grand_total"], Decimal("190000.00"))


class OrderViewTests(TestCase):
    def test_post_create_ignores_tampered_status_and_total(self):
        response = self.client.post(
            reverse("orders:create"),
            data={
                "customer": "Công ty X",
                "item": "Chuột không dây",
                "quantity": 3,
                "unit_price": "150000",
                "status": OrderStatus.DELIVERED,
                "total_amount": "1",
            },
        )
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.status, OrderStatus.NEW)
        self.assertEqual(order.total_amount, Decimal("450000.00"))

    def test_post_create_invalid_quantity_returns_400(self):
        response = self.client.post(
            reverse("orders:create"),
            data={
                "customer": "Công ty X",
                "item": "Bàn phím",
                "quantity": 0,
                "unit_price": "200000",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_post_edit_and_status_change_blocked_when_delivered(self):
        order = create_order(
            customer="KH 1", item="SP 1", quantity=2, unit_price=Decimal("50000.00")
        )
        res = self.client.post(
            reverse("orders:change_status", args=[order.pk]),
            data={"status": OrderStatus.DELIVERED},
        )
        self.assertEqual(res.status_code, 302)

        edit_res = self.client.post(
            reverse("orders:edit", args=[order.pk]),
            data={
                "customer": "Đã sửa",
                "item": "SP 1",
                "quantity": 10,
                "unit_price": "50000",
            },
        )
        self.assertEqual(edit_res.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.customer, "KH 1")
        self.assertEqual(order.quantity, 2)

        status_res = self.client.post(
            reverse("orders:change_status", args=[order.pk]),
            data={"status": OrderStatus.CANCELLED},
        )
        self.assertEqual(status_res.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DELIVERED)

    def test_revenue_report_view_renders(self):
        o = create_order(
            customer="KH Báo cáo",
            item="Laptop",
            quantity=1,
            unit_price=Decimal("15000000.00"),
        )
        transition_order_status(o.pk, OrderStatus.DELIVERED)

        response = self.client.get(reverse("orders:revenue_report"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "15.000.000 ₫")
