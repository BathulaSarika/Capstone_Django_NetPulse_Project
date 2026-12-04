from django.core.management.base import BaseCommand

from devices.demo_alerts import (
    remove_day_7_demo_alerts,
    seed_day_7_demo_alerts,
)


class Command(BaseCommand):
    help = 'Seed or remove only the marked Day 7 demo alerts.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--cleanup-demo-alerts',
            action='store_true',
            help='Remove only the exact Day 7 demo alerts.',
        )

    def handle(self, *args, **options):
        if options['cleanup_demo_alerts']:
            deleted = remove_day_7_demo_alerts()
            self.stdout.write(f'Deleted demo alerts: {deleted}')
            return

        inserted_ids, skipped = seed_day_7_demo_alerts()
        inserted = len(inserted_ids)
        self.stdout.write(f'Inserted: {inserted}; skipped: {skipped}')
        self.stdout.write(
            'Demo alert IDs: '
            + (', '.join(str(alert_id) for alert_id in inserted_ids) or 'none')
        )
