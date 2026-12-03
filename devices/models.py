from django.db import models
from django.utils import timezone


class Device(models.Model):
    class DeviceType(models.TextChoices):
        ROUTER = 'Router', 'Router'
        SWITCH = 'Switch', 'Switch'
        SERVER = 'Server', 'Server'

    class Status(models.TextChoices):
        ONLINE = 'Online', 'Online'
        OFFLINE = 'Offline', 'Offline'

    device_id = models.CharField(max_length=20, unique=True)
    device_name = models.CharField(max_length=100)
    device_type = models.CharField(max_length=20, choices=DeviceType.choices)
    ip_address = models.GenericIPAddressField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ONLINE,
    )
    location = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['device_id']

    def __str__(self):
        return f'{self.device_id} - {self.device_name}'


class Alert(models.Model):
    device_id = models.CharField(max_length=20, db_index=True)
    message = models.CharField(max_length=255)
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-timestamp', '-id']

    def __str__(self):
        return f'{self.device_id}: {self.message}'
