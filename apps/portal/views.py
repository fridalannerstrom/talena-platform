from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.urls import reverse
from django.http import HttpResponseRedirect
from django.views.decorators.http import require_http_methods

from apps.accounts.models import Company, CompanyHaileyIntegration, CompanyMember
from apps.core.utils.auth import is_admin as is_admin_user

from .forms import AccountForm, ProfileImageForm


@login_required
@require_http_methods(["GET", "POST"])
def integrations(request):
    user_is_admin = is_admin_user(request.user)
    memberships = CompanyMember.objects.filter(user=request.user).select_related("company")
    company = None

    if user_is_admin and request.GET.get("company_id"):
        company = Company.objects.filter(pk=request.GET["company_id"]).first()
    elif not user_is_admin:
        membership = memberships.filter(role=CompanyMember.ROLE_ADMIN).first()
        if membership:
            company = membership.company

    if company and not user_is_admin and not memberships.filter(
        company=company, role=CompanyMember.ROLE_ADMIN
    ).exists():
        company = None

    integrations_companies = Company.objects.order_by("name") if user_is_admin else []
    integration = None
    error = ""
    if company:
        integration, _created = CompanyHaileyIntegration.objects.get_or_create(company=company)

    if request.method == "POST":
        if not company:
            error = _("Only a company administrator can manage integrations.")
        else:
            token = request.POST.get("api_token", "").strip()
            active = request.POST.get("is_active") == "on"
            if token:
                integration.set_api_token(token)
            if active and not (token or integration.is_configured):
                error = _("Add a Hailey API key before activating the integration.")
            else:
                integration.is_active = active
                integration.save()
                messages.success(request, _("Hailey integration settings saved."))
                target = reverse("portal:integrations")
                if user_is_admin:
                    target = f"{target}?company_id={company.pk}"
                return HttpResponseRedirect(target)

    return render(request, "customer/portal/integrations.html", {
        "company": company,
        "companies": integrations_companies,
        "integration": integration,
        "error": error,
        "can_manage_integrations": bool(company),
        "user_is_admin": user_is_admin,
    })


@login_required
def portal_settings(request):
    user = request.user
    profile = user.profile

    is_admin = is_admin_user(user)

    requested_mode = (
        request.GET.get("mode")
        or ""
    ).strip().lower()

    if is_admin:
        # Interna admins kan växla mellan workspace och admin.
        if requested_mode in {"workspace", "admin"}:
            request.session["talena_mode"] = requested_mode

        active_mode = request.session.get(
            "talena_mode",
            "admin",
        )

        # Säker fallback om sessionen skulle innehålla något oväntat.
        if active_mode not in {"workspace", "admin"}:
            active_mode = "admin"
            request.session["talena_mode"] = active_mode

    else:
        # Externa kunder får aldrig adminläget.
        active_mode = "workspace"

    template_name = (
        "admin/portal/settings.html"
        if active_mode == "admin"
        else "customer/portal/settings.html"
    )

    account_form = AccountForm(
        instance=user
    )

    image_form = ProfileImageForm(
        instance=profile
    )

    password_form = PasswordChangeForm(
        user=user
    )

    if request.method == "POST":
        form_type = request.POST.get(
            "form_type"
        )

        if form_type == "avatar":
            image_form = ProfileImageForm(
                request.POST,
                request.FILES,
                instance=profile,
            )

            if image_form.is_valid():
                image_form.save()

                messages.success(
                    request,
                    _("Profile photo updated."),
                )

                return redirect(
                    "portal:settings"
                )

            messages.error(
                request,
                _(
                    "Could not upload image. "
                    "Please try again."
                ),
            )

        elif form_type == "remove_avatar":
            if profile.image:
                profile.image.delete(
                    save=False
                )

                profile.image = None

                profile.save(
                    update_fields=["image"]
                )

            messages.success(
                request,
                _("Profile photo removed."),
            )

            return redirect(
                "portal:settings"
            )

        elif form_type == "profile":
            account_form = AccountForm(
                request.POST,
                instance=user,
            )

            image_form = ProfileImageForm(
                request.POST,
                request.FILES,
                instance=profile,
            )

            if (
                account_form.is_valid()
                and image_form.is_valid()
            ):
                account_form.save()
                image_form.save()

                messages.success(
                    request,
                    _("Settings updated."),
                )

                return redirect(
                    "portal:settings"
                )

            messages.error(
                request,
                _("Please correct the errors below."),
            )

        elif form_type == "password":
            password_form = PasswordChangeForm(
                user=user,
                data=request.POST,
            )

            if password_form.is_valid():
                password_form.save()

                update_session_auth_hash(
                    request,
                    user,
                )

                messages.success(
                    request,
                    _("Password updated successfully."),
                )

                return redirect(
                    "portal:settings"
                )

            messages.error(
                request,
                _(
                    "Please correct the password "
                    "errors below."
                ),
            )

        else:
            messages.error(
                request,
                _("Unknown form submission."),
            )

    return render(
        request,
        template_name,
        {
            "account_form": account_form,
            "image_form": image_form,
            "password_form": password_form,
            "is_admin": is_admin,
            "active_mode": active_mode,
        },
    )
