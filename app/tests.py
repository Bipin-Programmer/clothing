from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import Group, User
from PIL import Image
from .models import (
    Address,
    Brands,
    Categories,
    Order_Items,
    Order_Status_History,
    Orders,
    Products,
    Product_Variants,
    Staff_Profile,
)

# Create your tests here.
class AuthenticationUrlTests(TestCase):
    def test_auth_templates_and_paths_are_available(self):
        self.assertContains(self.client.get(reverse('login')), 'Login')
        self.assertContains(self.client.get(reverse('register')), 'Register')
        self.assertRedirects(self.client.get(reverse('logout')), reverse('home'))

    def test_user_can_register_and_logout(self):
        response = self.client.post(reverse('register'), {
            'username': 'testuser',
            'email': 'test@example.com',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('home'))
        self.assertTrue(User.objects.filter(username='testuser').exists())

        self.client.get(reverse('logout'))
        self.assertFalse('_auth_user_id' in self.client.session)

    def test_admin_dashboard_link_is_only_visible_to_admin_group(self):
        ordinary_user = User.objects.create_user(username="ordinary")
        self.client.force_login(ordinary_user)

        response = self.client.get(reverse("home"))
        self.assertNotContains(response, reverse("admin_dashboard"))

        admin_group, _ = Group.objects.get_or_create(name="admin")
        admin_user = User.objects.create_user(username="admin")
        admin_user.groups.add(admin_group)
        self.client.force_login(admin_user)

        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("admin_dashboard"))


class ProductVariantAdminTests(TestCase):
    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name="admin")
        self.user = User.objects.create_user(username="admin", password="StrongPass123!")
        self.user.groups.add(admin_group)
        self.client.force_login(self.user)
        self.brand = Brands.objects.create(
            name="Brand", description="Description", image="brands/test.png"
        )
        self.category = Categories.objects.create(
            name="Category", description="Description", image="categories/test.png"
        )
        self.product = Products.objects.create(
            brand_id=self.brand,
            category_id=self.category,
            name="Shirt",
            description="Description",
            price="20.00",
            image="products/test.png",
        )

    def create_variant(self, size="M", color="Blue"):
        return Product_Variants.objects.create(
            product_id=self.product,
            size=size,
            color=color,
            price="20.00",
            image="product_variants/test.png",
        )

    def test_variant_list_paginates_and_create_route_is_available(self):
        for index in range(11):
            self.create_variant(size=str(index))

        response = self.client.get(reverse("product_variants_list"), {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["variants"]), 1)
        self.assertContains(response, "Page 2 of 2")
        self.assertContains(response, reverse("product_variants_create"))

    def test_variant_can_be_created_with_its_image(self):
        image_buffer = BytesIO()
        Image.new("RGB", (1, 1)).save(image_buffer, format="PNG")
        image = SimpleUploadedFile(
            "variant.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("product_variants_create"),
            {
                "product_id": self.product.pk,
                "size": "M",
                "color": "Green",
                "price": "22.00",
                "image": image,
            },
        )

        self.assertRedirects(response, reverse("product_variants_list"))
        self.assertTrue(
            Product_Variants.objects.filter(
                product_id=self.product, size="M", color="Green"
            ).exists()
        )

    def test_edit_and_delete_target_the_variant_not_its_product(self):
        variant = self.create_variant()

        response = self.client.post(
            reverse("product_variants_edit", args=[variant.pk]),
            {
                "product_id": self.product.pk,
                "size": "L",
                "color": "Red",
                "price": "25.00",
            },
        )

        self.assertRedirects(response, reverse("product_variants_list"))
        variant.refresh_from_db()
        self.assertEqual(variant.size, "L")
        self.assertTrue(Products.objects.filter(pk=self.product.pk).exists())

        response = self.client.post(reverse("product_variants_delete", args=[variant.pk]))

        self.assertRedirects(response, reverse("product_variants_list"))
        self.assertFalse(Product_Variants.objects.filter(pk=variant.pk).exists())
        self.assertTrue(Products.objects.filter(pk=self.product.pk).exists())


