from devices.exceptions import DeviceNotFoundError
from devices.models import Device


class DjangoDeviceRepository:
    def list_devices(self) -> list[Device]:
        return list(Device.objects.all())

    def get_device(self, device_id: str) -> Device:
        try:
            return Device.objects.get(device_id=device_id)
        except Device.DoesNotExist as error:
            raise DeviceNotFoundError(f'Device {device_id} was not found.') from error
