from django.conf import settings
from django.db import models
from django.utils import timezone
import uuid
from django.urls import reverse
from urllib.parse import urlsplit
from apps.accounts.models import OrgUnit, Company
from apps.activity.models import ActivityEvent
from apps.activity.services import log_event
import os
from .purpose_context_config import normalize_purpose_key
from .purpose_utils import normalize_purpose_key


class TestProcess(models.Model):

    name = models.CharField(max_length=255)
    provider = models.CharField(max_length=50, default="sova")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="processes", null=True, blank=True)

    project_code = models.CharField(max_length=255)
    project_name_snapshot = models.CharField(max_length=255, blank=True, default="")
    account_code = models.CharField(max_length=255)

    job_title = models.CharField(max_length=255, blank=True, default="")
    job_location = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    purpose = models.CharField(max_length=80, blank=True, default="")
    selected_tests = models.JSONField(default=list, blank=True)

    CANDIDATE_LANGUAGE_CHOICES = [
    ("sv", "Swedish"),
    ("en", "English"),
    ]

    candidate_language = models.CharField(
        max_length=10,
        choices=CANDIDATE_LANGUAGE_CHOICES,
        default="sv",
    )

    candidate_results_enabled = models.BooleanField(
        default=False,
        verbose_name="Candidate results enabled",
        help_text=(
            "Allow candidates to access a simplified result after all "
            "required assessments are completed."
        ),
    )

    # Talena display override: None follows the company setting; Sova is unaffected.
    integrity_guard_visible_override = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        help_text="Optional project-level override for Talena's Integrity Guard display.",
    )

    @property
    def integrity_guard_visible_in_talena(self):
        if self.integrity_guard_visible_override is not None:
            return self.integrity_guard_visible_override
        return self.company.integrity_guard_visible if self.company_id else True

    # These deadlines are only exposed as an optional invitation-email merge field.
    # They never block candidate access in Talena.
    project_deadline = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional fixed date and time for the invitation email deadline.",
    )
    candidate_deadline_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional number of days from when a candidate is added to the project.",
    )

    # #466: notify the project creator when the candidate finishes all tests.
    project_completion_notifications_enabled = models.BooleanField(
        default=True,
    )

    self_registration_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )

    org_unit = models.ForeignKey(
        OrgUnit,
        on_delete=models.PROTECT,
        null=True, blank=True,  # TEMP så du slipper backfill nu direkt
        related_name="processes",
    )

    # Denna kan fortsätta vara "kunden" om du vill
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="test_processes",
    )

    # ✅ NY: admin som skapade processen (valfritt)
    created_by_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="test_processes_created_as_admin",
    )

    labels = models.ManyToManyField(
        "processes.ProcessLabel",
        blank=True,
        related_name="processes",
    )


    created_at = models.DateTimeField(auto_now_add=True)

    SOURCE_CHOICES = (
        ("talena", "Created in Talena"),
        ("sova_import", "Imported from SOVA"),
    )

    source = models.CharField(
        max_length=50,
        choices=SOURCE_CHOICES,
        default="talena",
    )

    is_historical = models.BooleanField(default=False)

    sova_sync_enabled = models.BooleanField(default=True)

    sova_account_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    sova_project_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    sova_import_notes = models.TextField(
        blank=True,
        default="",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.account_code}:{self.project_code})"
    
    def get_self_registration_url(self):
                    return reverse("processes:self_register", kwargs={"token": str(self.self_registration_token)})
    
    def is_template_locked(self) -> bool:
        """
        Lås testpaket så fort processen är påbörjad.
        Just nu: om någon invitation har status sent/started/completed.
        """
        return self.invitations.filter(status__in=["sent", "started", "completed"]).exists()
    
    def can_delete(self) -> bool:
        # delete OK endast om inget har skickats/påbörjats/avslutats
        return not self.invitations.filter(status__in=["sent", "started", "completed"]).exists()

    def archive(self):
        self.is_archived = True
        self.archived_at = timezone.now()
        self.save(update_fields=["is_archived", "archived_at"])
        PinnedProject.objects.filter(process=self).delete()

    def unarchive(self):
        self.is_archived = False
        self.archived_at = None
        self.save(update_fields=["is_archived", "archived_at"])


