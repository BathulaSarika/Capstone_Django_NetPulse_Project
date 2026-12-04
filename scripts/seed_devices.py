import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netpulse_django.settings')

import django

django.setup()

from devices.seed_data import seed_day_5_devices


if __name__ == '__main__':
    seed_day_5_devices(sys.stdout)
