import json

from asgiref.sync import sync_to_async
from django.db.models import Q
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import render

from .api_errors import handle_api_errors
from .models import Device
from .repositories.django_orm import DjangoDeviceRepository
from .services.device_service import DeviceService
from .services.probe import simulate_device_probe


device_service = DeviceService(DjangoDeviceRepository())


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
    search = request.GET.get('q', '').strip()
    device_type = request.GET.get('device_type', '').strip()
    status = request.GET.get('status', '').strip()

    devices = Device.objects.all()
    if search:
        devices = devices.filter(
            Q(device_name__icontains=search)
            | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search)
            | Q(location__icontains=search)
        )
    valid_types = {choice for choice, _label in Device.DeviceType.choices}
    valid_statuses = {choice for choice, _label in Device.Status.choices}
    if device_type in valid_types:
        devices = devices.filter(device_type=device_type)
    if status in valid_statuses:
        devices = devices.filter(status=status)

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
