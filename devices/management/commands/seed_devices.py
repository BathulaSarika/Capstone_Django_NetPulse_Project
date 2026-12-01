from django.core.management.base import BaseCommand

from devices.models import Device


SEED_DEVICES = (
    ('NP-RT-001', 'Chennai Core Router', 'Router', '10.20.1.1', 'Online', 'Chennai'),
    ('NP-RT-002', 'Bengaluru Edge Router', 'Router', '10.20.1.2', 'Online', 'Bengaluru'),
    ('NP-RT-003', 'Hyderabad Branch Router', 'Router', '10.20.1.3', 'Online', 'Hyderabad'),
    ('NP-RT-004', 'Coimbatore WAN Router', 'Router', '10.20.1.4', 'Offline', 'Coimbatore'),
    ('NP-RT-005', 'Mumbai Core Router', 'Router', '10.20.1.5', 'Online', 'Mumbai'),
    ('NP-SW-001', 'Chennai Distribution Switch', 'Switch', '10.20.2.1', 'Online', 'Chennai'),
    ('NP-SW-002', 'Bengaluru Access Switch', 'Switch', '10.20.2.2', 'Online', 'Bengaluru'),
    ('NP-SW-003', 'Hyderabad Campus Switch', 'Switch', '10.20.2.3', 'Online', 'Hyderabad'),
    ('NP-SW-004', 'Coimbatore Floor Switch', 'Switch', '10.20.2.4', 'Offline', 'Coimbatore'),
    ('NP-SW-005', 'Mumbai Distribution Switch', 'Switch', '10.20.2.5', 'Online', 'Mumbai'),
    ('NP-SV-001', 'Chennai Monitoring Server', 'Server', '10.20.3.1', 'Online', 'Chennai'),
    ('NP-SV-002', 'Bengaluru Application Server', 'Server', '10.20.3.2', 'Offline', 'Bengaluru'),
    ('NP-SV-003', 'Hyderabad Backup Server', 'Server', '10.20.3.3', 'Online', 'Hyderabad'),
    ('NP-SV-004', 'Coimbatore File Server', 'Server', '10.20.3.4', 'Offline', 'Coimbatore'),
    ('NP-SV-005', 'Mumbai Database Server', 'Server', '10.20.3.5', 'Online', 'Mumbai'),
)


class Command(BaseCommand):
    help = 'Add the 15 NetPulse sample devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0
        for device_id, name, device_type, ip, status, location in SEED_DEVICES:
            _device, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name,
                    'device_type': device_type,
                    'ip_address': ip,
                    'status': status,
                    'location': location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Created: {created_count}; existing seed records: {existing_count}; '
                f'current total devices: {Device.objects.count()}'
            )
        )
