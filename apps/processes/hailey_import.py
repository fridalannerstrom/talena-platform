from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.activity.models import ActivityEvent
from apps.activity.services import log_event
from apps.accounts.utils.org_access import get_company_for_user, user_can_edit_process
from apps.core.integrations.hailey import HaileyApiError, HaileyClient
from apps.processes.automatic_invitations import automatic_invitation_enabled
from apps.core.utils.auth import is_admin
from apps.processes.models import Candidate, HaileyEmployeeLink, TestInvitation, TestProcess


MAX_HAILEY_IMPORT_ROWS = 500


def _is_in_service(status):
    normalized = " ".join(str(status or "").casefold().replace("_", " ").split())
    return normalized in {"in service", "inservice"}


def _employees_for_import(process, employees, *, show_all=False):
    existing_by_email = {
        invitation.candidate.email.strip().casefold(): invitation
        for invitation in (
            TestInvitation.objects
            .filter(process=process)
            .select_related("candidate")
        )
    }
    seen_emails = set()
    rows = []

    for employee in employees:
        employee_id = employee.get("employee_id", "")
        first_name = employee.get("first_name", "")
        last_name = employee.get("last_name", "")
        email = employee.get("email", "")
        status = employee.get("employment_status", "")
        if not show_all and not _is_in_service(status):
            continue
        selectable = bool(employee_id and first_name and email)
        note = ""

        if not selectable:
            note = "Saknar Hailey-ID, förnamn eller e-postadress."
        elif len(first_name) > 80 or len(last_name) > 80 or len(email) > 254:
            selectable = False
            note = "Uppgifterna överskrider Talenas tillåtna längd."
        else:
            try:
                validate_email(email)
            except ValidationError:
                selectable = False
                note = "E-postadressen är ogiltig."

        invitation = existing_by_email.get(email)
        if invitation:
            selectable = False
            note = (
                "Personen har tidigare tagits bort från projektet."
                if invitation.removed_from_process_at
                else "Personen finns redan i projektet."
            )
        elif email and email.casefold() in seen_emails:
            selectable = False
            note = "E-postadressen förekommer flera gånger i Haileys lista."

        if email:
            seen_emails.add(email.casefold())

        rows.append({
            "employee_id": employee_id,
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "employment_status": status,
            "selectable": selectable,
            "note": note,
        })

    return rows


def _render_import_modal(request, process, *, employees=None, error="", status=200):
    response = render(request, "customer/processes/_hailey_employee_import_modal.html", {
        "process": process,
        "employees": employees or [],
        "error": error,
        "is_swedish": (request.LANGUAGE_CODE or "").startswith("sv"),
        "automatic_invitation_enabled": automatic_invitation_enabled(process),
        "show_all_hailey_employees": request.GET.get("show_all") == "1",
    }, status=status)
    return response


@login_required
@require_http_methods(["GET", "POST"])
def process_import_hailey_employees(request, pk):
    """Import selected Hailey employees and honor the project auto-invitation setting."""

    process = get_object_or_404(TestProcess, pk=pk)
    if process.is_historical:
        return HttpResponseForbidden("Historical projects are read-only.")

    company = process.company if is_admin(request.user) else get_company_for_user(request.user)
    if not company or process.company_id != company.pk:
        return HttpResponseForbidden("You do not have access to this project.")
    if not user_can_edit_process(request.user, company, process):
        return HttpResponseForbidden("You do not have permission to edit this project.")

    integration = getattr(company, "hailey_integration", None)
    if not integration or not integration.is_enabled or not integration.is_active or not integration.is_configured:
        return HttpResponseForbidden("Hailey integration is not active for this company.")

    try:
        employees = HaileyClient(token=integration.get_api_token()).get_employees()
    except HaileyApiError as exc:
        if request.method == "POST":
            return JsonResponse({"ok": False, "errors": [str(exc)]}, status=400)
        return _render_import_modal(request, process, error=str(exc))

    show_all = request.GET.get("show_all") == "1"
    rows = _employees_for_import(process, employees, show_all=show_all)

    if request.method == "GET":
        return _render_import_modal(request, process, employees=rows)

    selected_ids = list(dict.fromkeys(request.POST.getlist("employee_ids")))
    if not selected_ids:
        return JsonResponse({"ok": False, "errors": ["Välj minst en medarbetare att lägga till."]}, status=400)
    if len(selected_ids) > MAX_HAILEY_IMPORT_ROWS:
        return JsonResponse({"ok": False, "errors": [f"Du kan lägga till högst {MAX_HAILEY_IMPORT_ROWS} medarbetare åt gången."]}, status=400)

    eligible_by_id = {
        row["employee_id"]: row
        for row in rows
        if row["selectable"]
    }
    unknown_ids = [employee_id for employee_id in selected_ids if employee_id not in eligible_by_id]
    if unknown_ids:
        return JsonResponse({"ok": False, "errors": ["Listan har ändrats eller innehåller ogiltiga val. Uppdatera sidan och försök igen."]}, status=400)

    added_count = 0
    skipped_count = 0
    for employee_id in selected_ids:
        employee = eligible_by_id[employee_id]
        email = employee["email"].strip().lower()
        candidate = Candidate.objects.filter(email__iexact=email).first()
        if candidate is None:
            candidate, _candidate_created = Candidate.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": employee["first_name"],
                    "last_name": employee["last_name"],
                },
            )
        invitation, created = TestInvitation.objects.get_or_create(
            process=process,
            candidate=candidate,
            defaults={"source": "invited", "status": "created"},
        )
        # Record the stable Hailey identity even if the invitation already
        # existed, so previously added employees can receive later updates.
        HaileyEmployeeLink.objects.update_or_create(
            integration=integration,
            employee_id=employee_id,
            defaults={"candidate": candidate},
        )
        if not created:
            skipped_count += 1
            continue

        log_event(
            company=process.company,
            verb=ActivityEvent.Verb.CANDIDATE_ADDED,
            actor=request.user,
            process=process,
            candidate=candidate,
            invitation=invitation,
            meta={"source": "hailey_employee_import"},
        )
        added_count += 1

    return JsonResponse({
        "ok": True,
        "added_count": added_count,
        "skipped_count": skipped_count,
        "automatic_invitation_enabled": automatic_invitation_enabled(process),
        "redirect_url": reverse("processes:process_detail", kwargs={"pk": process.pk}),
    })