class AdminOrderTests(TestCase):
    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name="admin")
        self.admin = User.objects.create_user(username="store-admin")
        self.admin.groups.add(admin_group)
        self.client.force_login(self.admin)
        self.customer = User.objects.create_user(
            username="order-customer",
            email="customer@example.com",
            first_name="Casey",
        )
        self.staff_profile = Staff_Profile.objects.create(
            user_id=self.admin, position="admin", phone="555-0100"
        )
        self.address = Address.objects.create(
            user_id=self.customer,
            address="123 Main Street",
            city="Town",
            state="State",
            zip_code="12345",
            country="Country",
        )
        self.brand = Brands.objects.create(
            name="Brand", description="Description", image="brands/test.png"
        )
        self.category = Categories.objects.create(
            name="Category", description="Description", image="categories/test.png"
        )
        self.product = Products.objects.create(
            brand_id=self.brand,
            category_id=self.category,
            name="Order shirt",
            description="Description",
            price="20.00",
            image="products/test.png",
        )
        self.variant = Product_Variants.objects.create(
            product_id=self.product,
            size="M",
            color="Blue",
            price="22.00",
            image="product_variants/test.png",
        )
        self.order = Orders.objects.create(
            user_id=self.customer,
            address_id=self.address,
            handelled_by=self.staff_profile,
            status=Orders.Status.PENDING,
        )
        Order_Items.objects.create(
            order_id=self.order,
            product_id=self.product,
            product_variant_id=self.variant,
            quantity=2,
            price="22.00",
        )

    def test_admin_can_review_orders_and_update_status_history(self):
        dashboard_response = self.client.get(reverse("admin_dashboard"))
        self.assertContains(dashboard_response, reverse("order_list"))

        response = self.client.get(reverse("order_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Order #{}".format(self.order.pk))
        self.assertContains(response, "Casey")
        self.assertContains(response, "Order shirt")
        self.assertContains(response, "Quantity: 2")
        self.assertContains(response, reverse("order_status_update", args=[self.order.pk]))

        response = self.client.post(
            reverse("order_status_update", args=[self.order.pk]),
            {"status": Orders.Status.PROCESSING},
        )

        self.assertRedirects(response, reverse("order_list"))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Orders.Status.PROCESSING)
        self.assertEqual(
            list(self.order.order_status_history_set.values_list("status", flat=True)),
            [Orders.Status.PROCESSING],
        )

    def test_order_status_update_rejects_invalid_status(self):
        response = self.client.post(
            reverse("order_status_update", args=[self.order.pk]),
            {"status": "not-a-status"},
        )

        self.assertRedirects(response, reverse("order_list"))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Orders.Status.PENDING)
        self.assertFalse(self.order.order_status_history_set.exists())

    def test_non_admin_cannot_view_or_update_orders(self):
        customer_client = self.client
        ordinary_user = User.objects.create_user(username="ordinary-user")
        customer_client.force_login(ordinary_user)

        self.assertEqual(customer_client.get(reverse("order_list")).status_code, 403)
        self.assertEqual(
            customer_client.post(
                reverse("order_status_update", args=[self.order.pk]),
                {"status": Orders.Status.SHIPPED},
            ).status_code,
            403,
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Orders.Status.PENDING)


class CustomerStoreTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="customer",
            password="StrongPass123!",
            email="customer@example.com",
        )
        self.brand = Brands.objects.create(
            name="Brand", description="Description", image="brands/test.png"
        )
        self.category = Categories.objects.create(
            name="Category", description="Description", image="categories/test.png"
        )
        self.product = Products.objects.create(
            brand_id=self.brand,
            category_id=self.category,
            name="T-shirt",
            description="Cotton shirt",
            price="20.00",
            image="products/test.png",
        )
        self.variant = Product_Variants.objects.create(
            product_id=self.product,
            size="M",
            color="Blue",
            price="22.00",
            image="product_variants/test.png",
        )
        self.client.force_login(self.user)

    def test_customer_can_browse_products_and_variants(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "T-shirt")
        self.assertContains(
            response, reverse("product_detail", args=[self.product.pk])
        )

        response = self.client.get(
            reverse("product_detail", args=[self.product.pk])
        )
        self.assertContains(response, "Blue")
        self.assertContains(response, "Size: M")
        self.assertContains(response, "M / Blue / 22.00")

    def test_customer_can_update_account_details(self):
        response = self.client.post(
            reverse("customer_account"),
            {
                "first_name": "Casey",
                "last_name": "Customer",
                "email": "casey@example.com",
            },
        )

        self.assertRedirects(response, reverse("customer_account"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Casey")
        self.assertEqual(self.user.email, "casey@example.com")

    def test_order_history_shows_only_current_users_order_items(self):
        address = Address.objects.create(
            user_id=self.user,
            address="123 Main Street",
            city="Town",
            state="State",
            zip_code="12345",
            country="Country",
        )
        staff_user = User.objects.create_user(username="staff")
        staff_profile = Staff_Profile.objects.create(
            user_id=staff_user, position="admin", phone="555-0100"
        )
        order = Orders.objects.create(
            user_id=self.user,
            address_id=address,
            handelled_by=staff_profile,
            status=Orders.Status.PENDING,
        )
        Order_Items.objects.create(
            order_id=order,
            product_id=self.product,
            product_variant_id=self.variant,
            quantity=2,
            price="22.00",
        )

        other_user = User.objects.create_user(username="other-customer")
        other_address = Address.objects.create(
            user_id=other_user,
            address="456 Other Street",
            city="Town",
            state="State",
            zip_code="67890",
            country="Country",
        )
        other_order = Orders.objects.create(
            user_id=other_user,
            address_id=other_address,
            handelled_by=staff_profile,
            status=Orders.Status.PENDING,
        )
        Order_Items.objects.create(
            order_id=other_order,
            product_id=self.product,
            product_variant_id=self.variant,
            quantity=1,
            price="22.00",
        )

        response = self.client.get(reverse("order_history"))

        self.assertContains(response, "Order #{}".format(order.pk))
        self.assertContains(response, "Quantity: 2")
        self.assertNotContains(response, "Order #{}".format(other_order.pk))

    def test_customer_can_add_update_and_remove_cart_items(self):
        response = self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"variant": self.variant.pk, "quantity": 2},
        )

        self.assertRedirects(response, reverse("cart"))
        response = self.client.get(reverse("cart"))
        self.assertContains(response, "T-shirt")
        self.assertContains(response, "44.00")

        response = self.client.post(
            reverse("cart_update", args=[self.variant.pk]), {"quantity": 3}
        )
        self.assertRedirects(response, reverse("cart"))
        self.assertContains(self.client.get(reverse("cart")), "66.00")

        response = self.client.post(reverse("cart_remove", args=[self.variant.pk]))
        self.assertRedirects(response, reverse("cart"))
        self.assertContains(self.client.get(reverse("cart")), "Your cart is empty")

    def test_cart_rejects_variant_belonging_to_another_product(self):
        other_product = Products.objects.create(
            brand_id=self.brand,
            category_id=self.category,
            name="Other shirt",
            description="Description",
            price="15.00",
            image="products/other.png",
        )
        other_variant = Product_Variants.objects.create(
            product_id=other_product,
            size="L",
            color="Red",
            price="15.00",
            image="product_variants/other.png",
        )

        response = self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"variant": other_variant.pk, "quantity": 1},
        )

        self.assertRedirects(
            response, reverse("product_detail", args=[self.product.pk])
        )
        self.assertContains(self.client.get(reverse("cart")), "Your cart is empty")

    def test_checkout_creates_order_and_clears_cart(self):
        self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"variant": self.variant.pk, "quantity": 2},
        )

        response = self.client.post(
            reverse("checkout"),
            {
                "address": "123 Main Street",
                "city": "Town",
                "state": "State",
                "zip_code": "12345",
                "country": "Country",
            },
        )

        self.assertRedirects(response, reverse("order_history"))
        order = Orders.objects.get(user_id=self.user)
        item = Order_Items.objects.get(order_id=order)
        self.assertEqual(order.status, Orders.Status.PENDING)
        self.assertIsNone(order.handelled_by)
        self.assertEqual(order.address_id.address, "123 Main Street")
        self.assertEqual(item.product_id, self.product)
        self.assertEqual(item.product_variant_id, self.variant)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(str(item.price), self.variant.price)
        self.assertEqual(
            list(Order_Status_History.objects.filter(order_id=order).values_list(
                "status", flat=True
            )),
            [Orders.Status.PENDING],
        )
        self.assertContains(self.client.get(reverse("cart")), "Your cart is empty")

    def test_checkout_does_not_create_order_for_invalid_address(self):
        self.client.post(
            reverse("cart_add", args=[self.product.pk]),
            {"variant": self.variant.pk, "quantity": 1},
        )

        response = self.client.post(
            reverse("checkout"),
            {"address": "", "city": "", "state": "", "zip_code": "", "country": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Orders.objects.filter(user_id=self.user).exists())
        self.assertContains(response, "This field is required")
        self.assertContains(self.client.get(reverse("cart")), "T-shirt")