class Candidate(models.Model):
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    email = models.EmailField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email"], name="uniq_candidate_email")
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email


class HaileyEmployeeLink(models.Model):
    """Connect an imported candidate to a company-scoped Hailey employee ID."""

    integration = models.ForeignKey(
        "accounts.CompanyHaileyIntegration",
        on_delete=models.CASCADE,
        related_name="employee_links",
    )
    employee_id = models.CharField(max_length=64)
    candidate = models.ForeignKey(
        Candidate,
        on_delete=models.CASCADE,
        related_name="hailey_links",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["integration", "employee_id"],
                name="uniq_hailey_employee_per_integration",
            ),
        ]


class TestInvitation(models.Model):
    STATUS_CHOICES = [
        ("created", "Created"),
        ("sent", "Sent"),
        ("started", "Started"),
        ("completed", "Completed"),
        ("expired", "Expired"),
        ("failed", "Failed"),
    ]

    SOURCE_CHOICES = [
        ("invited", "Invited"),
        ("self_registered", "Self-registered"),
        ("historical", "Historical"),
    ]

    def status_label(self):
        return {
            "created": "Ej skickat",
            "sent": "Inbjuden",
            "started": "Påbörjat",
            "completed": "Färdigt",
            "expired": "Utgånget",
            "failed": "Fel",
        }.get(self.status, self.status)
    
    @property
    def integrity_guard_display(self):
        from apps.core.integrations.integrity_guard import (
            extract_integrity_guard, integrity_guard_for_display,
        )

        # A project-specific choice overrides the company default in Talena only.
        # Do not remove the original Sova evidence or send any updates to Sova.
        if self.process_id and not self.process.integrity_guard_visible_in_talena:
            return {"visible": False, "state": "unknown", "entries": []}

        # Read the already-stored Sova callback for existing invitations:
        # older parser versions stored only the overall Guard status, although
        # the original webhook JSON contains per-diagnostic/per-test findings.
        # No migration or candidate retake is needed.
        saved = self.integrity_guard or {}
        if isinstance(saved, dict) and any(
            isinstance(entry, dict) and entry.get("findings")
            for entry in saved.get("sources", [])
        ):
            return integrity_guard_for_display(saved)

        payload = self.sova_payload if isinstance(self.sova_payload, dict) else {}
        parsed = extract_integrity_guard(payload) if payload else None
        if parsed and any(
            isinstance(entry, dict) and entry.get("findings")
            for entry in parsed.get("sources", [])
        ):
            return integrity_guard_for_display(parsed)
        return integrity_guard_for_display(saved or parsed)

    @property
    def assessment_link_state(self):
        """Controls disclosure of the candidate-specific assessment URL.

        A link is only shown on an already-authorised invitation detail page.
        Never log, export or copy an unvalidated/expired URL. Do not assume an
        expiry date that Sova has not supplied; use its explicit expired status.
        """
        if self.removed_from_process_at:
            return "missing"
        url = self.assessment_url or ""
        if not url.strip():
            return "missing"
        if self.status == "expired":
            return "expired"
        if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url):
            return "invalid"

        try:
            parts = urlsplit(url)
            # An HTTPS host with a valid optional port. Never disclose URLs
            # with embedded credentials, fragments posing as another link,
            # or non-web schemes (javascript:, data:, http:, etc.).
            if (
                parts.scheme.lower() != "https"
                or not parts.hostname
                or parts.username is not None
                or parts.password is not None
                or parts.port == 0
            ):
                return "invalid"
        except (ValueError, AttributeError):
            return "invalid"
        return "available"

    assessment_url = models.URLField(blank=True, null=True)
    sova_request_id = models.CharField(max_length=512, blank=True, null=True)

    process = models.ForeignKey("processes.TestProcess", on_delete=models.CASCADE, related_name="invitations")
    candidate = models.ForeignKey("processes.Candidate", on_delete=models.CASCADE, related_name="invitations")
    email_override = models.EmailField(
        blank=True,
        default="",
        help_text="Project-specific recipient address; does not change the shared candidate email.",
    )
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default="invited")

    @property
    def delivery_email(self):
        return (self.email_override or self.candidate.email or "").strip()
    request_id = models.CharField(max_length=512, null=True, blank=True) 
    sova_project_id = models.IntegerField(null=True, blank=True)   
    overall_score = models.FloatField(null=True, blank=True)
    project_results = models.JSONField(null=True, blank=True)
    integrity_guard = models.JSONField(default=dict, blank=True)

    # Project removal is a reversible visibility/access decision, not GDPR erasure.
    # Keep Sova and billing history attached to this invitation.
    removed_from_process_at = models.DateTimeField(null=True, blank=True, db_index=True)
    SOVA_REVOCATION_STATES = [
        ("not_required", "No Sova access to revoke"),
        ("manual_pending", "Sova revocation requires manual verification"),
        ("confirmed", "Sova access revocation manually verified"),
    ]
    sova_revocation_state = models.CharField(
        max_length=24, choices=SOVA_REVOCATION_STATES, default="not_required",
    )

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="created")
    invited_at = models.DateTimeField(blank=True, null=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    project_completion_email_sent_at = models.DateTimeField(
        blank=True, null=True,
    )
    result_payload = models.JSONField(null=True, blank=True)   # hela resultatet (om du vill)
    score = models.IntegerField(null=True, blank=True)         # demo-score 0–100 (eller vad du vill)

    sova_invitation_id = models.CharField(max_length=255, blank=True, null=True)
    sova_payload = models.JSONField(blank=True, null=True)
    sova_overall_status = models.CharField(max_length=50, blank=True, default="")
    sova_current_phase_code = models.CharField(max_length=255, blank=True, default="")
    sova_current_phase_idx = models.IntegerField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    sova_activities = models.JSONField(null=True, blank=True)
    sova_phases = models.JSONField(null=True, blank=True)
    sova_reports = models.JSONField(null=True, blank=True)

    ai_summary = models.TextField(blank=True, default="")
    ai_summary_generated_at = models.DateTimeField(null=True, blank=True)
    ai_summary_status = models.CharField(max_length=30, blank=True, default="not_started")

    # ------------------------------------------------------------
    # AI content language metadata
    # ------------------------------------------------------------
    ai_content_languages = models.JSONField(
        default=dict,
        blank=True,
    )

    # ------------------------------------------------------------
    # AI purpose fit
    # ------------------------------------------------------------
    ai_purpose_fit = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_purpose_fit_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
    )

    ai_purpose_fit_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_purpose_fit_purpose = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    ai_cognitive_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_cognitive_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_cognitive_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_cognitive_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI cognitive questions
    # ------------------------------------------------------------

    ai_cognitive_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_cognitive_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_cognitive_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_cognitive_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    ai_motivation_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_motivation_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_motivation_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_motivation_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI motivation questions
    # ------------------------------------------------------------

    ai_motivation_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_motivation_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_motivation_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_motivation_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI personality interpretation
    # ------------------------------------------------------------
    ai_personality_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_personality_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_personality_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_personality_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # Manager-report personality texts are generated and versioned
    # independently from the candidate personality interpretation.
    ai_manager_report_personality = models.JSONField(
        default=dict,
        blank=True,
    )

    # AI-polished, individually sourced Motivation and Skills interview comments.
    ai_manager_report_interview_comments = models.JSONField(
        default=dict,
        blank=True,
    )
    ai_manager_report_personality_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )
    ai_manager_report_personality_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    ai_manager_report_personality_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI response-style guidance
    # ------------------------------------------------------------
    ai_response_style_guidance = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_response_style_guidance_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_response_style_guidance_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_response_style_guidance_purpose = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    selected_personality_traits = models.JSONField(
        default=list,
        blank=True,
    )

    ai_personality_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_personality_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_personality_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_personality_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # Interview evidence
    # ------------------------------------------------------------

    interview_notes = models.TextField(
        blank=True,
        default="",
    )

    interview_notes_updated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    interview_notes_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="candidate_interview_notes_updated",
    )


    # ------------------------------------------------------------
    # Pre-interview decision support
    # ------------------------------------------------------------

    ai_pre_interview_decision_support = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_pre_interview_decision_support_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_pre_interview_decision_support_generated_at = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )

    ai_pre_interview_decision_support_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )


    # ------------------------------------------------------------
    # Post-interview decision support
    # ------------------------------------------------------------

    ai_post_interview_decision_support = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_post_interview_decision_support_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_post_interview_decision_support_generated_at = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )

    ai_post_interview_decision_support_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    ai_post_interview_decision_support_notes_version = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )


    is_historical = models.BooleanField(default=False, db_index=True)

    historical_report_file = models.FileField(
        upload_to="historical_sova_reports/",
        blank=True,
        null=True,
    )

    historical_report_url = models.URLField(
        blank=True,
        default="",
    )

    historical_notes = models.TextField(
        blank=True,
        default="",
    )

    sova_candidate_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["process", "candidate"], name="uniq_invitation_per_process")
        ]

    def mark_sent(self, sova_id: str | None = None, payload: dict | None = None):
        self.status = "sent"
        self.invited_at = timezone.now()
        if sova_id:
            self.sova_invitation_id = sova_id
        if payload is not None:
            self.sova_payload = payload
        self.save()

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sent_invitations",
    )

