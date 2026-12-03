from devices.exceptions import DeviceNotFoundError
from devices.models import Alert, Device


class DjangoDeviceRepository:
    def list_devices(self) -> list[Device]:
        return list(Device.objects.all())

    def get_device(self, device_id: str) -> Device:
        try:
            return Device.objects.get(device_id=device_id)
        except Device.DoesNotExist as error:
            raise DeviceNotFoundError(f'Device {device_id} was not found.') from error

    def get_device_for_update(self, device_id: str) -> Device:
        try:
            return Device.objects.select_for_update().get(device_id=device_id)
        except Device.DoesNotExist as error:
            raise DeviceNotFoundError(f'Device {device_id} was not found.') from error

    def save_device(self, device: Device) -> None:
        device.save(update_fields=['status'])

    def create_alert(self, device_id: str, message: str) -> Alert:
        return Alert.objects.create(device_id=device_id, message=message)

    def list_alerts(self) -> list[Alert]:
        return list(Alert.objects.all())
