from django.urls import path

from . import views


app_name = 'devices'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('devices/', views.device_list, name='list'),
]
