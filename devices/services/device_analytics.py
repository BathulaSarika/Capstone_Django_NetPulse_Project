from datetime import datetime

from django.db import connection
from django.db.models import Count, Q
from django.utils import timezone

from devices.models import Alert, Device


_device_table = Device._meta.db_table
_alert_table = Alert._meta.db_table

ALERT_COUNTS_SQL = f'''
    SELECT d.device_id, d.device_name, COUNT(a.id) AS alert_count
    FROM "{_device_table}" AS d
    LEFT OUTER JOIN "{_alert_table}" AS a ON a.device_id = d.device_id
    GROUP BY d.device_id, d.device_name
    ORDER BY d.device_id ASC
'''

REPEATED_ALERTS_SQL = f'''
    SELECT d.device_id, d.device_name, COUNT(a.id) AS alert_count
    FROM "{_device_table}" AS d
    INNER JOIN "{_alert_table}" AS a ON a.device_id = d.device_id
    GROUP BY d.device_id, d.device_name
    HAVING COUNT(a.id) > 1
    ORDER BY alert_count DESC, d.device_id ASC
'''

LATEST_ALERTS_SQL = f'''
    SELECT a.id AS alert_id, a.device_id, d.device_name, a.message, a.timestamp
    FROM "{_alert_table}" AS a
    INNER JOIN "{_device_table}" AS d ON d.device_id = a.device_id
    WHERE a.id = (
        SELECT newest.id
        FROM "{_alert_table}" AS newest
        WHERE newest.device_id = a.device_id
        ORDER BY newest.timestamp DESC, newest.id DESC
        LIMIT 1
    )
    ORDER BY a.timestamp DESC, a.id DESC
'''


def _query_rows(query: str) -> list[dict[str, object]]:
    with connection.cursor() as cursor:
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _serialize_timestamp(value: datetime | str) -> str:
    timestamp = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if timezone.is_naive(timestamp):
        timestamp = timezone.make_aware(timestamp)
    return timestamp.isoformat()


class DeviceAnalyticsService:
    def get_analytics(self) -> dict[str, object]:
        totals = Device.objects.aggregate(
            total_devices=Count('id'),
            online_devices=Count(
                'id',
                filter=Q(status=Device.Status.ONLINE),
            ),
            offline_devices=Count(
                'id',
                filter=Q(status=Device.Status.OFFLINE),
            ),
        )

        valid_device_types = (
            Q(device_type=Device.DeviceType.ROUTER)
            | Q(device_type=Device.DeviceType.SWITCH)
            | Q(device_type=Device.DeviceType.SERVER)
        )
        valid_statuses = (
            Q(status=Device.Status.ONLINE)
            | Q(status=Device.Status.OFFLINE)
        )
        grouped_type_counts = {
            row['device_type']: row
            for row in Device.objects.filter(valid_device_types & valid_statuses)
            .values('device_type')
            .annotate(
                total=Count('id'),
                online=Count('id', filter=Q(status=Device.Status.ONLINE)),
                offline=Count('id', filter=Q(status=Device.Status.OFFLINE)),
            )
            .order_by('device_type')
        }
        device_type_counts = []
        for device_type in Device.DeviceType.values:
            row = grouped_type_counts.get(
                device_type,
                {'total': 0, 'online': 0, 'offline': 0},
            )
            online_percent = (
                round(row['online'] / row['total'] * 100)
                if row['total']
                else 0
            )
            device_type_counts.append(
                {
                    'device_type': device_type.casefold(),
                    'total': row['total'],
                    'online': row['online'],
                    'offline': row['offline'],
                    'online_percent': online_percent,
                    'offline_percent': 100 - online_percent if row['total'] else 0,
                }
            )

        alert_counts_by_device = _query_rows(ALERT_COUNTS_SQL)
        repeated_alert_devices = _query_rows(REPEATED_ALERTS_SQL)
        latest_alerts = _query_rows(LATEST_ALERTS_SQL)
        for alert in latest_alerts:
            alert['timestamp'] = _serialize_timestamp(alert['timestamp'])

        return {
            **totals,
            'device_type_counts': device_type_counts,
            'total_alerts': Alert.objects.count(),
            'devices_with_alerts': sum(
                row['alert_count'] > 0 for row in alert_counts_by_device
            ),
            'repeated_alert_device_count': len(repeated_alert_devices),
            'alert_counts_by_device': alert_counts_by_device,
            'repeated_alert_devices': repeated_alert_devices,
            'latest_alerts': latest_alerts,
        }
