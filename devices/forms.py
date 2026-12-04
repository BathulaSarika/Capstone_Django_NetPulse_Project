from django import forms
from django.core.exceptions import ValidationError

from .models import Device


class CaseInsensitiveChoiceField(forms.ChoiceField):
    def to_python(self, value):
        return super().to_python(value).casefold()


class DeviceRegistrationForm(forms.Form):
    device_id = forms.CharField(max_length=20, label='Device ID')
    name = forms.CharField(max_length=100, label='Device name')
    device_type = CaseInsensitiveChoiceField(
        choices=[(value.casefold(), value) for value in Device.DeviceType.values],
        label='Device type',
    )
    ip_address = forms.GenericIPAddressField(protocol='both', label='IP address')
    status = CaseInsensitiveChoiceField(
        choices=[(value.casefold(), value) for value in Device.Status.values],
        initial='online',
        required=False,
        label='Status',
    )
    location = forms.CharField(max_length=100)

    def clean_device_id(self):
        device_id = self.cleaned_data['device_id'].strip()
        if Device.objects.filter(device_id=device_id).exists():
            raise ValidationError(
                'A device with this ID already exists.',
                code='unique',
            )
        return device_id

    def clean_device_type(self):
        device_type = self.cleaned_data['device_type'].strip().casefold()
        return device_type

    def clean_status(self):
        status = self.cleaned_data.get('status', '').strip().casefold() or 'online'
        return status

    def save(self):
        if not self.is_valid():
            raise ValueError('Cannot save an invalid device registration form.')

        data = self.cleaned_data
        return Device.objects.create(
            device_id=data['device_id'],
            device_name=data['name'],
            device_type=data['device_type'].title(),
            ip_address=data['ip_address'],
            status=data['status'].title(),
            location=data['location'].strip(),
        )


class DeviceStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Device.Status.choices)
