from django.urls import path
from . import views, branding_views
from . import user_language_views
from apps.processes.automatic_invitations import (
    capture_automatic_candidate_invitations,
)

app_name = "accounts"

urlpatterns = [
    # =========================================================================
    # USERS / CUSTOMERS (ADMIN)
    # =========================================================================
    path("customers/", views.admin_customers_list, name="admin_customers_list"),
    path("customers/new/", views.admin_customers_create, name="admin_customers_create"),

    # User detail (admin)
    path("users/<int:pk>/", views.admin_user_detail, name="admin_user_detail"),
    path("users/<int:user_pk>/language/", user_language_views.set_user_language, name="admin_user_language"),

    # =========================================================================
    # PROCESSES & CANDIDATES (ADMIN)
    # =========================================================================
    path(
        "processes/<int:pk>/integrity-guard-visibility/",
        views.project_integrity_guard_visibility,
        name="project_integrity_guard_visibility",
    ),
    path("processes/<int:pk>/", views.admin_process_detail, name="admin_process_detail"),
    path(
        "processes/<int:process_pk>/candidates/<int:candidate_pk>/",
        views.admin_candidate_detail,
        name="admin_candidate_detail",
    ),

    # =========================================================================
    # INVITES (PUBLIC)
    # =========================================================================
    path("invite/accept/<uidb64>/<token>/", views.accept_invite, name="accept_invite"),
    path("invite/preview/", views.account_invitation_preview, name="account_invitation_preview"),
    path("companies/<int:company_pk>/invite/preview/", views.account_invitation_preview, name="company_account_invitation_preview"),
    path("invite/<uuid:invite_id>/", views.accept_invite_uuid, name="accept_invite_uuid"),
    # A malformed/unknown token should reach the same helpful state, not 404.
    path("invite/<path:invalid_path>", views.invalid_invite_link, name="invalid_invite_link"),

    # =========================================================================
    # COMPANIES (ADMIN)
    # =========================================================================
    path("companies/", views.company_list, name="company_list"),
    path("companies/create/", views.company_create, name="company_create"),
    path("companies/<int:pk>/", views.company_detail, name="company_detail"),
    path("companies/<int:company_pk>/integrations/", views.company_integrations, name="company_integrations"),
    path("companies/<int:company_pk>/rename/", views.company_rename, name="company_rename"),
    path(
        "companies/<int:company_pk>/orgunits/<int:unit_pk>/rename/",
        views.orgunit_rename, name="orgunit_rename",
    ),
    path(
        "companies/<int:company_pk>/orgunits/<int:unit_pk>/delete/",
        views.orgunit_delete, name="orgunit_delete",
    ),
    path(
        "companies/<int:pk>/integrity-guard-visibility/",
        views.company_integrity_guard_visibility,
        name="company_integrity_guard_visibility",
    ),

    path(
        "companies/<int:company_pk>/branding/",
        branding_views.company_branding_settings,
        name="company_branding_settings",
    ),
    path(
        "companies/<int:company_pk>/branding/asset/<str:kind>/",
        branding_views.company_branding_asset,
        name="company_branding_asset",
    ),

    path(
        "companies/<int:company_pk>/members/<int:user_pk>/remove/",
        views.company_member_remove,
        name="company_member_remove",
    ),
    path(
        "companies/<int:company_pk>/members/<int:user_pk>/role/",
        views.company_member_update_role,
        name="company_member_update_role",
    ),
    path(
        "companies/<int:company_pk>/orgunits/move/",
        views.orgunit_move,
        name="orgunit_move",
    ),
    path("companies/<int:pk>/account-structure/", views.company_account_structure, name="company_account_structure"),
    path("companies/<int:pk>/user-access/", views.company_user_access, name="company_user_access"),

    # AJAX endpoints för user access (sparar direkt)
    path("companies/<int:company_pk>/user-access/set/", views.company_user_access_set, name="company_user_access_set"),
    path("companies/<int:company_pk>/user-access/state/", views.company_user_access_state, name="company_user_access_state"),

    path("companies/<int:pk>/users/", views.company_users, name="company_users"),
    path("companies/<int:pk>/stats/", views.company_stats, name="company_stats"),
    path(
    "users/<int:user_pk>/processes/new/",
    views.admin_process_create_for_user,
    name="admin_process_create_for_user",
    ),
    path("processes/<int:pk>/edit/", views.admin_process_update, name="admin_process_update"),
    path("processes/<int:pk>/", views.admin_process_detail, name="admin_process_detail"),
    path("processes/<int:pk>/send-tests/", views.admin_process_send_tests, name="admin_process_send_tests"),
    path("processes/<int:process_id>/remove/<int:candidate_id>/", views.admin_remove_candidate_from_process, name="admin_remove_candidate_from_process"),
    path("processes/<int:process_id>/verify-sova-revocation/<int:candidate_id>/", views.admin_confirm_sova_revocation, name="admin_confirm_sova_revocation"),
    path("processes/<int:pk>/statuses/", views.admin_process_invitation_statuses, name="admin_process_invitation_statuses"),
    path(
    "processes/<int:pk>/add-candidate/",
    capture_automatic_candidate_invitations(
        views.admin_process_add_candidate,
        context="admin_auto",
    ),
    name="admin_process_add_candidate"
    ),
    path("processes/<int:pk>/delete/", views.admin_process_delete, name="admin_process_delete"),
    path(
    "companies/<int:company_pk>/orgunits/set-active/",
    views.set_active_org_unit,
    name="set_active_org_unit",
    ),
    path(
        "companies/<int:pk>/processes/",
        views.company_processes,
        name="company_processes",
    ),
    path(
        "companies/<int:company_pk>/users/<int:user_pk>/",
        views.company_user_detail,
        name="company_user_detail",
    ),
    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/",
        views.company_process_detail,
        name="company_process_detail",
    ),
    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/candidates/<int:candidate_pk>/",
        views.company_process_candidate_detail,
        name="company_process_candidate_detail",
    ),
    path(
        "usage-billing/",
        views.admin_usage_billing,
        name="admin_usage_billing",
    ),
    path(
    "companies/<int:pk>/processes/historical/new/",
    views.company_historical_process_create,
    name="company_historical_process_create",
    ),

    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/historical-candidate/add/",
        views.company_historical_candidate_add,
        name="company_historical_candidate_add",
    ),
    path(
        "companies/<int:company_pk>/processes/new/",
        views.company_process_create,
        name="company_process_create",
    ),
    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/archive/",
        views.company_process_archive,
        name="company_process_archive",
    ),

    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/unarchive/",
        views.company_process_unarchive,
        name="company_process_unarchive",
    ),

    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/delete/",
        views.company_process_delete,
        name="company_process_delete",
    ),
    path(
        "companies/<int:company_pk>/invite-member/",
        views.company_invite_member,
        name="company_invite_member",
    ),
    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/historical-candidates/<int:candidate_pk>/edit/",
        views.company_historical_candidate_edit,
        name="company_historical_candidate_edit",
    ),
    path(
        "companies/<int:company_pk>/processes/<int:process_pk>/historical-assessment-import/",
        views.company_historical_assessment_import_upload,
        name="company_historical_assessment_import_upload",
    ),
]
