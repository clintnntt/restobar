from decimal import Decimal
import csv
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from .models import Category, Product, Sale, SaleItem, StockMovement


def is_admin_user(user):
    return user.is_superuser or user.is_staff


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "inventory/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required(login_url="login")
def dashboard(request):
    products = Product.objects.select_related("category").order_by("id")
    total_revenue = Sale.objects.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    low_stock_count = sum(1 for p in products if p.is_low_stock)
    return render(
        request,
        "inventory/dashboard.html",
        {
            "products": products,
            "total_revenue": total_revenue,
            "active_products": products.count(),
            "low_stock_count": low_stock_count,
            "is_admin": is_admin_user(request.user),
            "active_tab": "dashboard",
        },
    )


@login_required(login_url="login")
def products_view(request):
    if not is_admin_user(request.user):
        messages.error(request, "Admin access required.")
        return redirect("dashboard")

    if request.method == "POST":
        name = request.POST.get("product_name", "").strip()
        cat_id = request.POST.get("category_id")
        price = Decimal(request.POST.get("unit_price", "0"))
        stock = int(request.POST.get("current_stock", "0"))
        reorder = int(request.POST.get("reorder_level", "5"))
        unit = request.POST.get("unit_measure", "pcs").strip()
        category = get_object_or_404(Category, id=cat_id)
        Product.objects.create(
            category=category,
            product_name=name,
            unit_price=price,
            current_stock=stock,
            reorder_level=reorder,
            unit_measure=unit,
        )
        messages.success(request, f"Product '{name}' added.")
        return redirect("products")

    return render(
        request,
        "inventory/products.html",
        {
            "products": Product.objects.select_related("category").order_by("id"),
            "categories": Category.objects.all(),
            "is_admin": True,
            "active_tab": "products",
        },
    )


@login_required(login_url="login")
def delete_product(request, pk):
    if not is_admin_user(request.user):
        return redirect("dashboard")
    prod = get_object_or_404(Product, pk=pk)
    prod.delete()
    messages.success(request, "Product removed.")
    return redirect("products")


@login_required(login_url="login")
def sales_view(request):
    if request.method == "POST":
        prod_id = request.POST.get("product_id")
        qty = int(request.POST.get("quantity", "0"))
        prod = get_object_or_404(Product, id=prod_id)

        if qty <= 0 or qty > prod.current_stock:
            messages.error(request, f"Invalid quantity. Available stock for {prod.product_name}: {prod.current_stock}.")
            return redirect("sales")

        with transaction.atomic():
            subtotal = prod.unit_price * qty
            sale = Sale.objects.create(user=request.user, total_amount=subtotal)
            SaleItem.objects.create(sale=sale, product=prod, quantity_sold=qty, subtotal=subtotal)
            prod.current_stock -= qty
            prod.save()
            StockMovement.objects.create(
                product=prod,
                user=request.user,
                movement_type="OUT",
                quantity=qty,
                reason=f"Sale #{sale.id}",
            )
        messages.success(request, f"Sale #{sale.id} recorded (PHP {subtotal:.2f}). Stock updated automatically.")
        return redirect("sales")

    return render(
        request,
        "inventory/sales.html",
        {
            "products": Product.objects.order_by("product_name"),
            "sales": Sale.objects.select_related("user").order_by("-sale_date")[:20],
            "is_admin": is_admin_user(request.user),
            "active_tab": "sales",
        },
    )


@login_required(login_url="login")
def stock_view(request):
    if request.method == "POST":
        prod_id = request.POST.get("product_id")
        m_type = request.POST.get("movement_type")
        qty = int(request.POST.get("quantity", "0"))
        reason = request.POST.get("reason", "").strip()
        prod = get_object_or_404(Product, id=prod_id)

        if qty <= 0:
            messages.error(request, "Quantity must be positive.")
            return redirect("stock")
        if m_type not in {"IN", "OUT"}:
            messages.error(request, "Select a valid movement type.")
            return redirect("stock")
        if m_type == "OUT" and qty > prod.current_stock:
            messages.error(request, f"Cannot deduct {qty}; only {prod.current_stock} in stock.")
            return redirect("stock")

        with transaction.atomic():
            prod.current_stock += qty if m_type == "IN" else -qty
            prod.save()
            StockMovement.objects.create(
                product=prod,
                user=request.user,
                movement_type=m_type,
                quantity=qty,
                reason=reason or "Manual entry",
            )
        movement_label = dict(StockMovement.MOVEMENT_TYPES)[m_type]
        messages.success(request, f"{movement_label} of {qty} for {prod.product_name} saved.")
        return redirect("stock")

    return render(
        request,
        "inventory/stock.html",
        {
            "products": Product.objects.order_by("product_name"),
            "logs": StockMovement.objects.select_related("product", "user").order_by("-date")[:25],
            "is_admin": is_admin_user(request.user),
            "active_tab": "stock",
        },
    )


@login_required(login_url="login")
def reports_view(request):
    if not is_admin_user(request.user):
        messages.error(request, "Admin access required.")
        return redirect("dashboard")

    rows = []
    for p in Product.objects.select_related("category").order_by("id"):
        agg = SaleItem.objects.filter(product=p).aggregate(units=Sum("quantity_sold"), rev=Sum("subtotal"))
        rows.append(
            {
                "product": p.product_name,
                "category": p.category.category_name,
                "units_sold": agg["units"] or 0,
                "revenue": agg["rev"] or Decimal("0.00"),
                "remaining": p.current_stock,
                "unit": p.unit_measure,
            }
        )

    return render(
        request,
        "inventory/reports.html",
        {
            "rows": rows,
            "is_admin": True,
            "active_tab": "reports",
        },
    )


@login_required(login_url="login")
def export_csv(request):
    if not is_admin_user(request.user):
        return redirect("dashboard")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="luxe_resto_bar_report.csv"'
    writer = csv.writer(response)
    writer.writerow(["Product", "Category", "Units Sold", "Revenue (PHP)", "Remaining Stock"])

    for p in Product.objects.select_related("category").order_by("id"):
        agg = SaleItem.objects.filter(product=p).aggregate(units=Sum("quantity_sold"), rev=Sum("subtotal"))
        writer.writerow([p.product_name, p.category.category_name, agg["units"] or 0, agg["rev"] or "0.00", p.current_stock])

    return response
