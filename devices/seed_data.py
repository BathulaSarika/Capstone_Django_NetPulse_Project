from django.db import transaction
from django.db.models import Q

from .models import Device


DAY_5_DEVICES = (
    ('Cisco-Core-Router-01', 'router', '192.168.60.11', 'online'),
    ('Branch-Router-02', 'router', '192.168.60.12', 'offline'),
    ('Office-Router-03', 'router', '192.168.60.13', 'online'),
    ('Edge-Router-04', 'router', '192.168.60.14', 'online'),
    ('Lab-Router-05', 'router', '192.168.60.15', 'offline'),
    ('Cisco-Edge-Switch-01', 'switch', '10.20.60.21', 'online'),
    ('Floor-Switch-02', 'switch', '10.20.60.22', 'online'),
    ('Branch-Switch-03', 'switch', '10.20.60.23', 'offline'),
    ('Lab-Switch-04', 'switch', '10.20.60.24', 'online'),
    ('Access-Switch-05', 'switch', '10.20.60.25', 'online'),
    ('App-Server-01', 'server', '172.16.60.31', 'online'),
    ('Database-Server-02', 'server', '172.16.60.32', 'online'),
    ('Backup-Server-03', 'server', '172.16.60.33', 'offline'),
    ('File-Server-04', 'server', '172.16.60.34', 'online'),
    ('Monitoring-Server-05', 'server', '172.16.60.35', 'online'),
)


def _available_device_id(index):
    base_id = f'NP-D5-{index:03d}'
    candidate = base_id
    suffix = 1
    while Device.objects.filter(device_id=candidate).exists():
        candidate = f'{base_id}-{suffix}'
        suffix += 1
    return candidate


@transaction.atomic
def seed_day_5_devices(output):
    inserted = 0
    skipped = 0

    for index, (name, device_type, ip_address, status) in enumerate(
        DAY_5_DEVICES,
        start=1,
    ):
        existing = Device.objects.filter(
            Q(device_name=name) | Q(ip_address=ip_address)
        ).first()
        if existing:
            skipped += 1
            continue

        Device.objects.create(
            device_id=_available_device_id(index),
            device_name=name,
            device_type=device_type.title(),
            ip_address=ip_address,
            status=status.title(),
            location='NetPulse Demo',
        )
        inserted += 1

    output.write(f'Inserted: {inserted}; skipped: {skipped}\n')
    return inserted, skipped
