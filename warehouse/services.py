from django.db import transaction
from django.utils import timezone
from .models import Notification, Operation, OperationHistory, Stock


class OperationError(Exception):
    pass


def _change_status(operation, new_status, user=None, comment=""):
    old = operation.status
    if old == new_status:
        return operation
    operation.status = new_status
    operation.save(update_fields=["status"])
    OperationHistory.objects.create(
        operation=operation, old_status=old, new_status=new_status,
        changed_by=user, comment=comment,
    )
    return operation


def _get_managers():
    from django.contrib.auth.models import User
    return User.objects.filter(groups__name="Manager")


@transaction.atomic
def confirm_operation(operation: Operation, user=None) -> Operation:
    if operation.status != Operation.Status.DRAFT:
        raise OperationError("Можно подтвердить только черновик.")

    items = operation.items.select_related("product").all()
    if not items:
        raise OperationError("Операция не содержит позиций.")

    for item in items:
        stock, _ = Stock.objects.select_for_update().get_or_create(
            product=item.product, defaults={"quantity": 0}
        )
        if operation.type == Operation.Type.IN:
            stock.quantity += item.quantity
        elif operation.type == Operation.Type.OUT:
            if stock.quantity < item.quantity:
                raise OperationError(
                    f"Недостаточно товара {item.product.sku}: "
                    f"на складе {stock.quantity}, требуется {item.quantity}."
                )
            stock.quantity -= item.quantity
        elif operation.type == Operation.Type.INVENTORY:
            stock.quantity = item.quantity
        stock.save()

        if stock.is_low and item.product.supplier:
            for manager in _get_managers():
                Notification.objects.create(
                    user=manager,
                    message=f"Низкий остаток: {item.product.name} "
                            f"({stock.quantity} {item.product.unit})",
                    url=f"/product/{item.product.pk}/",
                )

    _change_status(operation, Operation.Status.CONFIRMED, user, "Подтверждено")
    operation.confirmed_at = timezone.now()
    operation.save(update_fields=["confirmed_at"])
    return operation


@transaction.atomic
def cancel_operation(operation: Operation, user=None) -> Operation:
    if operation.status == Operation.Status.CONFIRMED:
        raise OperationError("Нельзя отменить подтверждённую операцию.")
    return _change_status(
        operation, Operation.Status.CANCELLED, user, "Отменено"
    )