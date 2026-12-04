from contextvars import copy_context

from django.contrib import admin
from django.db import transaction
import structlog

from .models import Alert, Device
from .logging_config import log_in_context, safe_device_id


logger = structlog.get_logger('netpulse.devices')


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = (
        'device_id',
        'device_name',
        'device_type',
        'ip_address',
        'status',
        'location',
    )
    search_fields = ('device_id', 'device_name', 'ip_address')
    list_filter = ('device_type', 'status')
    ordering = ('device_id',)

    def save_model(self, request, obj, form, change):
        if not change:
            logger.info(
                'device_registration_requested',
                device_id=safe_device_id(obj.device_id),
            )
        super().save_model(request, obj, form, change)
        if not change:
            request_context = copy_context()
            transaction.on_commit(
                lambda: log_in_context(
                    request_context,
                    logger,
                    'device_registered',
                    {'device_id': safe_device_id(obj.device_id)},
                )
            )


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ('device_id', 'message', 'timestamp')
    search_fields = ('device_id', 'message')
    ordering = ('-timestamp',)
    readonly_fields = ('device_id', 'message', 'timestamp')
