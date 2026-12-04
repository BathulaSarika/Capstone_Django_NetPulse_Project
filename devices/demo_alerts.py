from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import Q

from .models import Alert, Device


DAY_7_DEMO_ALERTS = (
    ('NP-D5-001', '[DAY7 DEMO] Repeated packet loss detected on uplink.'),
    ('NP-D5-001', '[DAY7 DEMO] Interface error rate remains above threshold.'),
    ('NP-D5-002', '[DAY7 DEMO] Offline router requires health verification.'),
    ('NP-D6-101', '[DAY7 DEMO] Configuration drift detected on edge router.'),
)


@transaction.atomic
def seed_day_7_demo_alerts():
    required_device_ids = {device_id for device_id, _ in DAY_7_DEMO_ALERTS}
    existing_device_ids = set(
        Device.objects.filter(device_id__in=required_device_ids).values_list(
            'device_id',
            flat=True,
        )
    )
    missing_device_ids = sorted(required_device_ids - existing_device_ids)
    if missing_device_ids:
        raise CommandError(
            f'Missing devices required by Day 7 demo alerts: {", ".join(missing_device_ids)}'
        )

    inserted_ids = []
    skipped = 0
    for device_id, message in DAY_7_DEMO_ALERTS:
        alert = Alert.objects.filter(device_id=device_id, message=message).first()
        if alert:
            skipped += 1
            continue
        alert = Alert.objects.create(device_id=device_id, message=message)
        inserted_ids.append(alert.id)
    return inserted_ids, skipped


@transaction.atomic
def remove_day_7_demo_alerts():
    device_id, message = DAY_7_DEMO_ALERTS[0]
    demo_alert_filter = Q(device_id=device_id, message=message)
    for device_id, message in DAY_7_DEMO_ALERTS[1:]:
        demo_alert_filter |= Q(device_id=device_id, message=message)
    deleted, _ = Alert.objects.filter(demo_alert_filter).delete()
    return deleted
