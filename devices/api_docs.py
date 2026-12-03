from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


OPENAPI_SCHEMA = {
    'openapi': '3.0.3',
    'info': {
        'title': 'NetPulse API',
        'version': '1.0.0',
        'description': (
            'Device summary, status transitions, persisted alerts, and simulated probes.'
        ),
    },
    'tags': [
        {'name': 'Summary', 'description': 'Device inventory totals.'},
        {'name': 'Probe', 'description': 'Simulated device reachability checks.'},
        {'name': 'Status', 'description': 'Device status changes and transition alerts.'},
        {'name': 'Alerts', 'description': 'Persisted device alerts.'},
    ],
    'paths': {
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
def swagger_ui(request):
    return render(request, 'devices/api_docs.html')
