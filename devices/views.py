import json

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import (
    HttpResponseBadRequest,
    HttpResponseNotAllowed,
    JsonResponse,
)
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from .access_control import api_access_error, page_access_error
from .api_errors import handle_api_errors
from .forms import DeviceRegistrationForm, DeviceStatusForm
from .models import Device
from .repositories.django_orm import DjangoDeviceRepository
from .roles import get_netpulse_role
from .services.device_analytics import DeviceAnalyticsService
from .services.device_service import DeviceService
from .services.probe import simulate_device_probe


device_service = DeviceService(DjangoDeviceRepository())
device_analytics_service = DeviceAnalyticsService()
MAX_PAGE_SIZE = 100
DEVICE_REGISTRATION_FIELDS = {
    'device_id',
    'name',
    'device_type',
    'ip_address',
    'status',
    'location',
}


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
        [_serialize_device(device) for device in devices],
        safe=False,
    )


def _serialize_device(device):
    return {
        'device_id': device.device_id,
        'name': device.device_name,
        'device_type': device.device_type.casefold(),
        'ip_address': device.ip_address,
        'status': device.status.casefold(),
    }


def _save_device_registration(form):
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError:
        form.add_error(
            'device_id',
            ValidationError(
                'A device with this ID already exists.',
                code='unique',
            ),
        )
        return None


def _registration_error_response(form):
    duplicate_id = any(
        error.code == 'unique'
        for error in form.errors.as_data().get('device_id', [])
    )
    return JsonResponse(
        {
            'detail': (
                'A device with this ID already exists.'
                if duplicate_id
                else 'Invalid device registration.'
            ),
            'errors': form.errors.get_json_data(),
        },
        status=409 if duplicate_id else 400,
    )


def _json_device_registration(request):
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {'detail': 'Request body must be valid JSON.'},
            status=400,
        )
    if not isinstance(payload, dict):
        return JsonResponse(
            {'detail': 'Request body must be a JSON object.'},
            status=400,
        )

    unexpected_fields = sorted(set(payload) - DEVICE_REGISTRATION_FIELDS)
    if unexpected_fields:
        return JsonResponse(
            {
                'detail': 'Unexpected registration field(s).',
                'fields': unexpected_fields,
            },
            status=400,
        )

    form = DeviceRegistrationForm(payload)
    if not form.is_valid():
        return _registration_error_response(form)

    device = _save_device_registration(form)
    if device is None:
        return _registration_error_response(form)
    return JsonResponse(_serialize_device(device), status=201)


def _device_list_context(request, registration_form=None, registration_open=False):
    search = request.GET.get('search', request.GET.get('q', '')).strip()
    device_type = request.GET.get('device_type', '').strip()
    status = request.GET.get('status', '').strip()
    devices = _filtered_devices(search, device_type, status)
    return {
        'devices': devices,
        'search': search,
        'selected_type': device_type,
        'selected_status': status,
        'device_types': Device.DeviceType.choices,
        'statuses': Device.Status.choices,
        'registration_form': registration_form or DeviceRegistrationForm(),
        'registration_open': registration_open or request.GET.get('add_device') == '1',
    }


@never_cache
def auth_me_api(request):
    access_error = api_access_error(request)
    if access_error:
        return access_error
    return JsonResponse(
        {
            'username': request.user.get_username(),
            'role': get_netpulse_role(request.user),
        }
    )


def health_api(request):
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse({'status': 'ok'})


@never_cache
def dashboard(request):
    access_error = page_access_error(request)
    if access_error:
        return access_error

    analytics = device_analytics_service.get_analytics()
    context = {
        'total_devices': analytics['total_devices'],
        'online_devices': analytics['online_devices'],
        'offline_devices': analytics['offline_devices'],
        'location_count': Device.objects.values('location').distinct().count(),
        'analytics': analytics,
    }
    return render(request, 'devices/dashboard.html', context)


@never_cache
def device_list(request):
    if request.method not in {'GET', 'POST'}:
        return HttpResponseNotAllowed(['GET', 'POST'])

    if request.method == 'POST':
        if request.content_type == 'application/json':
            access_error = api_access_error(request, admin_only=True)
            if access_error:
                return access_error
            return _json_device_registration(request)

        access_error = page_access_error(request, admin_only=True)
        if access_error:
            return access_error
        form = DeviceRegistrationForm(request.POST)
        if form.is_valid():
            device = _save_device_registration(form)
            if device is not None:
                messages.success(
                    request,
                    f'Device {device.device_id} registered successfully.',
                )
                return redirect('device_list')
        return render(
            request,
            'devices/device_list.html',
            _device_list_context(request, form, registration_open=True),
        )

    if 'application/json' in request.headers.get('Accept', '').lower():
        access_error = api_access_error(request)
        if access_error:
            return access_error
        return _json_device_list(request)

    access_error = page_access_error(request)
    if access_error:
        return access_error
    return render(
        request,
        'devices/device_list.html',
        _device_list_context(request),
    )


@never_cache
def device_analytics_api(request):
    access_error = api_access_error(request)
    if access_error:
        return access_error
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse(device_analytics_service.get_analytics())


@handle_api_errors
@never_cache
def device_summary_api(request):
    access_error = api_access_error(request)
    if access_error:
        return access_error
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    return JsonResponse(device_service.get_device_summary())


@handle_api_errors
@never_cache
def device_status_api(request, device_id):
    access_error = api_access_error(request, admin_only=True)
    if access_error:
        return access_error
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


def device_status_form(request, device_id):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    access_error = page_access_error(request, admin_only=True)
    if access_error:
        return access_error
    form = DeviceStatusForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest('Invalid device status.')
    device, alert = device_service.update_device_status(
        device_id,
        form.cleaned_data['status'],
    )
    if alert:
        messages.success(
            request,
            f'{device.device_id} is now offline; an alert was recorded.',
        )
    else:
        messages.success(request, f'{device.device_id} status updated.')
    return redirect('device_list')


@never_cache
def alert_list_api(request):
    access_error = api_access_error(request)
    if access_error:
        return access_error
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
@never_cache
async def device_probe_api(request, device_id):
    access_error = await sync_to_async(api_access_error)(request)
    if access_error:
        return access_error
    if request.method != 'GET':
        return HttpResponseNotAllowed(['GET'])
    await sync_to_async(device_service.get_device)(device_id)
    result = await simulate_device_probe(device_id)
    return JsonResponse(result)
