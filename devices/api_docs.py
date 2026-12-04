from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


OPENAPI_SCHEMA = {
    'openapi': '3.0.3',
    'info': {
        'title': 'NetPulse API',
        'version': '1.0.0',
        'description': (
            'Device registration and inventory, status transitions, persisted alerts, '
            'and simulated probes. Data endpoints require a signed-in Django session. '
            'Sign in at /auth/login/; unsafe browser requests must include the CSRF token.'
        ),
    },
    'tags': [
        {'name': 'Devices', 'description': 'Searchable, optionally paginated inventory.'},
        {'name': 'Analytics', 'description': 'Read-only device and alert analytics.'},
        {'name': 'Summary', 'description': 'Device inventory totals.'},
        {'name': 'Probe', 'description': 'Simulated device reachability checks.'},
        {'name': 'Status', 'description': 'Device status changes and transition alerts.'},
        {'name': 'Alerts', 'description': 'Persisted device alerts.'},
        {'name': 'Authentication', 'description': 'Session-based identity and role profile.'},
        {'name': 'Health', 'description': 'Public application liveness check.'},
    ],
    'paths': {
        '/health/': {
            'get': {
                'tags': ['Health'],
                'summary': 'Check application liveness',
                'operationId': 'getHealth',
                'responses': {
                    '200': {
                        'description': 'The Django application is responding.',
                        'content': {
                            'application/json': {
                                'example': {'status': 'ok'},
                                'schema': {
                                    'type': 'object',
                                    'properties': {'status': {'type': 'string'}},
                                },
                            },
                        },
                    },
                },
            },
        },
        '/auth/me/': {
            'get': {
                'tags': ['Authentication'],
                'summary': 'Get the current user profile',
                'description': (
                    'Requires an authenticated Django session. Never returns password '
                    'hashes or credentials.'
                ),
                'operationId': 'getCurrentUser',
                'responses': {
                    '200': {
                        'description': 'Safe username and assigned application role.',
                        'content': {
                            'application/json': {
                                'example': {'username': 'netpulse_viewer', 'role': 'Viewer'},
                                'schema': {
                                    'type': 'object',
                                    'required': ['username', 'role'],
                                    'properties': {
                                        'username': {'type': 'string'},
                                        'role': {'type': 'string', 'enum': ['Admin', 'Viewer']},
                                    },
                                },
                            },
                        },
                    },
                    '401': {'description': 'No active session.'},
                    '403': {'description': 'Authenticated account has no NetPulse role.'},
                },
            },
        },
        '/devices/': {
            'get': {
                'tags': ['Devices'],
                'summary': 'List devices',
                'description': (
                    'Send Accept: application/json. Without limit or offset, returns every '
                    'matching device. An offset without a limit uses DEFAULT_PAGE_SIZE.'
                ),
                'operationId': 'getDevices',
                'parameters': [
                    {
                        'name': 'status',
                        'in': 'query',
                        'required': False,
                        'schema': {'type': 'string', 'enum': ['online', 'offline']},
                    },
                    {
                        'name': 'device_type',
                        'in': 'query',
                        'required': False,
                        'schema': {
                            'type': 'string',
                            'enum': ['router', 'switch', 'server'],
                        },
                    },
                    {
                        'name': 'search',
                        'in': 'query',
                        'required': False,
                        'schema': {'type': 'string'},
                    },
                    {
                        'name': 'limit',
                        'in': 'query',
                        'required': False,
                        'schema': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                    },
                    {
                        'name': 'offset',
                        'in': 'query',
                        'required': False,
                        'schema': {'type': 'integer', 'minimum': 0},
                    },
                ],
                'responses': {
                    '200': {
                        'description': 'A device list sorted by device_id.',
                        'content': {
                            'application/json': {
                                'example': [
                                    {
                                        'device_id': 'NP-D5-001',
                                        'name': 'Cisco-Core-Router-01',
                                        'device_type': 'router',
                                        'ip_address': '192.168.60.11',
                                        'status': 'online',
                                    },
                                ],
                                'schema': {
                                    'type': 'array',
                                    'items': {
                                        'type': 'object',
                                        'required': [
                                            'device_id',
                                            'name',
                                            'device_type',
                                            'ip_address',
                                            'status',
                                        ],
                                        'properties': {
                                            'device_id': {'type': 'string'},
                                            'name': {'type': 'string'},
                                            'device_type': {'type': 'string'},
                                            'ip_address': {'type': 'string'},
                                            'status': {'type': 'string'},
                                        },
                                    },
                                },
                            },
                        },
                    },
                    '422': {'description': 'Invalid filter or pagination parameter.'},
                },
            },
            'post': {
                'tags': ['Devices'],
                'summary': 'Register a device',
                'description': (
                    'Creates and persists a device. Device IDs are supplied by the caller; '
                    'status defaults to online when omitted.'
                ),
                'operationId': 'registerDevice',
                'requestBody': {
                    'required': True,
                    'content': {
                        'application/json': {
                            'schema': {
                                'type': 'object',
                                'required': [
                                    'device_id',
                                    'name',
                                    'device_type',
                                    'ip_address',
                                    'location',
                                ],
                                'properties': {
                                    'device_id': {'type': 'string', 'maxLength': 20},
                                    'name': {'type': 'string', 'maxLength': 100},
                                    'device_type': {
                                        'type': 'string',
                                        'enum': ['router', 'switch', 'server'],
                                    },
                                    'ip_address': {
                                        'type': 'string',
                                        'oneOf': [
                                            {'type': 'string', 'format': 'ipv4'},
                                            {'type': 'string', 'format': 'ipv6'},
                                        ],
                                    },
                                    'status': {
                                        'type': 'string',
                                        'enum': ['online', 'offline'],
                                        'default': 'online',
                                    },
                                    'location': {'type': 'string', 'maxLength': 100},
                                },
                            },
                            'example': {
                                'device_id': 'RTR-106',
                                'name': 'Chennai-Edge-Router',
                                'device_type': 'router',
                                'ip_address': '192.168.80.10',
                                'location': 'Chennai',
                                'status': 'online',
                            },
                        },
                    },
                },
                'responses': {
                    '201': {
                        'description': 'Device created and persisted in SQLite.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'device_id': 'RTR-106',
                                    'name': 'Chennai-Edge-Router',
                                    'device_type': 'router',
                                    'ip_address': '192.168.80.10',
                                    'status': 'online',
                                },
                            },
                        },
                    },
                    '400': {'description': 'Malformed or invalid registration data.'},
                    '409': {'description': 'A device with this device_id already exists.'},
                },
            },
        },
        '/analytics/devices': {
            'get': {
                'tags': ['Analytics'],
                'summary': 'Get device and alert analytics',
                'description': (
                    'Read-only aggregates grouped by device type, alert counts per device, '
                    'repeated-alert devices, and the latest alert for each device.'
                ),
                'operationId': 'getDeviceAnalytics',
                'responses': {
                    '200': {
                        'description': 'Current SQLite device and alert analytics.',
                        'content': {
                            'application/json': {
                                'schema': {
                                    'type': 'object',
                                    'required': [
                                        'total_devices',
                                        'online_devices',
                                        'offline_devices',
                                        'device_type_counts',
                                        'total_alerts',
                                        'devices_with_alerts',
                                        'repeated_alert_device_count',
                                        'alert_counts_by_device',
                                        'repeated_alert_devices',
                                        'latest_alerts',
                                    ],
                                    'properties': {
                                        'total_devices': {'type': 'integer'},
                                        'online_devices': {'type': 'integer'},
                                        'offline_devices': {'type': 'integer'},
                                        'device_type_counts': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'device_type': {'type': 'string'},
                                                    'total': {'type': 'integer'},
                                                    'online': {'type': 'integer'},
                                                    'offline': {'type': 'integer'},
                                                    'online_percent': {'type': 'integer'},
                                                    'offline_percent': {'type': 'integer'},
                                                },
                                            },
                                        },
                                        'total_alerts': {'type': 'integer'},
                                        'devices_with_alerts': {'type': 'integer'},
                                        'repeated_alert_device_count': {'type': 'integer'},
                                        'alert_counts_by_device': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'device_id': {'type': 'string'},
                                                    'device_name': {'type': 'string'},
                                                    'alert_count': {'type': 'integer'},
                                                },
                                            },
                                        },
                                        'repeated_alert_devices': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'device_id': {'type': 'string'},
                                                    'device_name': {'type': 'string'},
                                                    'alert_count': {'type': 'integer'},
                                                },
                                            },
                                        },
                                        'latest_alerts': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'alert_id': {'type': 'integer'},
                                                    'device_id': {'type': 'string'},
                                                    'device_name': {'type': 'string'},
                                                    'message': {'type': 'string'},
                                                    'timestamp': {
                                                        'type': 'string',
                                                        'format': 'date-time',
                                                    },
                                                },
                                            },
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        '/alerts/': {
            'get': {
                'tags': ['Alerts'],
                'summary': 'List device alerts',
                'operationId': 'getDeviceAlerts',
                'responses': {
                    '200': {
                        'description': 'Persisted alerts, newest first.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'alerts': [
                                        {
                                            'id': 1,
                                            'device_id': 'NP-RT-001',
                                            'message': (
                                                'Device NP-RT-001 changed from online to offline.'
                                            ),
                                            'timestamp': '2026-12-03T09:00:00+00:00',
                                        },
                                    ],
                                },
                                'schema': {
                                    'type': 'object',
                                    'properties': {
                                        'alerts': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'id': {'type': 'integer'},
                                                    'device_id': {'type': 'string'},
                                                    'message': {'type': 'string'},
                                                    'timestamp': {
                                                        'type': 'string',
                                                        'format': 'date-time',
                                                    },
                                                },
                                            },
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        '/devices/summary/': {
            'get': {
                'tags': ['Summary'],
                'summary': 'Get device summary',
                'operationId': 'getDeviceSummary',
                'responses': {
                    '200': {
                        'description': 'Device totals and sorted device types.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'total_devices': 15,
                                    'online_count': 11,
                                    'offline_count': 4,
                                    'device_types': ['Router', 'Server', 'Switch'],
                                },
                                'schema': {
                                    'type': 'object',
                                    'required': [
                                        'total_devices',
                                        'online_count',
                                        'offline_count',
                                        'device_types',
                                    ],
                                    'properties': {
                                        'total_devices': {'type': 'integer'},
                                        'online_count': {'type': 'integer'},
                                        'offline_count': {'type': 'integer'},
                                        'device_types': {
                                            'type': 'array',
                                            'items': {'type': 'string'},
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        '/devices/{device_id}/status/': {
            'patch': {
                'tags': ['Status'],
                'summary': 'Update device status',
                'operationId': 'patchDeviceStatus',
                'parameters': [
                    {
                        'name': 'device_id',
                        'in': 'path',
                        'required': True,
                        'schema': {'type': 'string'},
                    },
                ],
                'requestBody': {
                    'required': True,
                    'content': {
                        'application/json': {
                            'example': {'status': 'Offline'},
                            'schema': {
                                'type': 'object',
                                'required': ['status'],
                                'properties': {
                                    'status': {
                                        'type': 'string',
                                        'enum': ['Online', 'Offline'],
                                    },
                                },
                            },
                        },
                    },
                },
                'responses': {
                    '200': {
                        'description': 'Updated device status and optional transition alert.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'device_id': 'NP-RT-001',
                                    'status': 'Offline',
                                    'alert_created': True,
                                    'alert': {
                                        'device_id': 'NP-RT-001',
                                        'message': (
                                            'Device NP-RT-001 changed from online to offline.'
                                        ),
                                        'timestamp': '2026-12-03T09:00:00+00:00',
                                    },
                                },
                                'schema': {
                                    'type': 'object',
                                    'properties': {
                                        'device_id': {'type': 'string'},
                                        'status': {
                                            'type': 'string',
                                            'enum': ['Online', 'Offline'],
                                        },
                                        'alert_created': {'type': 'boolean'},
                                        'alert': {
                                            'type': 'object',
                                            'properties': {
                                                'device_id': {'type': 'string'},
                                                'message': {'type': 'string'},
                                                'timestamp': {
                                                    'type': 'string',
                                                    'format': 'date-time',
                                                },
                                            },
                                        },
                                    },
                                },
                            },
                        },
                    },
                    '400': {'description': 'Invalid status payload.'},
                    '404': {'description': 'The requested device was not found.'},
                },
            },
        },
        '/devices/{device_id}/probe/': {
            'get': {
                'tags': ['Probe'],
                'summary': 'Run a simulated device probe',
                'operationId': 'getDeviceProbe',
                'parameters': [
                    {
                        'name': 'device_id',
                        'in': 'path',
                        'required': True,
                        'schema': {'type': 'string'},
                    },
                ],
                'responses': {
                    '200': {
                        'description': 'Simulated probe result.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'device_id': 'NP-RT-001',
                                    'reachable': True,
                                    'simulated': True,
                                },
                                'schema': {
                                    'type': 'object',
                                    'required': ['device_id', 'reachable', 'simulated'],
                                    'properties': {
                                        'device_id': {'type': 'string'},
                                        'reachable': {'type': 'boolean'},
                                        'simulated': {'type': 'boolean'},
                                    },
                                },
                            },
                        },
                    },
                    '404': {
                        'description': 'The requested device was not found.',
                        'content': {
                            'application/json': {
                                'example': {
                                    'detail': 'Device NP-MISSING was not found.',
                                },
                                'schema': {
                                    'type': 'object',
                                    'properties': {'detail': {'type': 'string'}},
                                },
                            },
                        },
                    },
                },
            },
        },
    },
}


@require_GET
def openapi_schema(request):
    return JsonResponse(OPENAPI_SCHEMA)


@require_GET
@ensure_csrf_cookie
def swagger_ui(request):
    return render(request, 'devices/api_docs.html')
