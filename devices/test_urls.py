from django.urls import path


def raise_unexpected_error(_request):
    raise RuntimeError('Test-only exception message must not be logged')


urlpatterns = [
    path('test-error/', raise_unexpected_error),
]
