"""
URL configuration for netpulse_django project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from devices import api_docs
from devices import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('openapi.json', api_docs.openapi_schema, name='openapi_schema'),
    path('docs/', api_docs.swagger_ui, name='swagger_ui'),
    path('', views.dashboard, name='dashboard'),
    path('analytics/devices', views.device_analytics_api, name='device_analytics'),
    path('alerts/', views.alert_list_api, name='alert_list'),
    path('devices/summary/', views.device_summary_api, name='device_summary'),
    path(
        'devices/<str:device_id>/status/',
        views.device_status_api,
        name='device_status',
    ),
    path(
        'devices/<str:device_id>/probe/',
        views.device_probe_api,
        name='device_probe',
    ),
    path('devices/', views.device_list, name='device_list'),
]
