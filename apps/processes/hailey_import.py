from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.activity.models import ActivityEvent
from apps.activity.services import log_event
from apps.core.integrations.hailey import HaileyApiError, HaileyClient
from apps.core.utils.auth import is_admin
from apps.processes.automatic_invitations import automatic_invitation_enabled
from apps.processes.models import Candidate, TestInvitation, TestProcess


MAX_HAILEY_IMPORT_ROWS = 500


def _employees_for_import(process, employees):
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


def _render_import_page(request, process, *, employees=None, error=""):
    return render(request, "customer/processes/hailey_employee_import.html", {
        "process": process,
        "process_base_layout": (
            "admin/core/layouts/admin_base.html"
            if is_admin(request.user) else ""
        ),
        "active": "overview",
        "employees": employees or [],
        "error": error,
        "auto_invitation_enabled": automatic_invitation_enabled(process),
        "is_swedish": (request.LANGUAGE_CODE or "").startswith("sv"),
        "back_url": reverse("processes:process_detail", kwargs={"pk": process.pk}),
    })


@login_required
@require_http_methods(["GET", "POST"])
def process_import_hailey_employees(request, pk):
    """Import selected Hailey employees into a project, without sending tests."""

    process = get_object_or_404(TestProcess, pk=pk)
    if not is_admin(request.user):
        return HttpResponseForbidden("Hailey sandbox import is limited to Talena admins.")
    if process.is_historical:
        return HttpResponseForbidden("Historical projects are read-only.")
    if not process.company_id:
        return HttpResponseForbidden("The project is not connected to a company.")

    try:
        employees = HaileyClient().get_employees()
    except HaileyApiError as exc:
        return _render_import_page(request, process, error=str(exc))

    rows = _employees_for_import(process, employees)

    if request.method == "GET":
        return _render_import_page(request, process, employees=rows)

    selected_ids = list(dict.fromkeys(request.POST.getlist("employee_ids")))
    if not selected_ids:
        return _render_import_page(
            request,
            process,
            employees=rows,
            error="Välj minst en medarbetare att lägga till.",
        )
    if len(selected_ids) > MAX_HAILEY_IMPORT_ROWS:
        return _render_import_page(
            request,
            process,
            employees=rows,
            error=f"Du kan lägga till högst {MAX_HAILEY_IMPORT_ROWS} medarbetare åt gången.",
        )

    eligible_by_id = {
        row["employee_id"]: row
        for row in rows
        if row["selectable"]
    }
    unknown_ids = [employee_id for employee_id in selected_ids if employee_id not in eligible_by_id]
    if unknown_ids:
        return _render_import_page(
            request,
            process,
            employees=rows,
            error="Listan har ändrats eller innehåller ogiltiga val. Uppdatera sidan och försök igen.",
        )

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

    if added_count:
        messages.success(
            request,
            f"{added_count} medarbetare har lagts till i projektet. Inga tester har skickats.",
        )
    if skipped_count:
        messages.info(
            request,
            f"{skipped_count} medarbetare fanns redan i projektet och lades inte till igen.",
        )

    return redirect("processes:process_detail", pk=process.pk)
