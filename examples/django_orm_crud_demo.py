import os
import tempfile
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netpulse_django.settings')

import django

django.setup()

from django.conf import settings
from django.core.management import call_command
from django.db import connections

from devices.models import Device


def main():
    with tempfile.TemporaryDirectory(prefix='netpulse-crud-') as temp_directory:
        database_path = Path(temp_directory) / 'crud-demo.sqlite3'
        settings.DATABASES['default']['NAME'] = database_path
        connections.close_all()
        try:
            call_command('migrate', interactive=False, verbosity=0)

            device = Device.objects.create(
                device_id='NP-DEMO-CRUD',
                device_name='Temporary CRUD Demo Router',
                device_type=Device.DeviceType.ROUTER,
                ip_address='192.0.2.10',
                location='Temporary Demo',
            )
            print(f'Create: {device.device_id}')

            device = Device.objects.get(device_id='NP-DEMO-CRUD')
            print(f'Read: {device.device_name}')

            device.device_name = 'Updated Temporary CRUD Demo Router'
            device.save(update_fields=['device_name'])
            updated_device = Device.objects.get(device_id=device.device_id)
            print(f'Update: {updated_device.device_name}')

            device.delete()
            exists = Device.objects.filter(device_id='NP-DEMO-CRUD').exists()
            print(f'Delete: device exists = {exists}')
            print('The temporary database is removed when this demo exits.')
        finally:
            connections.close_all()


if __name__ == '__main__':
    main()