class AssessmentUsage(models.Model):
    """
    Represents one individual assessment sent to one candidate.

    Example:
    A candidate receives Personality + Motivation + Logical.
    That creates three AssessmentUsage records.

    The record follows the assessment through its lifecycle:

        sent -> started -> completed

    Billing rule:
    An assessment becomes billable when it is completed.
    """

    class AssessmentType(models.TextChoices):
        PERSONALITY = "personality", "Personality"
        MOTIVATION = "motivation", "Motivation"
        VERBAL = "verbal", "Verbal"
        LOGICAL = "logical", "Logical"
        NUMERICAL = "numerical", "Numerical"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        SENT = "sent", "Sent"
        STARTED = "started", "Started"
        COMPLETED = "completed", "Completed"

    # ------------------------------------------------------------
    # Relations
    # ------------------------------------------------------------

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="assessment_usages",
    )

    org_unit = models.ForeignKey(
        OrgUnit,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assessment_usages",
    )

    process = models.ForeignKey(
        TestProcess,
        on_delete=models.PROTECT,
        related_name="assessment_usages",
    )

    candidate = models.ForeignKey(
        Candidate,
        on_delete=models.PROTECT,
        related_name="assessment_usages",
    )

    invitation = models.ForeignKey(
        TestInvitation,
        on_delete=models.PROTECT,
        related_name="assessment_usages",
    )

    # ------------------------------------------------------------
    # Assessment
    # ------------------------------------------------------------

    assessment_type = models.CharField(
        max_length=30,
        choices=AssessmentType.choices,
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SENT,
        db_index=True,
    )

    # ------------------------------------------------------------
    # Lifecycle timestamps
    # ------------------------------------------------------------

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    completed_at_is_estimated = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "True when completed_at is based on an "
            "invitation-level historical timestamp rather "
            "than an individual assessment completion event."
        ),
    )

    # ------------------------------------------------------------
    # Who sent it?
    # ------------------------------------------------------------

    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessment_usages_sent",
    )

    # ------------------------------------------------------------
    # Sova references
    # ------------------------------------------------------------

    sova_request_id = models.CharField(
        max_length=512,
        blank=True,
        default="",
        db_index=True,
    )

    sova_activity_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    sova_activity_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # Billing
    # ------------------------------------------------------------

    billing_excluded = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "Exclude this assessment from billing even if completed."
        ),
    )

    billing_exclusion_reason = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # Historical snapshots
    #
    # These preserve what the billing record looked like at the
    # time of usage even if names are changed later.
    # ------------------------------------------------------------

    company_name_snapshot = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    org_unit_name_snapshot = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    process_name_snapshot = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    project_name_snapshot = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    candidate_name_snapshot = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    candidate_email_snapshot = models.EmailField(
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-completed_at",
            "-sent_at",
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "invitation",
                    "assessment_type",
                ],
                name=(
                    "uniq_assessment_usage_"
                    "invitation_type"
                ),
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "company",
                    "completed_at",
                ],
            ),
            models.Index(
                fields=[
                    "company",
                    "sent_at",
                ],
            ),
            models.Index(
                fields=[
                    "process",
                    "assessment_type",
                ],
            ),
            models.Index(
                fields=[
                    "status",
                    "completed_at",
                ],
            ),
        ]

    @property
    def is_billable(self):
        """
        An assessment is billable when completed,
        unless it has explicitly been excluded.
        """
        return (
            self.completed_at is not None
            and not self.billing_excluded
        )

    def __str__(self):
        candidate_name = (
            self.candidate_name_snapshot
            or str(self.candidate)
        )

        return (
            f"{candidate_name} · "
            f"{self.get_assessment_type_display()} · "
            f"{self.get_status_display()}"
        )


