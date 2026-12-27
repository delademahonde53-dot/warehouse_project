from django.urls import path
from . import views

urlpatterns = [
    path("", views.ProductListView.as_view(), name="product_list"),
    path("product/new/", views.ProductCreateView.as_view(), name="product_create"),
    path("product/<int:pk>/", views.ProductDetailView.as_view(), name="product_detail"),
    path("product/<int:pk>/edit/", views.ProductUpdateView.as_view(), name="product_edit"),
    path("product/<int:pk>/delete/", views.ProductDeleteView.as_view(), name="product_delete"),

    path("suppliers/", views.SupplierListView.as_view(), name="supplier_list"),
    path("supplier/new/", views.SupplierCreateView.as_view(), name="supplier_create"),
    path("supplier/<int:pk>/edit/", views.SupplierUpdateView.as_view(), name="supplier_edit"),

    path("operations/", views.OperationListView.as_view(), name="operation_list"),
    path("operation/new/", views.operation_create, name="operation_create"),
    path("operation/<int:pk>/", views.OperationDetailView.as_view(), name="operation_detail"),
    path("operation/<int:pk>/confirm/", views.confirm_operation_view, name="operation_confirm"),
    path("operation/<int:pk>/cancel/", views.cancel_operation_view, name="operation_cancel"),

    path("notifications/", views.NotificationListView.as_view(), name="notifications"),
    path("report/stock/", views.stock_report, name="stock_report"),
    path("report/movement/", views.movement_report, name="movement_report"),
]