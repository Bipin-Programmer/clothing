from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.views.decorators.http import require_POST
from .forms import (
    AddToCartForm,
    CartQuantityForm,
    CheckoutAddressForm,
    CustomerAccountForm,
    OrderStatusForm,
    SignUpForm,
    StaffProfileForm,
)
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
from django.contrib import messages
from .decorators import group_required
from .utils import assign_position_group, remove_position_groups
from .forms import BrandForm, CategorieForm, ProductForm, ProductVarientForm

# Create your views here.
def home(request):
    products = Paginator(Products.objects.order_by("pk"), 12).get_page(
        request.GET.get("page")
    )
    return render(request, "app/home.html", {"products": products})


def product_detail(request, pk):
    product = get_object_or_404(
        Products.objects.prefetch_related("product_variants_set"), pk=pk
    )
    return render(
        request,
        "app/product_detail.html",
        {"product": product, "cart_form": AddToCartForm(product=product)},
    )


def _cart_items(request):
    stored_cart = request.session.get("cart", {})
    if not isinstance(stored_cart, dict):
        stored_cart = {}

    quantities = {}
    for variant_id, quantity in stored_cart.items():
        try:
            variant_id = int(variant_id)
            quantity = int(quantity)
        except (TypeError, ValueError):
            continue
        if variant_id > 0 and 1 <= quantity <= 99:
            quantities[variant_id] = quantity

    variants = Product_Variants.objects.filter(pk__in=quantities).select_related(
        "product_id"
    )
    items = [
        {
            "variant": variant,
            "quantity": quantities[variant.pk],
            "subtotal": variant.price * quantities[variant.pk],
        }
        for variant in variants
    ]
    request.session["cart"] = {
        str(item["variant"].pk): item["quantity"] for item in items
    }
    return items


@login_required
def cart_view(request):
    items = _cart_items(request)
    total = sum((item["subtotal"] for item in items), start=0)
    return render(request, "app/cart.html", {"items": items, "total": total})


@login_required
@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Products, pk=pk)
    form = AddToCartForm(request.POST, product=product)
    if not form.is_valid():
        messages.error(request, "Choose an available option and quantity.")
        return redirect("product_detail", pk=pk)

    variant = form.cleaned_data["variant"]
    cart = request.session.get("cart", {})
    if not isinstance(cart, dict):
        cart = {}
    try:
        current_quantity = int(cart.get(str(variant.pk), 0))
    except (TypeError, ValueError):
        current_quantity = 0
    if not 1 <= current_quantity <= 99:
        current_quantity = 0
    cart[str(variant.pk)] = min(
        current_quantity + form.cleaned_data["quantity"], 99
    )
    request.session["cart"] = cart
    messages.success(request, "Added {} to your cart.".format(product.name))
    return redirect("cart")


@login_required
@require_POST
def cart_update(request, variant_id):
    form = CartQuantityForm(request.POST)
    cart = request.session.get("cart", {})
    if not isinstance(cart, dict) or str(variant_id) not in cart:
        messages.error(request, "That item is not in your cart.")
        return redirect("cart")
    if not form.is_valid():
        messages.error(request, "Choose a quantity between 1 and 99.")
        return redirect("cart")

    cart[str(variant_id)] = form.cleaned_data["quantity"]
    request.session["cart"] = cart
    messages.success(request, "Cart quantity updated.")
    return redirect("cart")


@login_required
@require_POST
def cart_remove(request, variant_id):
    cart = request.session.get("cart", {})
    if isinstance(cart, dict):
        cart.pop(str(variant_id), None)
    request.session["cart"] = cart
    messages.success(request, "Item removed from your cart.")
    return redirect("cart")


