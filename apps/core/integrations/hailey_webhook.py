"""Receive Hailey change notifications for employees imported into Talena."""

from __future__ import annotations

import json
import logging

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.accounts.models import CompanyHaileyIntegration
from apps.core.integrations.hailey import HaileyApiError, HaileyClient
from apps.processes.models import HaileyEmployeeLink


logger = logging.getLogger(__name__)
MAX_WEBHOOK_BODY_BYTES = 16_384


@csrf_exempt
@require_POST
def hailey_employee_changed(request, webhook_token):
    if not settings.HAILEY_WEBHOOK_SYNC_ENABLED:
        return JsonResponse({"status": "disabled"}, status=404)

    # Hailey's documented callback has no signature header. The per-company
    # UUID in the URL acts as a high-entropy bearer secret.
    integration = CompanyHaileyIntegration.objects.filter(
        webhook_token=webhook_token,
        is_enabled=True,
        is_active=True,
        encrypted_api_token__gt="",
    ).first()
    if not integration:
        return JsonResponse({"status": "ignored"}, status=404)

    content_length = request.META.get("CONTENT_LENGTH")
    if content_length and content_length.isdigit() and int(content_length) > MAX_WEBHOOK_BODY_BYTES:
        return JsonResponse({"error": "payload too large"}, status=413)
    if len(request.body) > MAX_WEBHOOK_BODY_BYTES:
        return JsonResponse({"error": "payload too large"}, status=413)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "invalid json"}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "invalid payload"}, status=400)

    employee_id = str(payload.get("employeeId") or payload.get("employee_id") or "").strip()
    if not employee_id:
        # Company-level changes do not identify a candidate. Acknowledge them;
        # employee updates are refreshed individually from the Hailey API.
        return JsonResponse({"status": "ignored", "reason": "no employee id"})

    link = HaileyEmployeeLink.objects.filter(
        integration=integration,
        employee_id=employee_id,
    ).select_related("candidate").first()
    if not link:
        return JsonResponse({"status": "ignored", "reason": "employee not imported"})

    try:
        employee = HaileyClient(token=integration.get_api_token()).get_employee(employee_id)
    except HaileyApiError as exc:
        logger.warning("Hailey webhook refresh failed for link %s: %s", link.pk, str(exc))
        return JsonResponse({"error": "employee refresh failed"}, status=503)

    # Guard against a malformed callback/API response mapping to another
    # person. Never store or log Hailey's full employee response.
    if employee.get("employee_id") != employee_id:
        return JsonResponse({"error": "employee id mismatch"}, status=502)

    candidate = link.candidate
    update_fields = []
    first_name = employee.get("first_name", "")
    last_name = employee.get("last_name", "")
    email = employee.get("email", "")

    if first_name and len(first_name) <= 80 and candidate.first_name != first_name:
        candidate.first_name = first_name
        update_fields.append("first_name")
    if len(last_name) <= 80 and candidate.last_name != last_name:
        candidate.last_name = last_name
        update_fields.append("last_name")

    if email and len(email) <= 254:
        try:
            validate_email(email)
        except ValidationError:
            email = ""
        if email and email.casefold() != candidate.email.casefold():
            email_taken = candidate.__class__.objects.filter(email__iexact=email).exclude(pk=candidate.pk).exists()
            if not email_taken:
                candidate.email = email
                update_fields.append("email")
            else:
                logger.warning("Hailey webhook email update skipped for link %s due to existing candidate", link.pk)

    if update_fields:
        candidate.save(update_fields=update_fields)

    return JsonResponse({"status": "updated", "updated_fields": update_fields})
