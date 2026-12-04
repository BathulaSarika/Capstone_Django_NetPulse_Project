ADMIN_GROUP_NAME = 'NetPulse Admin'
VIEWER_GROUP_NAME = 'NetPulse Viewer'


def get_netpulse_role(user):
    if not getattr(user, 'is_authenticated', False):
        return None
    if user.is_superuser or (
        user.has_perm('devices.add_device')
        and user.has_perm('devices.change_device')
    ):
        return 'Admin'
    if user.has_perm('devices.view_device'):
        return 'Viewer'
    return None


def can_manage_devices(user):
    return get_netpulse_role(user) == 'Admin'


def can_view_netpulse(user):
    return get_netpulse_role(user) in {'Admin', 'Viewer'}