class SelfRegistration(models.Model):
    process = models.ForeignKey(TestProcess, on_delete=models.CASCADE, related_name="self_registrations")
    name = models.CharField(max_length=255)
    email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)

    sova_candidate_id = models.CharField(max_length=100, blank=True, null=True)
    sova_order_id = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["process", "email"], name="uniq_process_email_registration")
        ]


class ProcessLabel(models.Model):
    company = models.ForeignKey("accounts.Company", on_delete=models.CASCADE, related_name="process_labels")
    name = models.CharField(max_length=50)

    class Meta:
        unique_together = ("company", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name
    

class ProcessRoleContext(models.Model):
    process = models.OneToOneField(
        TestProcess,
        on_delete=models.CASCADE,
        related_name="role_context",
    )

    # New unified context field.
    context_text = models.TextField(
        blank=True,
        default="",
    )

    # Legacy fields are temporarily retained to avoid losing existing data.
    role_title = models.CharField(
        max_length=255,
        blank=True,
    )

    job_advertisement = models.TextField(blank=True)
    requirements_profile = models.TextField(blank=True)
    competency_profile = models.TextField(blank=True)
    must_haves = models.TextField(blank=True)
    nice_to_haves = models.TextField(blank=True)
    priorities = models.TextField(blank=True)
    interview_notes = models.TextField(blank=True)

    # Stores a separate version of the unified context for each purpose.
    purpose_data = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    LEGACY_CONTEXT_FIELDS = (
        "role_title",
        "job_advertisement",
        "requirements_profile",
        "competency_profile",
        "must_haves",
        "nice_to_haves",
        "priorities",
        "interview_notes",
    )

    LEGACY_CONTEXT_LABELS = {
        "role_title": "Role title",
        "job_advertisement": "Job advertisement",
        "requirements_profile": "Requirements profile",
        "competency_profile": "Competency profile",
        "must_haves": "Must-haves",
        "nice_to_haves": "Nice-to-haves",
        "priorities": "Priorities",
        "interview_notes": "Interview notes",
    }

    CONTEXT_FIELDS = (
        "context_text",
    )

    @classmethod
    def build_context_text_from_legacy_data(cls, context_data):
        """
        Convert the previous multi-field context structure into one
        readable text value.

        This supports both model attributes and saved purpose_data entries.
        """
        sections = []

        for field_name in cls.LEGACY_CONTEXT_FIELDS:
            value = context_data.get(field_name, "") or ""
            value = str(value).strip()

            if not value:
                continue

            label = cls.LEGACY_CONTEXT_LABELS.get(
                field_name,
                field_name.replace("_", " ").title(),
            )

            sections.append(f"{label}:\n{value}")

        return "\n\n".join(sections)

    def get_legacy_context_data(self):
        return {
            field_name: getattr(self, field_name, "") or ""
            for field_name in self.LEGACY_CONTEXT_FIELDS
        }

    def get_current_context_text(self):
        """
        Return the new unified context when available.

        Existing processes fall back to a combined version of the old
        context fields until their context is saved using the new editor.
        """
        context_text = (self.context_text or "").strip()

        if context_text:
            return context_text

        return self.build_context_text_from_legacy_data(
            self.get_legacy_context_data()
        )

    def get_current_context_data(self):
        return {
            "context_text": self.get_current_context_text(),
        }

    def get_context_for_purpose(self, purpose):
        purpose_key = normalize_purpose_key(purpose)
        saved_data = (self.purpose_data or {}).get(purpose_key)

        if not isinstance(saved_data, dict):
            return None

        context_text = (saved_data.get("context_text") or "").strip()

        # Backwards compatibility for purpose_data saved using old fields.
        if not context_text:
            context_text = self.build_context_text_from_legacy_data(
                saved_data
            )

        return {
            "context_text": context_text,
        }

    def save_context_for_purpose(self, purpose, context_data=None):
        purpose_key = normalize_purpose_key(purpose)
        purpose_data = dict(self.purpose_data or {})

        if context_data is None:
            context_text = self.get_current_context_text()

        elif isinstance(context_data, str):
            context_text = context_data.strip()

        else:
            context_text = (
                context_data.get("context_text", "") or ""
            ).strip()

        purpose_data[purpose_key] = {
            "context_text": context_text,
        }

        self.purpose_data = purpose_data

    def apply_context_data(self, context_data):
        if isinstance(context_data, str):
            self.context_text = context_data.strip()
            return

        self.context_text = (
            context_data.get("context_text", "") or ""
        ).strip()

    def has_content(self):
        return bool(self.get_current_context_text())

    def __str__(self):
        return f"Process context for {self.process}"


def historical_candidate_report_upload_path(instance, filename):
    company_id = instance.invitation.process.company_id or "unknown-company"
    process_id = instance.invitation.process_id or "unknown-process"
    candidate_id = instance.invitation.candidate_id or "unknown-candidate"

    return (
        f"historical_sova_reports/"
        f"company_{company_id}/"
        f"process_{process_id}/"
        f"candidate_{candidate_id}/"
        f"{filename}"
    )


class HistoricalProcessCandidate(models.Model):
    STATUS_CHOICES = (
        ("completed", "Completed"),
        ("started", "Started"),
        ("created", "Created / unknown"),
    )

    process = models.ForeignKey(
        "processes.TestProcess",
        on_delete=models.CASCADE,
        related_name="historical_candidates",
    )

    candidate = models.ForeignKey(
        "processes.Candidate",
        on_delete=models.CASCADE,
        related_name="historical_process_records",
    )

    status = models.CharField(
        max_length=50,
        choices=STATUS_CHOICES,
        default="completed",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    sova_candidate_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    notes = models.TextField(
        blank=True,
        default="",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_historical_process_candidates",
    )

    ai_summary = models.TextField(
        blank=True,
        default="",
    )

    ai_summary_status = models.CharField(
        max_length=20,
        default="not_started",
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_summary_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

        # ------------------------------------------------------------
    # AI content language metadata
    # ------------------------------------------------------------

    ai_content_languages = models.JSONField(
        default=dict,
        blank=True,
    )

    # ------------------------------------------------------------
    # AI purpose fit / candidate overview
    # ------------------------------------------------------------

    ai_purpose_fit = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_purpose_fit_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
    )

    ai_purpose_fit_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_purpose_fit_purpose = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    selected_personality_traits = models.JSONField(
        default=list,
        blank=True,
    )

    ai_personality_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_personality_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_personality_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_personality_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI response-style guidance
    # ------------------------------------------------------------
    ai_response_style_guidance = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_response_style_guidance_status = models.CharField(
        max_length=30,
        blank=True,
        default="not_started",
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_response_style_guidance_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_response_style_guidance_purpose = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    ai_cognitive_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_cognitive_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_cognitive_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_cognitive_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI cognitive questions
    # ------------------------------------------------------------

    ai_cognitive_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_cognitive_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_cognitive_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_cognitive_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    ai_motivation_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_motivation_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_motivation_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_motivation_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI motivation questions
    # ------------------------------------------------------------

    ai_motivation_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_motivation_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_motivation_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_motivation_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # AI personality interpretation
    # ------------------------------------------------------------
    ai_personality_interpretation = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_personality_interpretation_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )

    ai_personality_interpretation_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_personality_interpretation_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    ai_manager_report_personality = models.JSONField(
        default=dict,
        blank=True,
    )

    # AI-polished, individually sourced Motivation and Skills interview comments.
    ai_manager_report_interview_comments = models.JSONField(
        default=dict,
        blank=True,
    )
    ai_manager_report_personality_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
        choices=[
            ("not_started", "Not started"),
            ("generating", "Generating"),
            ("completed", "Completed"),
            ("outdated", "Outdated"),
            ("failed", "Failed"),
        ],
    )
    ai_manager_report_personality_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    ai_manager_report_personality_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    selected_personality_traits = models.JSONField(
        default=list,
        blank=True,
    )

    ai_personality_questions = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_personality_questions_status = models.CharField(
        max_length=30,
        default="not_started",
        blank=True,
    )

    ai_personality_questions_generated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ai_personality_questions_purpose = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # ------------------------------------------------------------
    # Interview evidence
    # ------------------------------------------------------------

    interview_notes = models.TextField(
        blank=True,
        default="",
    )

    interview_notes_updated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    interview_notes_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name=(
            "historical_candidate_interview_notes_updated"
        ),
    )

    # ------------------------------------------------------------
    # Pre-interview decision support
    # ------------------------------------------------------------

    ai_pre_interview_decision_support = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_pre_interview_decision_support_status = (
        models.CharField(
            max_length=30,
            blank=True,
            default="not_started",
            choices=[
                ("not_started", "Not started"),
                ("generating", "Generating"),
                ("completed", "Completed"),
                ("outdated", "Outdated"),
                ("failed", "Failed"),
            ],
        )
    )

    ai_pre_interview_decision_support_generated_at = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )

    ai_pre_interview_decision_support_purpose = (
        models.CharField(
            max_length=100,
            blank=True,
            default="",
        )
    )

    # ------------------------------------------------------------
    # Post-interview decision support
    # ------------------------------------------------------------

    ai_post_interview_decision_support = models.JSONField(
        default=dict,
        blank=True,
    )

    ai_post_interview_decision_support_status = (
        models.CharField(
            max_length=30,
            blank=True,
            default="not_started",
            choices=[
                ("not_started", "Not started"),
                ("generating", "Generating"),
                ("completed", "Completed"),
                ("outdated", "Outdated"),
                ("failed", "Failed"),
            ],
        )
    )

    ai_post_interview_decision_support_generated_at = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )

    ai_post_interview_decision_support_purpose = (
        models.CharField(
            max_length=100,
            blank=True,
            default="",
        )
    )

    ai_post_interview_decision_support_notes_version = (
        models.DateTimeField(
            null=True,
            blank=True,
        )
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["candidate__last_name", "candidate__first_name", "-created_at"]
        unique_together = ("process", "candidate", "sova_candidate_id")

    def __str__(self):
        return f"{self.candidate} in {self.process}"


def historical_candidate_report_upload_path(instance, filename):
    company_id = instance.historical_candidate.process.company_id or "unknown-company"
    process_id = instance.historical_candidate.process_id or "unknown-process"
    candidate_id = instance.historical_candidate.candidate_id or "unknown-candidate"

    return (
        f"historical_sova_reports/"
        f"company_{company_id}/"
        f"process_{process_id}/"
        f"candidate_{candidate_id}/"
        f"{filename}"
    )


class HistoricalCandidateReport(models.Model):
    historical_candidate = models.ForeignKey(
        "processes.HistoricalProcessCandidate",
        on_delete=models.CASCADE,
        related_name="reports",
        null=True,
        blank=True,
    )

    title = models.CharField(max_length=255)

    file = models.FileField(
        upload_to=historical_candidate_report_upload_path,
    )

    original_filename = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_historical_candidate_reports",
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title", "uploaded_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.file and not self.original_filename:
            self.original_filename = os.path.basename(self.file.name)

        if not self.title and self.original_filename:
            self.title = self.original_filename

        super().save(*args, **kwargs)


class HistoricalAssessmentImport(models.Model):
    process = models.ForeignKey(
        "processes.TestProcess",
        on_delete=models.CASCADE,
        related_name="assessment_imports",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="historical_assessment_imports",
    )

    file = models.FileField(upload_to="historical_assessment_imports/")
    original_filename = models.CharField(max_length=255)

    assessment_type = models.CharField(max_length=50, blank=True)
    scale = models.CharField(max_length=50, blank=True)

    status = models.CharField(max_length=50, default="uploaded")
    rows_processed = models.PositiveIntegerField(default=0)
    candidates_created = models.PositiveIntegerField(default=0)
    results_created = models.PositiveIntegerField(default=0)
    scores_created = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_filename


class HistoricalAssessmentResult(models.Model):
    process = models.ForeignKey(
        "processes.TestProcess",
        on_delete=models.CASCADE,
        related_name="historical_assessment_results",
    )
    historical_candidate = models.ForeignKey(
        "processes.HistoricalProcessCandidate",
        on_delete=models.CASCADE,
        related_name="assessment_results",
    )
    candidate = models.ForeignKey(
        "processes.Candidate",
        on_delete=models.CASCADE,
        related_name="historical_assessment_results",
    )
    import_file = models.ForeignKey(
        "processes.HistoricalAssessmentImport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="results",
    )

    assessment_type = models.CharField(max_length=50)
    scale = models.CharField(max_length=50, blank=True)

    sova_candidate_id = models.CharField(max_length=100, blank=True)
    sova_result_id = models.CharField(max_length=100, blank=True)

    status = models.CharField(max_length=50, blank=True)
    language = models.CharField(max_length=20, blank=True)

    time_added = models.DateTimeField(null=True, blank=True)
    time_completed = models.DateTimeField(null=True, blank=True)

    raw_data = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["candidate__last_name", "candidate__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "process",
                    "candidate",
                    "assessment_type",
                    "scale",
                    "sova_result_id",
                ],
                name="unique_historical_assessment_result",
            )
        ]

    def __str__(self):
        return f"{self.candidate} - {self.assessment_type} ({self.scale})"


