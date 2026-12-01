from io import StringIO

from django.contrib import admin
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelAdminTests(TestCase):
    def test_device_defaults_string_and_unique_id(self):
        device = Device.objects.create(
            device_id='NP-TEST-01',
            device_name='Test Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.1.1.1',
            location='Chennai',
        )
        self.assertEqual(device.status, Device.Status.ONLINE)
        self.assertEqual(str(device), 'NP-TEST-01 - Test Router')

        with self.assertRaises(IntegrityError), transaction.atomic():
            Device.objects.create(
                device_id='NP-TEST-01',
                device_name='Duplicate',
                device_type=Device.DeviceType.SWITCH,
                ip_address='10.1.1.2',
                location='Chennai',
            )

    def test_device_is_registered_with_expected_admin_controls(self):
        self.assertIsInstance(admin.site._registry[Device], DeviceAdmin)
        model_admin = admin.site._registry[Device]
        self.assertEqual(
            model_admin.list_display,
            ('device_id', 'device_name', 'device_type', 'ip_address', 'status', 'location'),
        )
        self.assertEqual(model_admin.search_fields, ('device_id', 'device_name', 'ip_address'))
        self.assertEqual(model_admin.list_filter, ('device_type', 'status'))
        self.assertEqual(model_admin.ordering, ('device_id',))


class DashboardInventoryTests(TestCase):
    def setUp(self):
        Device.objects.create(
            device_id='NP-RT-101',
            device_name='Chennai Gateway',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.10.0.1',
            status=Device.Status.ONLINE,
            location='Chennai',
        )
        Device.objects.create(
            device_id='NP-SW-101',
            device_name='Bengaluru Floor Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='10.10.0.2',
            status=Device.Status.OFFLINE,
            location='Bengaluru',
        )
        Device.objects.create(
            device_id='NP-SV-101',
            device_name='Chennai Archive Server',
            device_type=Device.DeviceType.SERVER,
            ip_address='10.10.0.3',
            status=Device.Status.ONLINE,
            location='Chennai',
        )

    def test_dashboard_uses_database_totals(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_devices'], 3)
        self.assertEqual(response.context['online_devices'], 2)
        self.assertEqual(response.context['offline_devices'], 1)
        self.assertEqual(response.context['location_count'], 2)

    def test_inventory_lists_devices_and_add_device_admin_link(self):
        response = self.client.get(reverse('device_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Chennai Gateway')
        self.assertContains(response, reverse('admin:devices_device_add'))

    def test_search_matches_name_id_ip_or_location(self):
        for query, expected in (
            ('Archive', 'NP-SV-101'),
            ('NP-RT-101', 'NP-RT-101'),
            ('10.10.0.2', 'NP-SW-101'),
            ('Bengaluru', 'NP-SW-101'),
        ):
            with self.subTest(query=query):
                response = self.client.get(reverse('device_list'), {'q': query})
                self.assertEqual(
                    list(response.context['devices'].values_list('device_id', flat=True)),
                    [expected],
                )

    def test_type_and_status_filters_can_be_combined(self):
        response = self.client.get(
            reverse('device_list'),
            {'device_type': Device.DeviceType.ROUTER, 'status': Device.Status.ONLINE},
        )
        self.assertEqual(
            list(response.context['devices'].values_list('device_id', flat=True)),
            ['NP-RT-101'],
        )

    def test_empty_inventory_has_an_empty_state(self):
        Device.objects.all().delete()
        response = self.client.get(reverse('device_list'))
        self.assertContains(response, 'No devices found')
        self.assertEqual(response.context['devices'].count(), 0)


class SeedDevicesCommandTests(TestCase):
    def test_seed_command_is_idempotent_and_reports_fresh_database_counts(self):
        first_output = StringIO()
        call_command('seed_devices', stdout=first_output)
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertEqual(Device.objects.values('location').distinct().count(), 5)
        self.assertIn('Created: 15', first_output.getvalue())

        second_output = StringIO()
        call_command('seed_devices', stdout=second_output)
        self.assertEqual(Device.objects.count(), 15)
        self.assertIn('Created: 0', second_output.getvalue())
        self.assertIn('existing seed records: 15', second_output.getvalue())
        self.assertIn('current total devices: 15', second_output.getvalue())

    def test_seed_preserves_existing_learner_record_with_matching_id(self):
        learner_device = Device.objects.create(
            device_id='NP-RT-001',
            device_name='Learner-edited router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.99.0.1',
            status=Device.Status.OFFLINE,
            location='Learner Lab',
        )

        output = StringIO()
        call_command('seed_devices', stdout=output)
        learner_device.refresh_from_db()

        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(learner_device.device_name, 'Learner-edited router')
        self.assertEqual(learner_device.location, 'Learner Lab')
        self.assertIn('Created: 14', output.getvalue())
        self.assertIn('existing seed records: 1', output.getvalue())

    def test_seeded_data_supports_orm_filters(self):
        call_command('seed_devices', stdout=StringIO())
        self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(), 5)
        self.assertEqual(Device.objects.filter(location='Chennai').count(), 3)
        self.assertEqual(
            Device.objects.filter(device_name__icontains='server').count(),
            5,
        )
