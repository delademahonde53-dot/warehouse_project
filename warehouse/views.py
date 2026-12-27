from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView
)

from .forms import OperationForm, OperationItemFormSet, ProductForm, SupplierForm
from .models import (
    Category, Notification, Operation, OperationHistory,
    OperationItem, Product, Stock, Supplier
)
from .services import OperationError, cancel_operation, confirm_operation


def _is_manager(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name="Manager").exists()
    )


def _is_warehouse(user):
    return user.is_authenticated and (
        user.is_superuser
        or user.groups.filter(name__in=["Warehouse", "Manager"]).exists()
    )


class ProductListView(ListView):
    model = Product
    template_name = "warehouse/product_list.html"
    context_object_name = "products"
    paginate_by = 10

    def get_queryset(self):
        qs = Product.objects.select_related("category", "supplier").all()
        if q := self.request.GET.get("q"):
            qs = qs.filter(
                Q(name__icontains=q) | Q(sku__icontains=q)
                | Q(description__icontains=q)
            )
        if cat := self.request.GET.get("category"):
            qs = qs.filter(category__slug=cat)
        if self.request.GET.get("low") == "1":
            qs = qs.filter(stock__quantity__lte=F("min_stock"))
        order = self.request.GET.get("order", "name")
        allowed = {"name", "-name", "price", "-price"}
        if order in allowed:
            qs = qs.order_by(order)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Category.objects.all()
        # === Пункт 10: подсчёт количества объектов через count() ===
        ctx["total_products"] = Product.objects.count()
        ctx["low_stock_count"] = Stock.objects.filter(
            quantity__lte=F("product__min_stock")
        ).count()
        # ==========================================================
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class ProductDetailView(DetailView):
    model = Product
    template_name = "warehouse/product_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["stock"] = getattr(self.object, "stock", None)
        ctx["recent_operations"] = (
            OperationItem.objects
            .filter(product=self.object)
            .select_related("operation")
            .order_by("-operation__created_at")[:10]
        )
        return ctx


class ProductCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "warehouse/product_form.html"

    def test_func(self):
        return _is_manager(self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        Stock.objects.get_or_create(product=self.object, defaults={"quantity": 0})
        return response


class ProductUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "warehouse/product_form.html"

    def test_func(self):
        return _is_manager(self.request.user)


class ProductDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Product
    template_name = "warehouse/product_confirm_delete.html"
    success_url = reverse_lazy("product_list")

    def test_func(self):
        return self.request.user.is_superuser


class SupplierListView(LoginRequiredMixin, ListView):
    model = Supplier
    template_name = "warehouse/supplier_list.html"
    context_object_name = "suppliers"
    paginate_by = 10

    def get_queryset(self):
        qs = Supplier.objects.all()
        if q := self.request.GET.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(contact_person__icontains=q))
        return qs


class SupplierCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Supplier
    form_class = SupplierForm
    template_name = "warehouse/supplier_form.html"
    success_url = reverse_lazy("supplier_list")

    def test_func(self):
        return _is_manager(self.request.user)


class SupplierUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Supplier
    form_class = SupplierForm
    template_name = "warehouse/supplier_form.html"
    success_url = reverse_lazy("supplier_list")

    def test_func(self):
        return _is_manager(self.request.user)


class OperationListView(LoginRequiredMixin, ListView):
    model = Operation
    template_name = "warehouse/operation_list.html"
    context_object_name = "operations"
    paginate_by = 10

    def get_queryset(self):
        qs = Operation.objects.select_related("supplier", "created_by")
        if t := self.request.GET.get("type"):
            qs = qs.filter(type=t)
        if s := self.request.GET.get("status"):
            qs = qs.filter(status=s)
        return qs.order_by("-created_at")


class OperationDetailView(LoginRequiredMixin, DetailView):
    model = Operation
    template_name = "warehouse/operation_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["items"] = self.object.items.select_related("product")
        ctx["history"] = self.object.history.select_related("changed_by")
        return ctx


@login_required
def operation_create(request):
    if not _is_warehouse(request.user):
        raise PermissionDenied
    if request.method == "POST":
        form = OperationForm(request.POST)
        formset = OperationItemFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            operation = form.save(commit=False)
            operation.created_by = request.user
            operation.save()
            formset.instance = operation
            formset.save()
            messages.success(request, "Операция создана как черновик.")
            return redirect("operation_detail", pk=operation.pk)
    else:
        form = OperationForm()
        formset = OperationItemFormSet()
    return render(request, "warehouse/operation_form.html", {
        "form": form, "formset": formset,
    })


@login_required
def confirm_operation_view(request, pk):
    operation = get_object_or_404(Operation, pk=pk)
    if not _is_warehouse(request.user):
        raise PermissionDenied
    try:
        confirm_operation(operation, user=request.user)
        messages.success(request, "Операция подтверждена, остатки обновлены.")
    except OperationError as e:
        messages.error(request, str(e))
    return redirect("operation_detail", pk=pk)


@login_required
def cancel_operation_view(request, pk):
    operation = get_object_or_404(Operation, pk=pk)
    if not _is_warehouse(request.user):
        raise PermissionDenied
    try:
        cancel_operation(operation, user=request.user)
        messages.info(request, "Операция отменена.")
    except OperationError as e:
        messages.error(request, str(e))
    return redirect("operation_detail", pk=pk)


class NotificationListView(LoginRequiredMixin, ListView):
    model = Notification
    template_name = "warehouse/notifications.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


@login_required
def stock_report(request):
    if not _is_manager(request.user):
        raise PermissionDenied
    stocks = Stock.objects.select_related(
        "product", "product__category"
    ).order_by("product__name")
    total_value = Stock.objects.aggregate(
        total=Sum(F("quantity") * F("product__price"))
    )["total"] or 0
    # === Пункт 10: подсчёт количества через count() ===
    ctx = {
        "stocks": stocks,
        "total_value": total_value,
        "products_count": Product.objects.count(),
        "operations_count": Operation.objects.count(),
        "suppliers_count": Supplier.objects.count(),
        "low_stock_count": Stock.objects.filter(
            quantity__lte=F("product__min_stock")
        ).count(),
    }
    return render(request, "warehouse/stock_report.html", ctx)


@login_required
def movement_report(request):
    if not _is_manager(request.user):
        raise PermissionDenied
    date_from = request.GET.get("from")
    date_to = request.GET.get("to")
    qs = OperationItem.objects.select_related("operation", "product").filter(
        operation__status=Operation.Status.CONFIRMED
    )
    if date_from:
        qs = qs.filter(operation__confirmed_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(operation__confirmed_at__date__lte=date_to)
    by_type = qs.values("operation__type").annotate(total_qty=Sum("quantity"))
    return render(request, "warehouse/movement_report.html", {
        "items": qs.order_by("-operation__confirmed_at"),
        "by_type": by_type,
        "date_from": date_from or "",
        "date_to": date_to or "",
    })