class HistoricalAssessmentScore(models.Model):
    result = models.ForeignKey(
        "processes.HistoricalAssessmentResult",
        on_delete=models.CASCADE,
        related_name="scores",
    )

    name = models.CharField(max_length=255)
    category = models.CharField(max_length=100, blank=True)
    scale = models.CharField(max_length=50, blank=True)

    score = models.FloatField(null=True, blank=True)
    percentile = models.FloatField(null=True, blank=True)

    raw_value = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["category", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["result", "name", "category", "scale"],
                name="unique_historical_assessment_score",
            )
        ]

    def __str__(self):
        return f"{self.name}: {self.score or self.percentile}"


class AIPromptTemplate(models.Model):
    """
    Editable business instructions for an AI feature.

    Technical instructions, safety rules and required output formats
    should remain protected in the application code.
    """

    LANGUAGE_CHOICES = [
        ("sv", "Swedish"),
        ("en", "English"),
    ]

    key = models.CharField(
        max_length=100,
        help_text=(
            "Stable technical key used by the application, "
            "for example personality_interpretation."
        ),
    )

    name = models.CharField(
        max_length=200,
        help_text="Human-readable name shown to administrators.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text=(
            "Explain what this prompt controls and where "
            "the generated content is displayed."
        ),
    )

    language = models.CharField(
        max_length=10,
        choices=LANGUAGE_CHOICES,
        default="sv",
    )

    prompt_text = models.TextField(
        help_text=(
            "Editable instructions for tone, focus, length "
            "and interpretation style."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        help_text=(
            "When inactive, Talena will fall back to the "
            "protected default prompt in the code."
        ),
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_ai_prompt_templates",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "name",
            "language",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "key",
                    "language",
                ],
                name="unique_ai_prompt_key_language",
            ),
        ]

        verbose_name = "AI prompt"
        verbose_name_plural = "AI prompts"

    def __str__(self):
        return f"{self.name} ({self.language.upper()})"


