from functools import wraps
from inspect import iscoroutinefunction

from django.http import JsonResponse
import structlog

from .exceptions import DeviceNotFoundError
from .logging_config import safe_device_id


logger = structlog.get_logger('netpulse.errors')


def log_not_found(args, kwargs):
    device_id = kwargs.get('device_id')
    if device_id is None and args:
        device_id = args[0]
    logger.warning('device_not_found', device_id=safe_device_id(device_id))


def handle_api_errors(view):
    if iscoroutinefunction(view):
        @wraps(view)
        async def async_view(request, *args, **kwargs):
            try:
                return await view(request, *args, **kwargs)
            except DeviceNotFoundError as error:
                log_not_found(args, kwargs)
                return JsonResponse({'detail': str(error)}, status=404)

        return async_view

    @wraps(view)
    def sync_view(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except DeviceNotFoundError as error:
            log_not_found(args, kwargs)
            return JsonResponse({'detail': str(error)}, status=404)

    return sync_view
