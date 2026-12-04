import os

from django.core.management.base import BaseCommand, CommandError

from devices.demo_users import seed_demo_users


class Command(BaseCommand):
    help = 'Create the local NetPulse Admin and Viewer demo accounts.'

    def handle(self, *args, **options):
        try:
            result = seed_demo_users(
                os.environ.get('DEMO_ADMIN_PASSWORD', ''),
                os.environ.get('DEMO_VIEWER_PASSWORD', ''),
            )
        except ValueError as error:
            raise CommandError(str(error)) from error

        created = result['created']
        skipped = result['skipped']
        self.stdout.write(
            self.style.SUCCESS(
                'Users created: '
                f'admin={created["admin"]}, viewer={created["viewer"]}; '
                'existing users skipped: '
                f'admin={skipped["admin"]}, viewer={skipped["viewer"]}'
            )
        )