class AIPromptTemplateVersion(models.Model):
    """
    Saved revision of an administrator-editable AI prompt.

    Revisions are immutable snapshots used for lightweight
    prompt history and restore.
    """

    ACTION_CHOICES = [
        ("save", "Saved"),
        ("restore", "Restored"),
    ]

    prompt = models.ForeignKey(
        AIPromptTemplate,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    prompt_text = models.TextField()

    is_active = models.BooleanField(
        default=True,
    )

    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES,
        default="save",
    )

    saved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="saved_ai_prompt_versions",
    )

    saved_at = models.DateTimeField(
        default=timezone.now,
    )

    restored_from = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="restore_versions",
    )

    class Meta:
        ordering = [
            "-saved_at",
            "-id",
        ]

        verbose_name = "AI prompt version"
        verbose_name_plural = "AI prompt versions"

    def __str__(self):
        return (
            f"{self.prompt.name} "
            f"({self.prompt.language.upper()}) · "
            f"{self.saved_at:%Y-%m-%d %H:%M}"
        )


class PinnedProject(models.Model):
    """A user's shortcuts to accessible, active test processes."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pinned_projects",
    )
    process = models.ForeignKey(
        TestProcess,
        on_delete=models.CASCADE,
        related_name="pins",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "process"],
                name="unique_pinned_project_per_user",
            ),
        ]
        ordering = ["sort_order", "-created_at", "-pk"]
