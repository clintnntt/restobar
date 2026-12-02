from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Sale, StockMovement


class StockViewTests(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(username="staff", password="test-pass")
        self.admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-pass",
        )
        category = Category.objects.create(category_name="Drinks")
        self.product = Product.objects.create(
            category=category,
            product_name="Coffee",
            unit_price="3.50",
            current_stock=10,
        )

    def test_stock_page_loads_for_staff_and_admin(self):
        for user in (self.staff_user, self.admin_user):
            self.client.force_login(user)
            response = self.client.get(reverse("stock"))
            self.assertEqual(response.status_code, 200)

    def test_stock_movements_update_inventory_and_log_for_staff_and_admin(self):
        for user in (self.staff_user, self.admin_user):
            self.client.force_login(user)
            for movement_type, quantity, reason in (
                ("IN", 3, "Supplier delivery"),
                ("OUT", 2, "Spoilage"),
            ):
                response = self.client.post(
                    reverse("stock"),
                    {
                        "product_id": self.product.id,
                        "movement_type": movement_type,
                        "quantity": quantity,
                        "reason": reason,
                    },
                )
                self.assertEqual(response.status_code, 302)

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 12)
        movements = list(StockMovement.objects.order_by("date"))
        self.assertEqual(
            [(movement.movement_type, movement.quantity, movement.reason) for movement in movements],
            [
                ("IN", 3, "Supplier delivery"),
                ("OUT", 2, "Spoilage"),
                ("IN", 3, "Supplier delivery"),
                ("OUT", 2, "Spoilage"),
            ],
        )

        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("stock"))
        self.assertContains(response, "Supplier delivery")
        self.assertContains(response, "Spoilage")

    def test_sale_records_stock_out_movement(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            reverse("sales"),
            {"product_id": self.product.id, "quantity": 2},
        )

        self.assertEqual(response.status_code, 302)
        movement = StockMovement.objects.get()
        self.assertEqual(movement.movement_type, "OUT")
        self.assertEqual(movement.reason, f"Sale #{Sale.objects.get().id}")
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 8)
