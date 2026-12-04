import asyncio
import io
import json
import logging
import re
from datetime import timedelta
from io import StringIO
from unittest.mock import Mock, patch

import structlog
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .admin import DeviceAdmin
from .demo_alerts import DAY_7_DEMO_ALERTS
from .logging_config import redact_sensitive_fields
from .models import Alert, Device
from .repositories.contracts import DeviceRepository
from .repositories.django_orm import DjangoDeviceRepository
from .roles import ADMIN_GROUP_NAME, VIEWER_GROUP_NAME
from .services.device_analytics import DeviceAnalyticsService
from .services.device_service import DeviceService
from .services.probe import simulate_device_probe
from .seed_data import seed_day_5_devices


def create_test_role_user(role, username, password=None):
    group_name = ADMIN_GROUP_NAME if role == 'admin' else VIEWER_GROUP_NAME
    codenames = (
        ('add_device', 'change_device', 'view_device')
        if role == 'admin'
        else ('view_device',)
    )
    group, _created = Group.objects.get_or_create(name=group_name)
    permissions = Permission.objects.filter(
        content_type__app_label='devices',
        content_type__model='device',
        codename__in=codenames,
    )
    group.permissions.add(*permissions)
    user = get_user_model().objects.create_user(
        username=username,
        password=password,
    )
    user.groups.add(group)
    return user


