from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from .models import Device
from .roles import ADMIN_GROUP_NAME, VIEWER_GROUP_NAME


MINIMUM_PASSWORD_LENGTH = 12


def _role_group(name, permission_codenames):
    group, _created = Group.objects.get_or_create(name=name)
    content_type = ContentType.objects.get_for_model(Device)
    permissions = Permission.objects.filter(
        content_type=content_type,
        codename__in=permission_codenames,
    )
    if permissions.count() != len(permission_codenames):
        raise RuntimeError('Device permissions are missing; run migrations first.')
    group.permissions.add(*permissions)
    return group


@transaction.atomic
def seed_demo_users(admin_password, viewer_password):
    if not admin_password or len(admin_password) < MINIMUM_PASSWORD_LENGTH:
        raise ValueError(
            'DEMO_ADMIN_PASSWORD must be set and at least 12 characters long.'
        )
    if not viewer_password or len(viewer_password) < MINIMUM_PASSWORD_LENGTH:
        raise ValueError(
            'DEMO_VIEWER_PASSWORD must be set and at least 12 characters long.'
        )
    if admin_password == viewer_password:
        raise ValueError('Use different passwords for the demo accounts.')

    admin_group = _role_group(
        ADMIN_GROUP_NAME,
        ('add_device', 'change_device', 'view_device'),
    )
    viewer_group = _role_group(VIEWER_GROUP_NAME, ('view_device',))
    user_model = get_user_model()
    created = {'admin': 0, 'viewer': 0}
    skipped = {'admin': 0, 'viewer': 0}

    for role, username, password, group in (
        ('admin', 'netpulse_admin', admin_password, admin_group),
        ('viewer', 'netpulse_viewer', viewer_password, viewer_group),
    ):
        user, was_created = user_model.objects.get_or_create(
            username=username,
            defaults={
                'is_active': True,
                'is_staff': role == 'admin',
            },
        )
        if not was_created:
            skipped[role] += 1
            continue
        user.set_password(password)
        user.save(update_fields=['password'])
        user.groups.add(group)
        created[role] += 1

    return {'created': created, 'skipped': skipped}
