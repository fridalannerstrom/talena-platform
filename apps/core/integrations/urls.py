from django.urls import path
from . import views
from .hailey_webhook import hailey_employee_changed

app_name = "integrations"

urlpatterns = [
    path("sova/ingest/", views.sova_ingest, name="sova_ingest"),
    path("hailey/<uuid:webhook_token>/webhook/", hailey_employee_changed, name="hailey_webhook"),
]
