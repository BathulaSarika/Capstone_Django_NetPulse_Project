from .roles import get_netpulse_role


def netpulse_access(request):
    role = get_netpulse_role(request.user)
    return {
        'netpulse_role': role,
        'can_manage_devices': role == 'Admin',
        'can_view_netpulse': role is not None,
    }
