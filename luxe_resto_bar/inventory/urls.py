from django.urls import path
from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("products/", views.products_view, name="products"),
    path("products/delete/<int:pk>/", views.delete_product, name="delete_product"),
    path("sales/", views.sales_view, name="sales"),
    path("stock/", views.stock_view, name="stock"),
    path("reports/", views.reports_view, name="reports"),
    path("reports/export/", views.export_csv, name="export_csv"),
]
