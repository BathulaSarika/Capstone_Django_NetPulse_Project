import os
from pathlib import Path

import django
from django.core.management import call_command
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / '.env')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netpulse_django.settings')
django.setup()


def main():
    call_command('seed_users')


if __name__ == '__main__':
    main()
