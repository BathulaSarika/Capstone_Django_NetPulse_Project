from django.db.models import Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
    context = {
        'total_devices': Device.objects.count(),
        'online_devices': Device.objects.filter(
            status=Device.Status.ONLINE,
        ).count(),
        'offline_devices': Device.objects.filter(
            status=Device.Status.OFFLINE,
        ).count(),
        'location_count': Device.objects.values('location').distinct().count(),
    }
    return render(request, 'devices/dashboard.html', context)


def device_list(request):
    search = request.GET.get('search', '').strip()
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

    valid_types = set(Device.DeviceType.values)
    valid_statuses = set(Device.Status.values)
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
