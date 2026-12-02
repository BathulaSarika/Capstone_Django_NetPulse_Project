from devices.models import Device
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
