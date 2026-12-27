from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse


class Category(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)
    slug = models.SlugField("Слаг", max_length=100, unique=True)
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Supplier(models.Model):
    name = models.CharField("Наименование", max_length=200)
    contact_person = models.CharField("Контактное лицо", max_length=150, blank=True)
    phone = models.CharField("Телефон", max_length=20, blank=True)
    email = models.EmailField("Email", blank=True)
    address = models.CharField("Адрес", max_length=300, blank=True)

    class Meta:
        verbose_name = "Поставщик"
        verbose_name_plural = "Поставщики"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField("Название", max_length=200)
    sku = models.CharField("Артикул", max_length=50, unique=True)
    category = models.ForeignKey(
        Category, verbose_name="Категория", on_delete=models.PROTECT,
        related_name="products"
    )
    supplier = models.ForeignKey(
        Supplier, verbose_name="Поставщик", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="products"
    )
    unit = models.CharField("Единица измерения", max_length=20, default="шт")
    price = models.DecimalField(
        "Цена", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)]
    )
    min_stock = models.PositiveIntegerField("Минимальный остаток", default=0)
    description = models.TextField("Описание", blank=True)
    image = models.ImageField("Изображение", upload_to="products/", blank=True, null=True)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["name"]

    def get_absolute_url(self):
        return reverse("product_detail", kwargs={"pk": self.pk})

    def __str__(self):
        return f"{self.sku} — {self.name}"


class Stock(models.Model):
    product = models.OneToOneField(
        Product, verbose_name="Товар", on_delete=models.CASCADE, related_name="stock"
    )
    quantity = models.IntegerField("Остаток", default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Остаток"
        verbose_name_plural = "Остатки"
        constraints = [
           models.CheckConstraint(condition=Q(quantity__gte=0), name="stock_non_negative"),
        ]

    @property
    def is_low(self) -> bool:
        return self.quantity <= self.product.min_stock

    def __str__(self):
        return f"{self.product}: {self.quantity} {self.product.unit}"


class Operation(models.Model):
    class Type(models.TextChoices):
        IN = "in", "Поступление"
        OUT = "out", "Списание"
        INVENTORY = "inventory", "Инвентаризация"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        CONFIRMED = "confirmed", "Подтверждена"
        CANCELLED = "cancelled", "Отменена"

    type = models.CharField("Тип", max_length=10, choices=Type.choices)
    supplier = models.ForeignKey(
        Supplier, verbose_name="Поставщик", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="operations"
    )
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    comment = models.TextField("Комментарий", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Создал",
        on_delete=models.PROTECT, related_name="operations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Операция"
        verbose_name_plural = "Операции"
        ordering = ["-created_at"]

    def get_absolute_url(self):
        return reverse("operation_detail", kwargs={"pk": self.pk})

    def __str__(self):
        return f"№{self.pk} {self.get_type_display()} [{self.get_status_display()}]"


class OperationItem(models.Model):
    operation = models.ForeignKey(
        Operation, verbose_name="Операция", on_delete=models.CASCADE,
        related_name="items"
    )
    product = models.ForeignKey(
        Product, verbose_name="Товар", on_delete=models.PROTECT
    )
    quantity = models.PositiveIntegerField(
        "Количество", validators=[MinValueValidator(1)]
    )
    price = models.DecimalField(
        "Цена за единицу", max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    class Meta:
        verbose_name = "Позиция операции"
        verbose_name_plural = "Позиции операций"
        constraints = [
            models.UniqueConstraint(
                fields=["operation", "product"], name="unique_item"
            ),
        ]

    def __str__(self):
        return f"{self.product} × {self.quantity}"


class OperationHistory(models.Model):
    operation = models.ForeignKey(
        Operation, on_delete=models.CASCADE, related_name="history"
    )
    old_status = models.CharField(max_length=10, choices=Operation.Status.choices)
    new_status = models.CharField(max_length=10, choices=Operation.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    comment = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "История операции"
        verbose_name_plural = "История операций"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"#{self.operation_id}: {self.old_status} → {self.new_status}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="notifications"
    )
    message = models.CharField("Сообщение", max_length=255)
    url = models.CharField("Ссылка", max_length=255, blank=True)
    is_read = models.BooleanField("Прочитано", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["-created_at"]

    def __str__(self):
        return self.message


class SupplyRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новая"
        APPROVED = "approved", "Одобрена"
        DELIVERED = "delivered", "Доставлена"
        CANCELLED = "cancelled", "Отменена"

    supplier = models.ForeignKey(
        Supplier, verbose_name="Поставщик", on_delete=models.PROTECT,
        related_name="requests"
    )
    product = models.ForeignKey(
        Product, verbose_name="Товар", on_delete=models.PROTECT,
        related_name="requests"
    )
    quantity = models.PositiveIntegerField(
        "Количество", validators=[MinValueValidator(1)]
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.NEW
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="supply_requests"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Заявка на поставку"
        verbose_name_plural = "Заявки на поставку"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заявка №{self.pk}: {self.product} × {self.quantity}"