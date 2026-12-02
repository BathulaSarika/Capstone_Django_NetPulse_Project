from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


OPENAPI_SCHEMA = {
    'openapi': '3.0.3',
    'info': {
        'title': 'NetPulse API',
        'version': '1.0.0',
        'description': 'Read-only device summary and simulated probe endpoints.',
    },
    'paths': {
        '/devices/summary/': {
            'get': {
                'summary': 'Get device summary',
                'operationId': 'getDeviceSummary',
                'responses': {
                    '200': {
                        'description': 'Device totals and sorted device types.',
                        'content': {
                            'application/json': {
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
        '/devices/{device_id}/probe/': {
            'get': {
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
