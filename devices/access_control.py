from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponseForbidden, JsonResponse
from django.urls import reverse

from .roles import can_manage_devices, can_view_netpulse


def api_access_error(request, admin_only=False):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if not can_view_netpulse(request.user):
        return JsonResponse({'detail': 'Permission denied.'}, status=403)
    if admin_only and not can_manage_devices(request.user):
        return JsonResponse({'detail': 'Permission denied.'}, status=403)
    return None


def page_access_error(request, admin_only=False):
    if not request.user.is_authenticated:
        return redirect_to_login(
            request.get_full_path(),
            login_url=reverse('auth_login'),
        )
    if not can_view_netpulse(request.user):
        return HttpResponseForbidden('Permission denied.')
    if admin_only and not can_manage_devices(request.user):
        return HttpResponseForbidden('Permission denied.')
    return None
