from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Operation, Notification


@receiver(post_save, sender=Operation)
def operation_status_notification(sender, instance, created, **kwargs):
    if created:
        return
    if instance.status in (Operation.Status.CONFIRMED, Operation.Status.CANCELLED):
        Notification.objects.create(
            user=instance.created_by,
            message=f"Статус операции №{instance.pk}: {instance.get_status_display()}",
            url=f"/operation/{instance.pk}/",
        )