def force_login_as_admin(client, username='test-admin'):
    user = get_user_model().objects.create_superuser(
        username=username,
        email=f'{username}@example.test',
        password=None,
    )
    client.force_login(user)
    return user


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
        force_login_as_admin(self.client, 'dashboard-admin')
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

    def test_inventory_lists_devices_and_registration_form(self):
        response = self.client.get(reverse('device_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Chennai Gateway')
        self.assertContains(response, 'Add device')
        self.assertContains(response, 'Register device')
        self.assertContains(response, 'name="device_id"')
        self.assertNotContains(response, reverse('admin:devices_device_add'))

    def test_add_device_button_opens_registration_form(self):
        response = self.client.get(
            reverse('device_list'),
            {'add_device': '1'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<details class="register-device" open>', html=False)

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

    def test_search_parameter_combines_with_type_and_status_filters(self):
        response = self.client.get(
            reverse('device_list'),
            {
                'search': 'Chennai',
                'device_type': 'router',
                'status': 'online',
            },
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

    def test_json_inventory_lists_all_devices_sorted_by_id(self):
        response = self.client.get(
            reverse('device_list'),
            HTTP_ACCEPT='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [device['device_id'] for device in response.json()],
            ['NP-RT-101', 'NP-SV-101', 'NP-SW-101'],
        )
        self.assertEqual(response.json()[0]['name'], 'Chennai Gateway')

    def test_json_inventory_filters_by_status_type_and_search(self):
        url = reverse('device_list')
        cases = (
            ({'status': 'offline'}, ['NP-SW-101']),
            ({'device_type': 'router'}, ['NP-RT-101']),
            ({'search': 'Chennai'}, ['NP-RT-101', 'NP-SV-101']),
        )
        for params, expected_ids in cases:
            with self.subTest(params=params):
                response = self.client.get(
                    url,
                    params,
                    HTTP_ACCEPT='application/json',
                )
                self.assertEqual(
                    [device['device_id'] for device in response.json()],
                    expected_ids,
                )

    def test_json_inventory_paginates_after_sorting(self):
        response = self.client.get(
            reverse('device_list'),
            {'limit': 2, 'offset': 1},
            HTTP_ACCEPT='application/json',
        )

        self.assertEqual(
            [device['device_id'] for device in response.json()],
            ['NP-SV-101', 'NP-SW-101'],
        )

    @override_settings(DEFAULT_PAGE_SIZE=2)
    def test_offset_without_limit_uses_configured_page_size(self):
        response = self.client.get(
            reverse('device_list'),
            {'offset': 1},
            HTTP_ACCEPT='application/json',
        )

        self.assertEqual(
            [device['device_id'] for device in response.json()],
            ['NP-SV-101', 'NP-SW-101'],
        )

    def test_json_inventory_rejects_invalid_pagination_with_422(self):
        url = reverse('device_list')
        for params in (
            {'limit': 0},
            {'limit': 101},
            {'limit': 'not-a-number'},
            {'offset': -1},
            {'offset': 'not-a-number'},
        ):
            with self.subTest(params=params):
                response = self.client.get(
                    url,
                    params,
                    HTTP_ACCEPT='application/json',
                )
                self.assertEqual(response.status_code, 422)

    def test_invalid_json_inventory_filters_return_422(self):
        for params in ({'status': 'unknown'}, {'device_type': 'firewall'}):
            with self.subTest(params=params):
                response = self.client.get(
                    reverse('device_list'),
                    params,
                    HTTP_ACCEPT='application/json',
                )
                self.assertEqual(response.status_code, 422)

    def test_json_registration_persists_device_and_preserves_request_id(self):
        response = self.client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-API-201',
                    'name': 'Registered Edge Router',
                    'device_type': 'router',
                    'ip_address': '192.168.80.10',
                    'status': 'offline',
                    'location': 'Chennai',
                }
            ),
            content_type='application/json',
            HTTP_X_REQUEST_ID='day6-register-201',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response['X-Request-ID'], 'day6-register-201')
        self.assertEqual(
            response.json(),
            {
                'device_id': 'NP-API-201',
                'name': 'Registered Edge Router',
                'device_type': 'router',
                'ip_address': '192.168.80.10',
                'status': 'offline',
            },
        )
        self.assertTrue(
            Device.objects.filter(
                device_id='NP-API-201',
                status=Device.Status.OFFLINE,
            ).exists()
        )

    def test_json_registration_defaults_status_and_rejects_duplicate_ids(self):
        payload = {
            'device_id': 'NP-API-202',
            'name': 'Registered Server',
            'device_type': 'SERVER',
            'ip_address': '192.168.80.11',
            'location': 'Chennai',
        }
        created = self.client.post(
            reverse('device_list'),
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()['status'], 'online')
        self.assertEqual(created.json()['device_type'], 'server')

        payload['name'] = 'Replacement Device'
        duplicate = self.client.post(
            reverse('device_list'),
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(duplicate.status_code, 409)
        self.assertIn('already exists', duplicate.json()['detail'])
        device = Device.objects.get(device_id='NP-API-202')
        self.assertEqual(device.device_name, 'Registered Server')
        self.assertEqual(Device.objects.filter(device_id='NP-API-202').count(), 1)

    def test_json_registration_reports_invalid_schema_and_ip(self):
        valid_payload = {
            'device_id': 'NP-API-203',
            'name': 'Registration Validation Router',
            'device_type': 'router',
            'ip_address': '192.168.80.12',
            'location': 'Chennai',
        }
        invalid_payloads = (
            {key: value for key, value in valid_payload.items() if key != 'device_id'},
            {**valid_payload, 'device_type': 'firewall'},
            {**valid_payload, 'ip_address': 'not-an-ip'},
            {**valid_payload, 'unexpected': 'field'},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(
                    reverse('device_list'),
                    data=json.dumps(payload),
                    content_type='application/json',
                )
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()['detail'])
        self.assertFalse(Device.objects.filter(device_id='NP-API-203').exists())

    def test_html_registration_redirects_with_success_and_updates_dashboard(self):
        response = self.client.post(
            reverse('device_list'),
            {
                'device_id': 'NP-WEB-201',
                'name': 'Web Registered Switch',
                'device_type': 'switch',
                'ip_address': '192.168.80.13',
                'status': 'online',
                'location': 'Bengaluru',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Device NP-WEB-201 registered successfully.')
        self.assertContains(response, 'Web Registered Switch')
        self.assertTrue(Device.objects.filter(device_id='NP-WEB-201').exists())
        dashboard_response = self.client.get(reverse('dashboard'))
        self.assertEqual(dashboard_response.context['total_devices'], 4)
        self.assertEqual(dashboard_response.context['online_devices'], 3)

    def test_html_registration_keeps_form_open_when_data_is_invalid(self):
        response = self.client.post(
            reverse('device_list'),
            {
                'device_id': 'NP-RT-101',
                'name': 'Duplicate Router',
                'device_type': 'router',
                'ip_address': '192.168.80.14',
                'status': 'online',
                'location': 'Chennai',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'A device with this ID already exists.')
        self.assertContains(response, '<details class="register-device" open>', html=False)
        self.assertEqual(Device.objects.filter(device_id='NP-RT-101').count(), 1)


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

    def test_day_5_seed_is_idempotent_and_preserves_existing_device(self):
        learner_device = Device.objects.create(
            device_id='NP-LEARNER-01',
            device_name='Learner-owned Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.168.60.11',
            status=Device.Status.OFFLINE,
            location='Learner Lab',
        )
        first_output = StringIO()
        inserted, skipped = seed_day_5_devices(first_output)

        self.assertEqual((inserted, skipped), (14, 1))
        self.assertEqual(Device.objects.count(), 15)
        self.assertIn('Inserted: 14; skipped: 1', first_output.getvalue())
        learner_device.refresh_from_db()
        self.assertEqual(learner_device.device_name, 'Learner-owned Router')
        self.assertEqual(learner_device.location, 'Learner Lab')

        second_output = StringIO()
        inserted, skipped = seed_day_5_devices(second_output)
        self.assertEqual((inserted, skipped), (0, 15))
        self.assertEqual(Device.objects.count(), 15)

    def test_day_5_seed_uses_exact_dataset_and_status_counts(self):
        seed_day_5_devices(StringIO())

        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertTrue(
            Device.objects.filter(
                device_name='Cisco-Core-Router-01',
                device_type=Device.DeviceType.ROUTER,
                ip_address='192.168.60.11',
                status=Device.Status.ONLINE,
            ).exists()
        )


class DeviceAnalyticsTests(TestCase):
    def setUp(self):
        Device.objects.create(
            device_id='NP-AN-01',
            device_name='Analytics Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.40.0.1',
            status=Device.Status.ONLINE,
            location='Analytics Lab',
        )
        Device.objects.create(
            device_id='NP-AN-02',
            device_name='Analytics Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='10.40.0.2',
            status=Device.Status.OFFLINE,
            location='Analytics Lab',
        )
        Device.objects.create(
            device_id='NP-AN-03',
            device_name='Analytics Server',
            device_type=Device.DeviceType.SERVER,
            ip_address='10.40.0.3',
            status=Device.Status.ONLINE,
            location='Analytics Lab',
        )

    def test_analytics_aggregates_devices_and_alert_joins(self):
        now = timezone.now()
        Alert.objects.create(
            device_id='NP-AN-01',
            message='First router alert',
            timestamp=now - timedelta(minutes=20),
        )
        Alert.objects.create(
            device_id='NP-AN-01',
            message='Latest router alert',
            timestamp=now - timedelta(minutes=10),
        )
        Alert.objects.create(
            device_id='NP-AN-02',
            message='Latest switch alert',
            timestamp=now - timedelta(minutes=5),
        )

        analytics = DeviceAnalyticsService().get_analytics()

        self.assertEqual(
            (
                analytics['total_devices'],
                analytics['online_devices'],
                analytics['offline_devices'],
            ),
            (3, 2, 1),
        )
        self.assertEqual(
            [
                (row['device_type'], row['total'], row['online'], row['offline'])
                for row in analytics['device_type_counts']
            ],
            [
                ('router', 1, 1, 0),
                ('switch', 1, 0, 1),
                ('server', 1, 1, 0),
            ],
        )
        self.assertEqual(analytics['total_alerts'], 3)
        self.assertEqual(analytics['devices_with_alerts'], 2)
        self.assertEqual(analytics['repeated_alert_device_count'], 1)
        self.assertEqual(
            [
                (row['device_id'], row['alert_count'])
                for row in analytics['alert_counts_by_device']
            ],
            [('NP-AN-01', 2), ('NP-AN-02', 1), ('NP-AN-03', 0)],
        )
        self.assertEqual(
            [
                (row['device_id'], row['alert_count'])
                for row in analytics['repeated_alert_devices']
            ],
            [('NP-AN-01', 2)],
        )
        self.assertEqual(
            [row['message'] for row in analytics['latest_alerts']],
            ['Latest switch alert', 'Latest router alert'],
        )

    def test_analytics_handles_empty_database(self):
        Alert.objects.all().delete()
        Device.objects.all().delete()
        analytics = DeviceAnalyticsService().get_analytics()

        self.assertEqual(analytics['total_devices'], 0)
        self.assertEqual(analytics['online_devices'], 0)
        self.assertEqual(analytics['offline_devices'], 0)
        self.assertEqual(
            [
                (row['device_type'], row['total'])
                for row in analytics['device_type_counts']
            ],
            [('router', 0), ('switch', 0), ('server', 0)],
        )
        self.assertEqual(analytics['total_alerts'], 0)
        self.assertEqual(analytics['alert_counts_by_device'], [])
        self.assertEqual(analytics['repeated_alert_devices'], [])
        self.assertEqual(analytics['latest_alerts'], [])

    def test_analytics_endpoint_returns_json_and_is_read_only(self):
        force_login_as_admin(self.client, 'analytics-admin')
        response = self.client.get(reverse('device_analytics'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total_devices'], 3)
        self.assertEqual(response.json()['total_alerts'], 0)
        self.assertEqual(
            self.client.post(reverse('device_analytics')).status_code,
            405,
        )


class Day7DemoAlertCommandTests(TestCase):
    def setUp(self):
        for device_id, name, device_type, ip_address in (
            ('NP-D5-001', 'Demo Router', Device.DeviceType.ROUTER, '10.50.0.1'),
            ('NP-D5-002', 'Demo Offline Router', Device.DeviceType.ROUTER, '10.50.0.2'),
            ('NP-D6-101', 'Demo Edge Router', Device.DeviceType.ROUTER, '10.50.0.3'),
        ):
            Device.objects.create(
                device_id=device_id,
                device_name=name,
                device_type=device_type,
                ip_address=ip_address,
                location='Demo Lab',
            )

    def test_seed_is_repeatable_and_cleanup_preserves_unrelated_alerts(self):
        previous_alert = Alert.objects.create(
            device_id='NP-D5-001',
            message='Existing learner alert',
        )
        unrelated_demo_alert = Alert.objects.create(
            device_id='NP-D5-001',
            message='[DAY7 DEMO] Learner-created alert not in seed set.',
        )

        first_output = StringIO()
        call_command('seed_day7_alerts', stdout=first_output)
        self.assertIn('Inserted: 4; skipped: 0', first_output.getvalue())
        self.assertEqual(
            Alert.objects.filter(message__startswith='[DAY7 DEMO]').count(),
            5,
        )

        second_output = StringIO()
        call_command('seed_day7_alerts', stdout=second_output)
        self.assertIn('Inserted: 0; skipped: 4', second_output.getvalue())
        self.assertEqual(
            Alert.objects.filter(message__startswith='[DAY7 DEMO]').count(),
            5,
        )
        self.assertIn(
            'Demo alert IDs:',
            first_output.getvalue(),
        )

        call_command('seed_day7_alerts', cleanup_demo_alerts=True)
        self.assertEqual(Alert.objects.count(), 2)
        self.assertTrue(Alert.objects.filter(pk=previous_alert.pk).exists())
        self.assertTrue(Alert.objects.filter(pk=unrelated_demo_alert.pk).exists())
        self.assertFalse(
            Alert.objects.filter(
                device_id__in=[device_id for device_id, _ in DAY_7_DEMO_ALERTS],
                message__in=[message for _, message in DAY_7_DEMO_ALERTS],
            ).exists()
        )

    def test_seed_fails_without_all_referenced_devices(self):
        Device.objects.exclude(device_id='NP-D5-001').delete()

        with self.assertRaises(CommandError):
            call_command('seed_day7_alerts', stdout=StringIO())
        self.assertFalse(Alert.objects.exists())


class DeviceServiceTests(SimpleTestCase):
    def test_device_summary_for_empty_repository(self):
        repository = Mock(spec=DeviceRepository)
        repository.list_devices.return_value = []

        summary = DeviceService(repository).get_device_summary()

        self.assertEqual(
            summary,
            {
                'total_devices': 0,
                'online_count': 0,
                'offline_count': 0,
                'device_types': [],
            },
        )

    def test_device_summary_counts_and_sorts_unique_types(self):
        repository = Mock(spec=DeviceRepository)
        repository.list_devices.return_value = [
            Device(device_type=Device.DeviceType.SWITCH, status=Device.Status.ONLINE),
            Device(device_type=Device.DeviceType.ROUTER, status=Device.Status.OFFLINE),
            Device(device_type=Device.DeviceType.SWITCH, status=Device.Status.ONLINE),
        ]

        summary = DeviceService(repository).get_device_summary()

        self.assertEqual(summary['total_devices'], 3)
        self.assertEqual(summary['online_count'], 2)
        self.assertEqual(summary['offline_count'], 1)
        self.assertEqual(summary['device_types'], ['Router', 'Switch'])

    def test_simulated_probe_returns_deterministic_result(self):
        result = asyncio.run(simulate_device_probe('NP-TEST-01'))

        self.assertEqual(
            result,
            {
                'device_id': 'NP-TEST-01',
                'reachable': True,
                'simulated': True,
            },
        )


class DeviceJsonEndpointTests(TestCase):
    def setUp(self):
        force_login_as_admin(self.client, 'endpoint-admin')
        self.device = Device.objects.create(
            device_id='NP-API-01',
            device_name='API Test Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.30.0.1',
            location='Chennai',
        )

    def test_summary_endpoint_returns_orm_backed_counts(self):
        response = self.client.get(reverse('device_summary'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total_devices'], 1)
        self.assertEqual(response.json()['online_count'], 1)
        self.assertEqual(response.json()['offline_count'], 0)
        self.assertEqual(response.json()['device_types'], ['Router'])

    def test_probe_endpoint_does_not_change_device_status(self):
        response = self.client.get(
            reverse('device_probe', kwargs={'device_id': self.device.device_id})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['device_id'], self.device.device_id)
        self.assertTrue(response.json()['reachable'])
        self.assertTrue(response.json()['simulated'])
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, Device.Status.ONLINE)

    def test_probe_missing_device_returns_json_404(self):
        response = self.client.get(
            reverse('device_probe', kwargs={'device_id': 'NP-MISSING'})
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(),
            {'detail': 'Device NP-MISSING was not found.'},
        )

    def test_status_change_creates_one_alert_for_online_to_offline_transition(self):
        url = reverse('device_status', kwargs={'device_id': self.device.device_id})
        first_response = self.client.patch(
            url,
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )
        repeated_response = self.client.patch(
            url,
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )

        self.assertEqual(first_response.status_code, 200)
        self.assertTrue(first_response.json()['alert_created'])
        self.assertEqual(first_response.json()['alert']['device_id'], self.device.device_id)
        self.assertEqual(repeated_response.status_code, 200)
        self.assertFalse(repeated_response.json()['alert_created'])
        self.assertEqual(Alert.objects.filter(device_id=self.device.device_id).count(), 1)
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, Device.Status.OFFLINE)

    def test_status_endpoint_validates_payload_and_missing_devices(self):
        url = reverse('device_status', kwargs={'device_id': self.device.device_id})

        invalid_response = self.client.patch(
            url,
            data={'status': 'unknown'},
            content_type='application/json',
        )
        missing_response = self.client.patch(
            reverse('device_status', kwargs={'device_id': 'NP-MISSING'}),
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )

        self.assertEqual(invalid_response.status_code, 400)
        self.assertEqual(missing_response.status_code, 404)

    def test_alert_endpoint_returns_persisted_alerts(self):
        Alert.objects.create(
            device_id=self.device.device_id,
            message='Device changed from online to offline.',
        )

        response = self.client.get(reverse('alert_list'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['alerts']), 1)
        self.assertEqual(response.json()['alerts'][0]['device_id'], self.device.device_id)

    def test_failed_alert_creation_rolls_back_status_change(self):
        def create_then_fail(device_id, message):
            Alert.objects.create(device_id=device_id, message=message)
            raise RuntimeError('Simulated alert persistence failure')

        service = DeviceService(DjangoDeviceRepository())
        with patch.object(
            service.repository,
            'create_alert',
            side_effect=create_then_fail,
        ):
            with self.assertRaises(RuntimeError):
                service.update_device_status(
                    self.device.device_id,
                    Device.Status.OFFLINE,
                )

        self.device.refresh_from_db()
        self.assertEqual(self.device.status, Device.Status.ONLINE)
        self.assertFalse(Alert.objects.exists())


class ApiDocumentationTests(TestCase):
    def test_openapi_schema_documents_device_endpoints(self):
        response = self.client.get(reverse('openapi_schema'))

        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema['openapi'], '3.0.3')
        self.assertEqual(schema['info']['title'], 'NetPulse API')
        self.assertIn('/devices/summary/', schema['paths'])
        self.assertIn('/devices/{device_id}/probe/', schema['paths'])
        self.assertIn('/devices/{device_id}/status/', schema['paths'])
        self.assertIn('/alerts/', schema['paths'])
        self.assertIn('/devices/', schema['paths'])
        self.assertIn('/analytics/devices', schema['paths'])
        self.assertIn('/auth/me/', schema['paths'])
        self.assertIn('/health/', schema['paths'])
        self.assertIn('get', schema['paths']['/analytics/devices'])
        self.assertIn('post', schema['paths']['/devices/'])
        self.assertEqual(
            schema['paths']['/devices/']['post']['requestBody']['content']
            ['application/json']['schema']['required'],
            ['device_id', 'name', 'device_type', 'ip_address', 'location'],
        )

    def test_swagger_ui_uses_the_local_openapi_schema(self):
        response = self.client.get(reverse('swagger_ui'))

        self.assertEqual(response.status_code, 200)
        self.assertIn('csrftoken', response.cookies)
        self.assertContains(response, 'NetPulse API documentation')
        self.assertContains(response, reverse('openapi_schema'))
        self.assertContains(response, "request.headers['X-CSRFToken']")


class AuthenticationAndAuthorizationTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(
            device_id='NP-SEC-01',
            device_name='Security Test Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.60.0.1',
            location='Security Lab',
        )
        self.admin = create_test_role_user('admin', 'security-admin')
        self.viewer = create_test_role_user('viewer', 'security-viewer')

    def test_anonymous_pages_redirect_and_json_endpoints_return_401(self):
        page_response = self.client.get(reverse('dashboard'))
        self.assertEqual(page_response.status_code, 302)
        self.assertIn(reverse('auth_login'), page_response['Location'])

        json_urls = (
            (reverse('device_list'), {'HTTP_ACCEPT': 'application/json'}),
            (reverse('device_analytics'), {}),
            (reverse('device_summary'), {}),
            (reverse('alert_list'), {}),
            (reverse('device_probe', kwargs={'device_id': self.device.device_id}), {}),
            (reverse('auth_me'), {}),
        )
        for url, headers in json_urls:
            with self.subTest(url=url):
                response = self.client.get(url, **headers)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    response.json(),
                    {'detail': 'Authentication required.'},
                )

        registration = self.client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-SEC-02',
                    'name': 'Unauthorized Router',
                    'device_type': 'router',
                    'ip_address': '10.60.0.2',
                    'location': 'Security Lab',
                }
            ),
            content_type='application/json',
        )
        status_change = self.client.patch(
            reverse('device_status', kwargs={'device_id': self.device.device_id}),
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )
        self.assertEqual(registration.status_code, 401)
        self.assertEqual(status_change.status_code, 401)
        self.assertEqual(Device.objects.count(), 1)

    def test_health_is_public_and_data_requires_a_role(self):
        health = self.client.get(reverse('health'))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {'status': 'ok'})

        unassigned = get_user_model().objects.create_user(
            username='unassigned-user',
            password=None,
        )
        self.client.force_login(unassigned)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 403)
        profile = self.client.get(reverse('auth_me'))
        self.assertEqual(profile.status_code, 403)
        self.assertEqual(profile.json(), {'detail': 'Permission denied.'})

    def test_login_is_generic_and_profile_never_exposes_hashes(self):
        login_url = reverse('auth_login')
        invalid = self.client.post(
            login_url,
            {'username': self.admin.username, 'password': 'wrong-password'},
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertContains(invalid, 'Unable to sign in with those credentials.')

        password = 'Day9-admin-test-password-42!'
        self.admin.set_password(password)
        self.admin.save(update_fields=['password'])
        response = self.client.post(
            login_url,
            {'username': self.admin.username, 'password': password},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard'))

        profile = self.client.get(reverse('auth_me'))
        self.assertEqual(
            profile.json(),
            {'username': self.admin.username, 'role': 'Admin'},
        )
        self.assertNotIn('password', profile.json())
        self.assertNotIn('password_hash', profile.json())
        self.assertTrue(self.client.cookies['sessionid']['httponly'])
        self.assertEqual(self.client.cookies['sessionid']['samesite'], 'Lax')
        self.assertIn('no-store', profile['Cache-Control'])

    def test_login_rejects_an_external_next_url(self):
        password = 'Day9-admin-test-password-42!'
        self.admin.set_password(password)
        self.admin.save(update_fields=['password'])

        response = self.client.post(
            reverse('auth_login'),
            {
                'username': self.admin.username,
                'password': password,
                'next': 'https://attacker.example/',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard'))

    def test_inactive_account_cannot_log_in(self):
        inactive = get_user_model().objects.create_user(
            username='inactive-viewer',
            password='Day9-inactive-test-password-42!',
            is_active=False,
        )
        inactive.groups.add(self.viewer.groups.first())

        response = self.client.post(
            reverse('auth_login'),
            {
                'username': inactive.username,
                'password': 'Day9-inactive-test-password-42!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Unable to sign in with those credentials.')
        self.assertEqual(self.client.get(reverse('auth_me')).status_code, 401)

    def test_logout_ends_the_session(self):
        self.client.force_login(self.viewer)
        response = self.client.post(reverse('auth_logout'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('auth_login'))
        self.assertEqual(self.client.get(reverse('auth_me')).status_code, 401)

    def test_viewer_can_read_but_cannot_write_or_see_write_controls(self):
        self.client.force_login(self.viewer)

        dashboard = self.client.get(reverse('dashboard'))
        inventory = self.client.get(reverse('device_list'))
        api_inventory = self.client.get(
            reverse('device_list'),
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual(api_inventory.status_code, 200)
        self.assertContains(inventory, 'Security Test Router')
        self.assertNotContains(inventory, 'Add device')
        self.assertNotContains(inventory, 'Register device')
        self.assertNotContains(inventory, 'Save</button>', html=False)

        for url in (
            reverse('device_analytics'),
            reverse('device_summary'),
            reverse('alert_list'),
            reverse('device_probe', kwargs={'device_id': self.device.device_id}),
            reverse('auth_me'),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

        registration = self.client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-SEC-02',
                    'name': 'Viewer Write Attempt',
                    'device_type': 'router',
                    'ip_address': '10.60.0.2',
                    'location': 'Security Lab',
                }
            ),
            content_type='application/json',
        )
        status_api = self.client.patch(
            reverse('device_status', kwargs={'device_id': self.device.device_id}),
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )
        status_form = self.client.post(
            reverse('device_status_form', kwargs={'device_id': self.device.device_id}),
            {'status': Device.Status.OFFLINE},
        )
        self.assertEqual(registration.status_code, 403)
        self.assertEqual(status_api.status_code, 403)
        self.assertEqual(status_form.status_code, 403)
        self.assertFalse(Device.objects.filter(device_id='NP-SEC-02').exists())
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, Device.Status.ONLINE)
        self.assertFalse(Alert.objects.exists())

    def test_admin_can_register_and_update_device_status(self):
        self.client.force_login(self.admin)
        registration = self.client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-SEC-02',
                    'name': 'Admin Registered Router',
                    'device_type': 'router',
                    'ip_address': '10.60.0.2',
                    'location': 'Security Lab',
                }
            ),
            content_type='application/json',
        )
        self.assertEqual(registration.status_code, 201)

        status_api = self.client.patch(
            reverse('device_status', kwargs={'device_id': self.device.device_id}),
            data={'status': Device.Status.OFFLINE},
            content_type='application/json',
        )
        self.assertEqual(status_api.status_code, 200)
        self.assertTrue(status_api.json()['alert_created'])

        inventory = self.client.get(reverse('device_list'))
        self.assertContains(inventory, 'Add device')
        self.assertContains(inventory, 'Register device')
        self.assertContains(inventory, 'Admin')

    def test_html_status_form_updates_through_existing_service(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('device_status_form', kwargs={'device_id': self.device.device_id}),
            {'status': Device.Status.OFFLINE},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'an alert was recorded')
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, Device.Status.OFFLINE)
        self.assertEqual(Alert.objects.filter(device_id=self.device.device_id).count(), 1)

    def test_security_headers_are_present(self):
        response = self.client.get(reverse('auth_login'))

        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertEqual(
            response['Referrer-Policy'],
            'strict-origin-when-cross-origin',
        )

    def test_session_login_and_json_writes_are_csrf_protected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        password = 'Day9-csrf-test-password-42!'
        self.admin.set_password(password)
        self.admin.save(update_fields=['password'])
        login_page = csrf_client.get(reverse('auth_login'))
        csrf_token = login_page.cookies['csrftoken'].value

        rejected_login = csrf_client.post(
            reverse('auth_login'),
            {'username': self.admin.username, 'password': password},
        )
        self.assertEqual(rejected_login.status_code, 403)

        accepted_login = csrf_client.post(
            reverse('auth_login'),
            {'username': self.admin.username, 'password': password},
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(accepted_login.status_code, 302)

        rejected_write = csrf_client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-SEC-02',
                    'name': 'CSRF Protected Router',
                    'device_type': 'router',
                    'ip_address': '10.60.0.2',
                    'location': 'Security Lab',
                }
            ),
            content_type='application/json',
        )
        self.assertEqual(rejected_write.status_code, 403)

        accepted_write = csrf_client.post(
            reverse('device_list'),
            data=json.dumps(
                {
                    'device_id': 'NP-SEC-02',
                    'name': 'CSRF Protected Router',
                    'device_type': 'router',
                    'ip_address': '10.60.0.2',
                    'location': 'Security Lab',
                }
            ),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_client.cookies['csrftoken'].value,
        )
        self.assertEqual(accepted_write.status_code, 201)

    def test_demo_user_seed_hashes_passwords_and_is_idempotent(self):
        admin_password = 'Day9-demo-admin-password-42!'
        viewer_password = 'Day9-demo-viewer-password-84!'
        passwords = {
            'DEMO_ADMIN_PASSWORD': admin_password,
            'DEMO_VIEWER_PASSWORD': viewer_password,
        }
        with patch.dict('os.environ', passwords):
            first = StringIO()
            call_command('seed_users', stdout=first)
            admin_user = get_user_model().objects.get(username='netpulse_admin')
            viewer_user = get_user_model().objects.get(username='netpulse_viewer')
            self.assertTrue(admin_user.check_password(admin_password))
            self.assertTrue(viewer_user.check_password(viewer_password))
            self.assertTrue(admin_user.password.startswith('argon2$'))
            self.assertTrue(admin_user.is_active)
            self.assertTrue(admin_user.is_staff)
            self.assertFalse(viewer_user.is_staff)
            self.assertTrue(admin_user.has_perm('devices.add_device'))
            self.assertTrue(admin_user.has_perm('devices.change_device'))
            self.assertTrue(viewer_user.has_perm('devices.view_device'))
            self.assertFalse(viewer_user.has_perm('devices.add_device'))
            self.assertEqual(admin_user.groups.first().name, ADMIN_GROUP_NAME)
            self.assertEqual(viewer_user.groups.first().name, VIEWER_GROUP_NAME)
            self.assertNotIn(admin_password, first.getvalue())
            self.assertNotIn(viewer_password, first.getvalue())

            changed_password = 'Day9-changed-admin-password-11!'
            admin_user.set_password(changed_password)
            admin_user.save(update_fields=['password'])
            second = StringIO()
            call_command('seed_users', stdout=second)

        admin_user.refresh_from_db()
        self.assertTrue(admin_user.check_password(changed_password))
        self.assertIn('admin=0, viewer=0', second.getvalue())
        self.assertEqual(get_user_model().objects.count(), 4)

    def test_demo_user_seed_requires_distinct_long_passwords(self):
        with patch.dict(
            'os.environ',
            {
                'DEMO_ADMIN_PASSWORD': 'short',
                'DEMO_VIEWER_PASSWORD': 'another-short',
            },
        ):
            with self.assertRaises(CommandError):
                call_command('seed_users', stdout=StringIO())
        self.assertFalse(
            get_user_model().objects.filter(username__startswith='netpulse_').exists()
        )