@login_required
def checkout(request):
    items = _cart_items(request)
    if not items:
        messages.error(request, "Your cart is empty.")
        return redirect("cart")

    form = CheckoutAddressForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            # Reload current variants so the order records current prices and products.
            cart_quantities = request.session["cart"]
            variants = list(
                Product_Variants.objects.select_for_update()
                .filter(pk__in=[int(key) for key in cart_quantities])
                .select_related("product_id")
            )
            if len(variants) != len(cart_quantities):
                request.session["cart"] = {
                    str(item["variant"].pk): item["quantity"]
                    for item in _cart_items(request)
                }
                messages.error(
                    request, "A cart item is no longer available. Please review your cart."
                )
                return redirect("cart")

            address = form.save(commit=False)
            address.user_id = request.user
            address.save()
            order = Orders.objects.create(
                user_id=request.user,
                address_id=address,
                handelled_by=None,
                status=Orders.Status.PENDING,
            )
            for variant in variants:
                Order_Items.objects.create(
                    order_id=order,
                    product_id=variant.product_id,
                    product_variant_id=variant,
                    quantity=cart_quantities[str(variant.pk)],
                    price=variant.price,
                )
            Order_Status_History.objects.create(
                order_id=order, status=Orders.Status.PENDING
            )

        request.session["cart"] = {}
        messages.success(request, "Order #{} placed successfully.".format(order.pk))
        return redirect("order_history")

    return render(
        request,
        "app/checkout.html",
        {
            "form": form,
            "items": items,
            "total": sum((item["subtotal"] for item in items), start=0),
        },
    )


@login_required
def customer_account(request):
    form = CustomerAccountForm(
        request.POST or None,
        instance=request.user,
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Account details updated.")
        return redirect("customer_account")
    return render(request, "app/customer_account.html", {"form": form})


@login_required
def order_history(request):
    orders = Orders.objects.filter(user_id=request.user).select_related(
        "address_id"
    ).prefetch_related(
        "order_items_set__product_id",
        "order_items_set__product_variant_id",
    ).order_by("-created_at", "-pk")
    orders = Paginator(orders, 10).get_page(request.GET.get("page"))
    return render(request, "app/order_history.html", {"orders": orders})

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request,user)
            messages.success(request, f"You are logged in as {user.username}.")
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request,'app/login.html',{'form':form})

def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.success(request, "You are logged out.")
    return redirect('home')

def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request,user)
            messages.success(request, "Registration successful.")
            return redirect('home')
    else:
        form = SignUpForm()
    return render(request,'app/register.html',{'form':form})


# admin views
@login_required
@group_required(permissions=('admin',))
def admin_dashboard(request):
    return render(request,'app/admin_dashboard/admin_dashboard.html')


@login_required
@group_required(permissions=("admin",))
def order_list(request):
    orders = Orders.objects.select_related(
        "user_id", "address_id"
    ).prefetch_related(
        "order_items_set__product_id",
        "order_items_set__product_variant_id",
        "order_status_history_set",
    ).order_by("-created_at", "-pk")
    orders = Paginator(orders, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "app/admin_dashboard/order_list.html",
        {"orders": orders, "status_choices": Orders.Status.choices},
    )


@login_required
@group_required(permissions=("admin",))
@require_POST
def order_status_update(request, pk):
    order = get_object_or_404(Orders, pk=pk)
    form = OrderStatusForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a valid order status.")
        return redirect("order_list")

    new_status = form.cleaned_data["status"]
    if order.status == new_status:
        messages.info(request, "The order already has that status.")
        return redirect("order_list")

    with transaction.atomic():
        order.status = new_status
        order.save()
        Order_Status_History.objects.create(order_id=order, status=new_status)

    messages.success(request, "Order #{} status updated.".format(order.pk))
    return redirect("order_list")


@group_required(permissions=("admin",))
def staff_list(request):
    profiles = Paginator(
        Staff_Profile.objects.select_related("user_id").order_by("pk"), 10
    ).get_page(request.GET.get("page"))
    return render(request, "app/admin_dashboard/staff_list.html", {"profiles": profiles})

@login_required
@group_required(permissions=("admin"))
def staff_create(request):
    form = StaffProfileForm(request.POST or None)
    if form.is_valid():
        profile = form.save()
        assign_position_group(profile.user_id, profile.position)
        messages.success(request, "Staff added.")
        return redirect("staff_list")
    return render(request, "app/admin_dashboard/staff_form.html", {"form": form})

@login_required
@group_required(permissions=("admin", "super_admin"))
def staff_edit(request, pk):
    profile = get_object_or_404(Staff_Profile, pk=pk)
    form = StaffProfileForm(request.POST or None, instance=profile)
    if form.is_valid():
        profile = form.save()
        assign_position_group(profile.user_id, profile.position)
        messages.success(request, "Staff updated.")
        return redirect("staff_list")
    return render(request, "app/admin_dashboard/staff_form.html", {"form": form})

@login_required
@group_required(permissions = ("admin"))
def staff_delete(request, pk):
    profile = get_object_or_404(Staff_Profile, pk=pk)
    if request.method == "POST":
        remove_position_groups(profile.user_id)
        profile.delete()
        return redirect("staff_list")
    return render(request, "app/admin_dashboard/staff_confirm_delete.html", {"profile": profile})


