from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
import uuid
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from apps.accounts.models import CompanyHaileyIntegration, CompanyMember
from apps.core.utils.auth import is_admin as is_admin_user

from .forms import AccountForm, ProfileImageForm


@login_required
@require_http_methods(["GET", "POST"])
def integrations(request):
    user_is_admin = is_admin_user(request.user)
    if user_is_admin:
        return redirect("accounts:company_list")

    integration = CompanyHaileyIntegration.objects.filter(
        company__memberships__user=request.user,
        is_enabled=True,
    ).select_related("company", "responsible_member__user").first()
    if not integration:
        return HttpResponseForbidden(_("No integrations are enabled for your company."))

    company = integration.company
    membership = CompanyMember.objects.filter(company=company, user=request.user).first()
    if not membership:
        return HttpResponseForbidden(_("You do not have access to this company integration."))
    error = ""
    can_manage = bool(integration and integration.responsible_member_id == membership.pk)

    if request.method == "POST":
        if not integration:
            return HttpResponseForbidden(_("No integrations are enabled for this company."))
        if not can_manage:
            return HttpResponseForbidden(_("Only the assigned integration contact can manage the API key."))
        elif request.POST.get("rotate_webhook") == "1":
            if not settings.HAILEY_WEBHOOK_SYNC_ENABLED:
                return HttpResponseForbidden(_("Hailey webhooks are not enabled."))
            integration.webhook_token = uuid.uuid4()
            integration.save(update_fields=["webhook_token", "updated_at"])
            messages.success(request, _("A new Hailey webhook URL has been created. Update it in Hailey."))
            return redirect("portal:integrations")
        else:
            token = request.POST.get("api_token", "").strip()
            active = request.POST.get("is_active") == "on"
            if token:
                integration.set_api_token(token)
            if active and not (token or integration.is_configured):
                error = _("Add a Hailey API key before activating the integration.")
            else:
                integration.is_active = active
                integration.save(update_fields=["encrypted_api_token", "is_active", "updated_at"])
                messages.success(request, _("Hailey integration settings saved."))
                return redirect("portal:integrations")

    return render(request, "customer/portal/integrations.html", {
        "company": company,
        "integration": integration,
        "error": error,
        "can_manage_integration": can_manage,
        "hailey_webhook_url": (
            request.build_absolute_uri(reverse(
                "integrations:hailey_webhook",
                kwargs={"webhook_token": integration.webhook_token},
            ))
            if (
                settings.HAILEY_WEBHOOK_SYNC_ENABLED
                and can_manage
                and integration.is_active
                and integration.is_configured
            )
            else ""
        ),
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
