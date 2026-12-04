import json

from asgiref.sync import sync_to_async
from django.conf import settings
from django.db.models import Q
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import render

from .api_errors import handle_api_errors
from .models import Device
from .repositories.django_orm import DjangoDeviceRepository
from .services.device_service import DeviceService
from .services.probe import simulate_device_probe


device_service = DeviceService(DjangoDeviceRepository())
MAX_PAGE_SIZE = 100


def _filtered_devices(search, device_type, status):
    devices = Device.objects.all()
    if search:
        devices = devices.filter(
            Q(device_name__icontains=search)
            | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search)
            | Q(location__icontains=search)
        )

    type_values = {value.casefold(): value for value in Device.DeviceType.values}
    status_values = {value.casefold(): value for value in Device.Status.values}
    if device_type and device_type.casefold() in type_values:
        devices = devices.filter(device_type=type_values[device_type.casefold()])
    if status and status.casefold() in status_values:
        devices = devices.filter(status=status_values[status.casefold()])
    return devices.order_by('device_id')


def _json_device_list(request):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])

    search = request.GET.get('search', '').strip()
    device_type = request.GET.get('device_type', '').strip()
    status = request.GET.get('status', '').strip()
    valid_types = {value.casefold() for value in Device.DeviceType.values}
    valid_statuses = {value.casefold() for value in Device.Status.values}
    if device_type and device_type.casefold() not in valid_types:
        return JsonResponse({'detail': 'Invalid device_type filter.'}, status=422)
    if status and status.casefold() not in valid_statuses:
        return JsonResponse({'detail': 'Invalid status filter.'}, status=422)

    try:
        limit = int(request.GET['limit']) if 'limit' in request.GET else None
        offset = int(request.GET['offset']) if 'offset' in request.GET else 0
    except ValueError:
        return JsonResponse(
            {'detail': 'limit and offset must be integers.'},
            status=422,
        )

    if limit is not None and not 1 <= limit <= MAX_PAGE_SIZE:
        return JsonResponse(
            {'detail': f'limit must be between 1 and {MAX_PAGE_SIZE}.'},
            status=422,
        )
    if offset < 0:
        return JsonResponse({'detail': 'offset must be zero or greater.'}, status=422)
    if 'offset' in request.GET and limit is None:
        limit = settings.DEFAULT_PAGE_SIZE

    devices = _filtered_devices(search, device_type, status)
    if limit is not None:
        devices = devices[offset:offset + limit]
    elif offset:
        devices = devices[offset:]

    return JsonResponse(
        [
            {
                'device_id': device.device_id,
                'name': device.device_name,
                'device_type': device.device_type.casefold(),
                'ip_address': device.ip_address,
                'status': device.status.casefold(),
            }
            for device in devices
        ],
        safe=False,
    )


def dashboard(request):
    devices = Device.objects.all()
    context = {
        'total_devices': devices.count(),
        'online_devices': devices.filter(status=Device.Status.ONLINE).count(),
        'offline_devices': devices.filter(status=Device.Status.OFFLINE).count(),
        'location_count': devices.values('location').distinct().count(),
    }
    return render(request, 'devices/dashboard.html', context)


def device_list(request):
    if 'application/json' in request.headers.get('Accept', '').lower():
        return _json_device_list(request)

    search = request.GET.get('q', '').strip()
    device_type = request.GET.get('device_type', '').strip()
    status = request.GET.get('status', '').strip()

    devices = _filtered_devices(search, device_type, status)

    return render(
        request,
        'devices/device_list.html',
        {
            'devices': devices,
            'search': search,
            'selected_type': device_type,
            'selected_status': status,
            'device_types': Device.DeviceType.choices,
            'statuses': Device.Status.choices,
        },
    )


@handle_api_errors
def device_summary_api(request):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse(device_service.get_device_summary())


@handle_api_errors
def device_status_api(request, device_id):
    if request.method != 'PATCH':
        return HttpResponseNotAllowed(['PATCH'])
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Request body must be valid JSON.'}, status=400)
    if not isinstance(payload, dict) or set(payload) != {'status'}:
        return JsonResponse(
            {'detail': 'Request body must contain only a status field.'},
            status=400,
        )
    status = payload['status']
    if status not in Device.Status.values:
        return JsonResponse(
            {'detail': f'Status must be one of: {", ".join(Device.Status.values)}.'},
            status=400,
        )

    device, alert = device_service.update_device_status(device_id, status)
    response = {
        'device_id': device.device_id,
        'status': device.status,
        'alert_created': alert is not None,
    }
    if alert is not None:
        response['alert'] = {
            'device_id': alert.device_id,
            'message': alert.message,
            'timestamp': alert.timestamp.isoformat(),
        }
    return JsonResponse(response)


def alert_list_api(request):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse(
        {
            'alerts': [
                {
                    'id': alert.id,
                    'device_id': alert.device_id,
                    'message': alert.message,
                    'timestamp': alert.timestamp.isoformat(),
                }
                for alert in device_service.list_alerts()
            ],
        }
    )


@handle_api_errors
async def device_probe_api(request, device_id):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    await sync_to_async(device_service.get_device)(device_id)
    result = await simulate_device_probe(device_id)
    return JsonResponse(result)
