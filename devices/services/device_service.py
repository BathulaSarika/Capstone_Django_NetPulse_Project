from django.db import transaction

from devices.models import Alert, Device
from devices.repositories.contracts import DeviceRepository


class DeviceService:
    def __init__(self, repository: DeviceRepository):
        self.repository = repository

    def get_device(self, device_id: str) -> Device:
        return self.repository.get_device(device_id)

    def get_device_summary(self) -> dict[str, int | list[str]]:
        devices = self.repository.list_devices()
        statuses = [device.status for device in devices]
        device_types = {device.device_type for device in devices}
        return {
            'total_devices': len(devices),
            'online_count': statuses.count(Device.Status.ONLINE),
            'offline_count': statuses.count(Device.Status.OFFLINE),
            'device_types': sorted(device_types),
        }

    @transaction.atomic
    def update_device_status(
        self,
        device_id: str,
        status: str,
    ) -> tuple[Device, Alert | None]:
        device = self.repository.get_device_for_update(device_id)
        was_online = device.status == Device.Status.ONLINE
        device.status = status
        self.repository.save_device(device)

        alert = None
        if was_online and status == Device.Status.OFFLINE:
            alert = self.repository.create_alert(
                device_id,
                f'Device {device_id} changed from online to offline.',
            )
        return device, alert

    def list_alerts(self) -> list[Alert]:
        return self.repository.list_alerts()
