from functools import wraps
from inspect import iscoroutinefunction

from django.http import JsonResponse

from .exceptions import DeviceNotFoundError


def handle_api_errors(view):
    if iscoroutinefunction(view):
        @wraps(view)
        async def async_view(request, *args, **kwargs):
            try:
                return await view(request, *args, **kwargs)
            except DeviceNotFoundError as error:
                return JsonResponse({'detail': str(error)}, status=404)

        return async_view

    @wraps(view)
    def sync_view(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except DeviceNotFoundError as error:
            return JsonResponse({'detail': str(error)}, status=404)

    return sync_view
