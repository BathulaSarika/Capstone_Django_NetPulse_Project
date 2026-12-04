from io import StringIO

from django.contrib import admin
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Device


def create_device(
    device_id='NP-TEST-001',
    name='Test Router',
    device_type=Device.DeviceType.ROUTER,
    ip_address='192.0.2.1',
    status=Device.Status.ONLINE,
    location='Test Lab',
):
    return Device.objects.create(
        device_id=device_id,
        device_name=name,
        device_type=device_type,
        ip_address=ip_address,
        status=status,
        location=location,
    )


class DeviceModelAndAdminTests(TestCase):
    def test_device_defaults_and_string_representation(self):
        device = Device.objects.create(
            device_id='NP-DEFAULT-01',
            device_name='Default Status Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.0.2.10',
            location='Test Lab',
        )

        self.assertEqual(device.status, Device.Status.ONLINE)
        self.assertEqual(str(device), 'NP-DEFAULT-01 - Default Status Router')
        self.assertIsNotNone(device.created_at)

    def test_device_id_is_unique(self):
        create_device()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                create_device(ip_address='192.0.2.2')

    def test_admin_registers_device_with_expected_controls(self):
        self.assertIn(Device, admin.site._registry)
        device_admin = admin.site._registry[Device]
        self.assertEqual(
            device_admin.list_display,
            ('device_id', 'device_name', 'device_type', 'ip_address', 'status', 'location'),
        )
        self.assertEqual(
            device_admin.search_fields,
            ('device_id', 'device_name', 'ip_address'),
        )
        self.assertEqual(device_admin.list_filter, ('device_type', 'status'))


class DevicePageTests(TestCase):
    def test_dashboard_counts_are_database_backed(self):
        create_device(device_id='NP-ONLINE-01')
        create_device(
            device_id='NP-OFFLINE-01',
            name='Offline Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='192.0.2.2',
            status=Device.Status.OFFLINE,
            location='Branch',
        )

        response = self.client.get(reverse('devices:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_devices'], 2)
        self.assertEqual(response.context['online_devices'], 1)
        self.assertEqual(response.context['offline_devices'], 1)
        self.assertEqual(response.context['location_count'], 2)

    def test_empty_dashboard_and_inventory_render_empty_state(self):
        dashboard_response = self.client.get(reverse('devices:dashboard'))
        inventory_response = self.client.get(reverse('devices:list'))

        self.assertEqual(dashboard_response.context['total_devices'], 0)
        self.assertEqual(dashboard_response.context['location_count'], 0)
        self.assertContains(inventory_response, 'No devices found')

    def test_search_matches_name_id_ip_or_location(self):
        create_device(device_id='NP-ALPHA-01', name='Core Alpha', ip_address='192.0.2.10')
        create_device(
            device_id='NP-BETA-01',
            name='Branch Node',
            ip_address='192.0.2.11',
            location='Alpha Region',
        )

        for search in ('Core Alpha', 'NP-ALPHA', '192.0.2.10', 'Alpha Region'):
            with self.subTest(search=search):
                response = self.client.get(
                    reverse('devices:list'),
                    {'search': search},
                )
                self.assertEqual(len(response.context['devices']), 1)

    def test_type_and_status_filters_combine_without_mutating_records(self):
        create_device(device_id='NP-MATCH-01')
        create_device(
            device_id='NP-MATCH-02',
            name='Offline Router',
            ip_address='192.0.2.2',
            status=Device.Status.OFFLINE,
        )
        create_device(
            device_id='NP-MATCH-03',
            name='Online Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='192.0.2.3',
        )

        response = self.client.get(
            reverse('devices:list'),
            {'device_type': 'Router', 'status': 'Online'},
        )

        self.assertEqual(
            [device.device_id for device in response.context['devices']],
            ['NP-MATCH-01'],
        )
        self.assertEqual(Device.objects.count(), 3)

    def test_add_device_link_uses_admin_route(self):
        response = self.client.get(reverse('devices:list'))

        self.assertContains(response, reverse('admin:devices_device_add'))


class SeedDevicesCommandTests(TestCase):
    def test_seed_is_repeatable_and_preserves_existing_records(self):
        existing = create_device(
            device_id='NP-RT-001',
            name='Learner-edited router',
            ip_address='192.0.2.20',
            location='Learner Lab',
        )
        unrelated = create_device(
            device_id='NP-LEARNER-01',
            name='Learner device',
            ip_address='192.0.2.21',
        )

        first_output = StringIO()
        call_command('seed_devices', stdout=first_output)
        self.assertIn(
            'Created: 14; existing seed records: 1; current total devices: 16',
            first_output.getvalue(),
        )

        second_output = StringIO()
        call_command('seed_devices', stdout=second_output)
        self.assertIn(
            'Created: 0; existing seed records: 15; current total devices: 16',
            second_output.getvalue(),
        )

        existing.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertEqual(existing.device_name, 'Learner-edited router')
        self.assertEqual(existing.location, 'Learner Lab')
        self.assertEqual(unrelated.device_name, 'Learner device')
        self.assertEqual(Device.objects.count(), 16)

    def test_seeded_dataset_has_expected_fresh_database_counts(self):
        call_command('seed_devices', stdout=StringIO())

        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(
            Device.objects.filter(status=Device.Status.ONLINE).count(),
            11,
        )
        self.assertEqual(
            Device.objects.filter(status=Device.Status.OFFLINE).count(),
            4,
        )
        self.assertEqual(
            Device.objects.values('location').distinct().count(),
            5,
        )
