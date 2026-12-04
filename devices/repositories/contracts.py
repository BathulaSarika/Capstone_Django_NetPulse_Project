from typing import Protocol

from devices.models import Alert, Device


class DeviceRepository(Protocol):
    def list_devices(self) -> list[Device]:
        ...

    def get_device(self, device_id: str) -> Device:
        ...

    def get_device_for_update(self, device_id: str) -> Device:
        ...

    def save_device(self, device: Device) -> None:
        ...

    def create_alert(self, device_id: str, message: str) -> Alert:
        ...

    def list_alerts(self) -> list[Alert]:
        ...
