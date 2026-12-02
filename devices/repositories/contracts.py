from typing import Protocol

from devices.models import Device


class DeviceRepository(Protocol):
    def list_devices(self) -> list[Device]:
        ...

    def get_device(self, device_id: str) -> Device:
        ...