@login_required
@group_required(permissions=("admin",))
def brand_list(request):
    brands = Paginator(Brands.objects.order_by("pk"), 10).get_page(
        request.GET.get("page")
    )
    return render(request, "app/admin_dashboard/brand_list.html", {"brands": brands})

@login_required
@group_required(permissions=("admin",))
def brand_create(request):
    form = BrandForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Brand added.")
        return redirect("brand_list")
    return render(request, "app/admin_dashboard/brand_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def brand_edit(request, pk):
    brand = get_object_or_404(Brands, pk=pk)
    form = BrandForm(request.POST or None, request.FILES or None, instance=brand)
    if form.is_valid():
        form.save()
        messages.success(request, "Brand updated.")
        return redirect("brand_list")
    return render(request, "app/admin_dashboard/brand_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def brand_delete(request, pk):
    brand = get_object_or_404(Brands, pk=pk)
    if request.method == "POST":
        brand.delete()
        messages.success(request, "Brand deleted.")
        return redirect("brand_list")
    return render(request, "app/admin_dashboard/brand_confirm_delete.html", {"brand": brand})


@login_required
@group_required(permissions=("admin",))
def category_list(request):
    categories = Paginator(Categories.objects.order_by("pk"), 10).get_page(
        request.GET.get("page")
    )
    return render(request, "app/admin_dashboard/category_list.html", {"categories": categories})

@login_required
@group_required(permissions=("admin",))
def category_create(request):
    form = CategorieForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Category added.")
        return redirect("category_list")
    return render(request, "app/admin_dashboard/category_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def category_edit(request, pk):
    category = get_object_or_404(Categories, pk=pk)
    form = CategorieForm(request.POST or None, request.FILES or None, instance=category)
    if form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("category_list")
    return render(request, "app/admin_dashboard/category_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def category_delete(request, pk):
    category = get_object_or_404(Categories, pk=pk)
    if request.method == "POST":
        category.delete()
        messages.success(request, "Category deleted.")
        return redirect("category_list")
    return render(request, "app/admin_dashboard/category_confirm_delete.html", {"category": category})


@login_required
@group_required(permissions=("admin",))
def product_list(request):
    products = Paginator(
        Products.objects.select_related("brand_id", "category_id").order_by("pk"),
        10,
    ).get_page(request.GET.get("page"))
    return render(request, "app/admin_dashboard/product_list.html", {"products": products})

@login_required
@group_required(permissions=("admin",))
def product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Product added.")
        return redirect("product_list")
    return render(request, "app/admin_dashboard/product_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def product_edit(request, pk):
    product = get_object_or_404(Products, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if form.is_valid():
        form.save()
        messages.success(request, "Product updated.")
        return redirect("product_list")
    return render(request, "app/admin_dashboard/product_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def product_delete(request, pk):
    product = get_object_or_404(Products, pk=pk)
    if request.method == "POST":
        product.delete()
        messages.success(request, "Product deleted.")
        return redirect("product_list")
    return render(request, "app/admin_dashboard/product_confirm_delete.html", {"product": product})

@login_required
@group_required(permissions=("admin",))
def product_variants_create(request):
    form = ProductVarientForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Product variant added.")
        return redirect("product_variants_list")
    return render(request, "app/admin_dashboard/product_variant_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def product_variants_edit(request, pk):
    variant = get_object_or_404(Product_Variants, pk=pk)
    form = ProductVarientForm(
        request.POST or None, request.FILES or None, instance=variant
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Product variant updated.")
        return redirect("product_variants_list")
    return render(request, "app/admin_dashboard/product_variant_form.html", {"form": form})

@login_required
@group_required(permissions=("admin",))
def product_variants_delete(request, pk):
    variant = get_object_or_404(Product_Variants, pk=pk)
    if request.method == "POST":
        variant.delete()
        messages.success(request, "Product variant deleted.")
        return redirect("product_variants_list")
    return render(
        request,
        "app/admin_dashboard/product_variant_confirm_delete.html",
        {"variant": variant},
    )


@login_required
@group_required(permissions=("admin",))
def product_variants_list(request):
    variants = Paginator(
        Product_Variants.objects.select_related("product_id").order_by("pk"), 10
    ).get_page(request.GET.get("page"))
    return render(
        request, "app/admin_dashboard/product_variant_list.html", {"variants": variants}
    )