class RequestTracingTests(TestCase):
    def setUp(self):
        force_login_as_admin(self.client, 'tracing-admin')

    def test_safe_supplied_request_id_is_returned_and_logged(self):
        output = io.StringIO()
        handler = logging.getLogger('netpulse').handlers[0]
        original_stream = handler.stream
        handler.setStream(output)
        try:
            response = self.client.get(
                f'{reverse("device_summary")}?token=FAKE-QUERY-SECRET',
                HTTP_X_REQUEST_ID='lab-trace-401',
            )
        finally:
            handler.setStream(original_stream)

        self.assertEqual(response['X-Request-ID'], 'lab-trace-401')
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        completed = next(event for event in events if event['event'] == 'request_completed')
        self.assertEqual(completed['request_id'], 'lab-trace-401')
        self.assertEqual(completed['method'], 'GET')
        self.assertEqual(completed['path'], 'devices/summary/')
        self.assertEqual(completed['status_code'], 200)
        self.assertIn('duration_ms', completed)
        self.assertIn('timestamp', completed)
        self.assertEqual(completed['level'], 'info')
        self.assertNotIn('FAKE-QUERY-SECRET', output.getvalue())

    def test_status_events_share_request_id_after_atomic_commit(self):
        Device.objects.create(
            device_id='NP-TRACE-01',
            device_name='Tracing Test Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='10.40.0.1',
            location='Test Lab',
        )
        output = io.StringIO()
        handler = logging.getLogger('netpulse').handlers[0]
        original_stream = handler.stream
        handler.setStream(output)
        try:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.patch(
                    reverse('device_status', kwargs={'device_id': 'NP-TRACE-01'}),
                    data={'status': Device.Status.OFFLINE},
                    content_type='application/json',
                    HTTP_X_REQUEST_ID='lab-status-401',
                )
                repeated_response = self.client.patch(
                    reverse('device_status', kwargs={'device_id': 'NP-TRACE-01'}),
                    data={'status': Device.Status.OFFLINE},
                    content_type='application/json',
                    HTTP_X_REQUEST_ID='lab-status-repeat',
                )
        finally:
            handler.setStream(original_stream)

        self.assertEqual(response['X-Request-ID'], 'lab-status-401')
        self.assertEqual(repeated_response['X-Request-ID'], 'lab-status-repeat')
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        traced_events = [event for event in events if event['request_id'] == 'lab-status-401']
        self.assertEqual(
            {event['event'] for event in traced_events},
            {'device_status_changed', 'offline_alert_created', 'request_completed'},
        )
        repeated_events = [
            event for event in events if event['request_id'] == 'lab-status-repeat'
        ]
        self.assertEqual(
            [event['event'] for event in repeated_events],
            ['request_completed'],
        )

    def test_invalid_or_missing_request_id_is_replaced_with_generated_id(self):
        for headers in ({}, {'HTTP_X_REQUEST_ID': 'invalid id'}):
            with self.subTest(headers=headers):
                response = self.client.get(reverse('device_summary'), **headers)
                self.assertRegex(response['X-Request-ID'], re.compile(r'^[a-f0-9]{32}$'))

    def test_not_found_logs_one_warning_with_correlated_request_id(self):
        output = io.StringIO()
        handler = logging.getLogger('netpulse').handlers[0]
        original_stream = handler.stream
        handler.setStream(output)
        try:
            response = self.client.get(
                reverse('device_probe', kwargs={'device_id': 'NP-UNKNOWN'}),
                HTTP_X_REQUEST_ID='lab-not-found-401',
            )
        finally:
            handler.setStream(original_stream)

        self.assertEqual(response.status_code, 404)
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        warnings = [event for event in events if event['level'] == 'warning']
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]['event'], 'device_not_found')
        self.assertEqual(warnings[0]['device_id'], 'NP-UNKNOWN')
        self.assertEqual(warnings[0]['request_id'], 'lab-not-found-401')
        completed = next(event for event in events if event['event'] == 'request_completed')
        self.assertEqual(completed['status_code'], 404)

    def test_redaction_masks_sensitive_fields_in_rendered_json_log(self):
        output = io.StringIO()
        handler = logging.getLogger('netpulse').handlers[0]
        original_stream = handler.stream
        handler.setStream(output)
        try:
            structlog.get_logger('netpulse.tests').info(
                'redaction_check',
                token='DEMO-DO-NOT-USE',
                device_id='RTR-TEST',
            )
        finally:
            handler.setStream(original_stream)

        event = json.loads(output.getvalue())
        self.assertEqual(event['token'], '***')
        self.assertEqual(event['device_id'], 'RTR-TEST')
        self.assertNotIn('DEMO-DO-NOT-USE', output.getvalue())

    def test_redaction_processor_is_case_insensitive_and_recursive(self):
        event = redact_sensitive_fields(
            None,
            'info',
            {
                'event': 'redaction_check',
                'API_KEY': 'fake-key',
                'nested': [{'Authorization': 'fake-auth', 'safe': 'value'}],
            },
        )

        self.assertEqual(event['API_KEY'], '***')
        self.assertEqual(event['nested'][0]['Authorization'], '***')
        self.assertEqual(event['nested'][0]['safe'], 'value')

    @override_settings(ROOT_URLCONF='devices.test_urls')
    def test_unexpected_error_logs_safe_type_and_completion(self):
        output = io.StringIO()
        handler = logging.getLogger('netpulse').handlers[0]
        original_stream = handler.stream
        handler.setStream(output)
        self.client.raise_request_exception = False
        try:
            response = self.client.get(
                '/test-error/?secret=FAKE-QUERY-SECRET',
                HTTP_X_REQUEST_ID='lab-error-401',
            )
        finally:
            handler.setStream(original_stream)

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response['X-Request-ID'], 'lab-error-401')
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        errors = [event for event in events if event['event'] == 'request_unhandled_exception']
        self.assertEqual(len(errors), 1)
        error = next(event for event in events if event['event'] == 'request_unhandled_exception')
        self.assertEqual(error['error_type'], 'RuntimeError')
        self.assertEqual(error['request_id'], 'lab-error-401')
        self.assertTrue(error['stack_trace'])
        self.assertNotIn('Test-only exception message', output.getvalue())
        self.assertNotIn('FAKE-QUERY-SECRET', output.getvalue())
        completed = next(event for event in events if event['event'] == 'request_completed')
        self.assertEqual(completed['status_code'], 500)
        self.assertEqual(completed['path'], 'test-error/')
