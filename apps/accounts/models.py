from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
import uuid
from django.core.exceptions import ValidationError

def company_brand_asset_path(instance, filename):
    """Never use uploaded names or customer names as storage paths."""
    import os
    import uuid

    suffix = os.path.splitext(filename)[1].lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        suffix = ".png"
    return f"company-branding/{instance.company_id}/{uuid.uuid4().hex}{suffix}"


class CompanyBranding(models.Model):
    """Optional per-tenant report identity; never changes Talena's UI theme."""

    company = models.OneToOneField(
        "accounts.Company",
        on_delete=models.CASCADE,
        related_name="report_branding",
    )
    logo = models.ImageField(
        upload_to=company_brand_asset_path, blank=True,
    )
    cover_image = models.ImageField(
        upload_to=company_brand_asset_path, blank=True,
    )
    primary_color = models.CharField(
        max_length=7, default="#FF6F61",
        help_text="Primary HEX colour for PDF/report accents.",
    )
    cover_focus_y = models.PositiveSmallIntegerField(
        default=50,
        help_text="Vertical cover-image focal point (0–100%).",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Report branding for {self.company_id}"


# ============================================================================
# USER
# ============================================================================

class User(AbstractUser):
    """
    Global roll i Talena.

    Detta är användarens roll i själva plattformen och ska inte
    blandas ihop med CompanyMember.role, som beskriver användarens
    roll inom ett specifikt företag.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        CUSTOMER = "customer", "Customer"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        db_index=True,
        verbose_name="Plattformsroll",
    )

    # Empty = use Django's existing browser/cookie language choice for older accounts.
    # Once explicitly chosen (by the user or Talena admin), this follows the
    # user across browsers and overrides any stale language cookie.
    preferred_language = models.CharField(
        max_length=2,
        choices=(
            ("", "Automatiskt (webbläsare)"),
            ("sv", "Svenska"),
            ("en", "English"),
        ),
        blank=True,
        default="",
        verbose_name="Språk i Talena",
    )

    
# ============================================================================
# COMPANY + MEMBERS
# ============================================================================

class Company(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Företagsnamn",
    )

    org_number = models.CharField(
        max_length=30,
        blank=True,
        null=True,
        verbose_name="Organisationsnummer",
    )

    # Visibility only: Sova's Integrity Guard remains active, ingested and stored.
    # Platform admins can hide its status from Talena for this entire company.
    integrity_guard_visible = models.BooleanField(
        default=True,
        verbose_name="Visa Integrity Guard i Talena",
        help_text="Döljer endast Integrity Guard i Talenas gränssnitt, inte i Sova.",
    )

    # ---------------------------------------------------------
    # Migration onboarding
    # ---------------------------------------------------------

    migration_onboarding_enabled = models.BooleanField(
        default=False,
        verbose_name="Aktivera migrationsintroduktion",
        help_text=(
            "Visa en introduktion för användare i företaget "
            "om importerade historiska testprocesser och kandidater."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Company"
        verbose_name_plural = "Companies"

    def __str__(self):
        return self.name


class CompanyHaileyIntegration(models.Model):
    """Company-scoped Hailey connection; the API token is encrypted at rest."""

    company = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        related_name="hailey_integration",
    )
    is_enabled = models.BooleanField(
        default=False,
        help_text="Whether this company is allowed to configure and use Hailey.",
    )
    responsible_member = models.ForeignKey(
        "accounts.CompanyMember",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="responsible_integrations",
    )
    encrypted_api_token = models.TextField(blank=True)
    # Hailey does not document a signed webhook header; use a high-entropy,
    # company-specific callback token instead.
    webhook_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def set_api_token(self, token):
        from apps.core.integrations.hailey import encrypt_api_token

        self.encrypted_api_token = encrypt_api_token(token)

    def get_api_token(self):
        from apps.core.integrations.hailey import decrypt_api_token

        if not self.encrypted_api_token:
            return ""
        return decrypt_api_token(self.encrypted_api_token)

    @property
    def is_configured(self):
        return bool(self.encrypted_api_token)

    def __str__(self):
        return f"Hailey integration for {self.company}"


class CompanyMember(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_MEMBER = "member"
    ROLE_VIEWER = "viewer"

    ROLE_CHOICES = (
        (ROLE_ADMIN, "Admin"),
        (ROLE_MEMBER, "Member"),
        (ROLE_VIEWER, "Viewer"),
    )

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="Företag",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_memberships",
        verbose_name="Användare",
    )

    primary_org_unit = models.ForeignKey(
        "OrgUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="primary_members",
        verbose_name="Primär enhet",
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_MEMBER,
        verbose_name="Roll",
    )

    # ---------------------------------------------------------
    # Migration onboarding
    # ---------------------------------------------------------

    migration_onboarding_seen_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Migrationsintroduktion visad",
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        unique_together = ("company", "user")
        verbose_name = "Company member"
        verbose_name_plural = "Company members"

    def __str__(self):
        return f"{self.company} ↔ {self.user} ({self.role})"
    
    def clean(self):
        if self.primary_org_unit and self.primary_org_unit.company_id != self.company_id:
            raise ValidationError({"primary_org_unit": "Primär enhet måste tillhöra samma företag."})
    
    


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile"
    )
    image = models.ImageField(upload_to="profile_images/", blank=True, null=True)

    def __str__(self):
        return f"Profile: {self.user.email}"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_profile_exists(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    else:
        Profile.objects.get_or_create(user=instance)


# ============================================================================
# ORG UNIT HIERARCHY (ersätter Account)
# ============================================================================

class OrgUnit(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="org_units",
        verbose_name="Företag",
    )

    name = models.CharField(max_length=200, verbose_name="Enhetsnamn")

    unit_code = models.CharField(
        max_length=50,
        verbose_name="Enhetskod",
        help_text="T.ex. CAPITOL, D12, D01"
    )

    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Överliggande enhet",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Org unit"
        verbose_name_plural = "Org units"
        constraints = [
            models.UniqueConstraint(
                fields=["company", "unit_code"],
                name="uniq_unit_code_per_company",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.unit_code})"

    def clean(self):
        # hindra att man kopplar parent från annat företag
        if self.parent and self.company_id and self.parent.company_id != self.company_id:
            raise ValidationError({"parent": "Överliggande enhet måste tillhöra samma företag."})

    def get_descendants(self):
        descendants = set()
        for child in self.children.all():
            descendants.add(child)
            descendants.update(child.get_descendants())
        return descendants

    def get_ancestors(self):
        ancestors = []
        current = self.parent
        while current:
            ancestors.append(current)
            current = current.parent
        return ancestors

    @property
    def level(self):
        return len(self.get_ancestors())

    @property
    def full_path(self):
        ancestors = list(reversed(self.get_ancestors()))
        path = [a.name for a in ancestors] + [self.name]
        return " > ".join(path)


class UserOrgUnitAccess(models.Model):
    PERM_VIEWER = "viewer"
    PERM_EDITOR = "editor"
    PERM_OWN = "own"

    PERM_CHOICES = (
        (PERM_VIEWER, "Viewer"),
        (PERM_EDITOR, "Editor"),
        (PERM_OWN, "Own only"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orgunit_accesses",
    )
    org_unit = models.ForeignKey(
        OrgUnit,
        on_delete=models.CASCADE,
        related_name="user_accesses",
    )

    permission = models.CharField(
        max_length=10,
        choices=PERM_CHOICES,
        default=PERM_EDITOR,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "org_unit"], name="uniq_user_orgunit"),
        ]

    def __str__(self):
        return f"{self.user.email} → {self.org_unit.name}"

    def clean(self):
        # kräver att user är medlem i samma företag som org_unit
        if not CompanyMember.objects.filter(user=self.user, company=self.org_unit.company).exists():
            raise ValidationError("User måste vara medlem i företaget innan orgunit-access kan ges.")


class UserOrgUnitProjectAccess(models.Model):
    """Optional project allow-list for one user within one exact org unit.

    No row means all current and future projects in the unit are visible.
    A row means only the explicitly related projects are visible.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orgunit_project_accesses",
    )
    org_unit = models.ForeignKey(
        OrgUnit,
        on_delete=models.CASCADE,
        related_name="user_project_accesses",
    )
    projects = models.ManyToManyField(
        "processes.TestProcess",
        blank=True,
        related_name="user_orgunit_project_accesses",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "org_unit"],
                name="uniq_user_orgunit_project_scope",
            ),
        ]

    def clean(self):
        if not CompanyMember.objects.filter(
            user=self.user,
            company=self.org_unit.company,
        ).exists():
            raise ValidationError(
                "User must belong to the org unit's company."
            )


# ============================================================================
# INVITES
# ============================================================================

class UserInvite(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="invites")
    company = models.ForeignKey("accounts.Company", on_delete=models.CASCADE, related_name="invites")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_invites"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    revoked_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    def is_active(self):
        return self.revoked_at is None and self.accepted_at is None
