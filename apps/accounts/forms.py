from django import forms
from django.contrib.auth import get_user_model

from apps.accounts.models import OrgUnit, UserOrgUnitAccess, CompanyMember, Company

User = get_user_model()


DEFAULT_INVITE_SUBJECT = "Welcome to Talena"
DEFAULT_INVITE_MESSAGE = (
    "You've received a Talena account, bringing assessment processes, results "
    "and AI-supported insights together in one clear workflow."
)
DEFAULT_INVITE_SUBJECT_SV = "Välkommen till Talena"
DEFAULT_INVITE_MESSAGE_SV = (
    "Du har blivit inbjuden till Talena, där du kan arbeta med "
    "testresultat, insikter och rekryteringsprojekt på ett och samma ställe."
)
INVITE_LANGUAGE_CHOICES = (("en", "English"), ("sv", "Svenska"))



def clean_invite_subject(value):
    if "\r" in value or "\n" in value:
        raise forms.ValidationError("The email subject must be one line.")
    return value


class InviteUserForm(forms.ModelForm):
    invite_language = forms.ChoiceField(
        label="Email language",
        choices=INVITE_LANGUAGE_CHOICES,
        required=False,
        initial="en",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    invite_subject = forms.CharField(
        label="Email subject",
        max_length=160,
        initial=DEFAULT_INVITE_SUBJECT,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "data-invite-default-en": DEFAULT_INVITE_SUBJECT,
            "data-invite-default-sv": DEFAULT_INVITE_SUBJECT_SV,
        }),
    )
    invite_message = forms.CharField(
        label="Email message",
        max_length=3000,
        initial=DEFAULT_INVITE_MESSAGE,
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 5,
            "data-invite-default-en": DEFAULT_INVITE_MESSAGE,
            "data-invite-default-sv": DEFAULT_INVITE_MESSAGE_SV,
        }),
    )

    def clean_invite_subject(self):
        return clean_invite_subject(self.cleaned_data["invite_subject"])

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name"]

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise forms.ValidationError("Email is required.")
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("En användare med den e-posten finns redan.")
        return email


class AdminUserNameForm(forms.ModelForm):
    first_name = forms.CharField(
        label="Förnamn",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        label="Efternamn",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "family-name"}),
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name"]


class OrgUnitForm(forms.ModelForm):
    """Form för att skapa/redigera OrgUnit."""

    class Meta:
        model = OrgUnit
        fields = ["name", "parent"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "T.ex. District 12"}),
            "parent": forms.Select(attrs={"class": "form-select"}),
        }
        labels = {
            "name": "Enhetsnamn",
            "parent": "Överliggande enhet (valfritt)",
        }

    def __init__(self, *args, **kwargs):
        company = kwargs.pop("company", None)
        super().__init__(*args, **kwargs)
        if company is not None:
            self.fields["parent"].queryset = (
                OrgUnit.objects.filter(company=company).order_by("name")
            )


class CompanyNameForm(forms.ModelForm):
    """Rename the Talena company label without changing any integrations."""

    class Meta:
        model = Company
        fields = ["name"]

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("Ange ett företagsnamn.")
        return name


class OrgUnitNameForm(forms.ModelForm):
    """Only the display name is editable; the unit code is immutable here."""

    class Meta:
        model = OrgUnit
        fields = ["name"]

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("Ange ett namn på kontot.")
        return name


class UserOrgUnitAccessForm(forms.ModelForm):
    """Form för att koppla en User till en OrgUnit."""

    class Meta:
        model = UserOrgUnitAccess
        fields = ["user", "org_unit"]
        widgets = {
            "user": forms.Select(attrs={"class": "form-select"}),
            "org_unit": forms.Select(attrs={"class": "form-select"}),
        }
        labels = {
            "user": "Användare",
            "org_unit": "Enhet",
        }

    def __init__(self, *args, **kwargs):
        company = kwargs.pop("company", None)  # valfritt: filtrera på företag
        super().__init__(*args, **kwargs)

        # Visa bara "vanliga" users (inte staff/superuser)
        self.fields["user"].queryset = (
            User.objects
            .filter(is_superuser=False, is_staff=False)
            .order_by("email")
        )

        # Om vi vet vilket företag vi är i: visa bara users i det företaget
        if company is not None:
            self.fields["user"].queryset = (
                User.objects
                .filter(company_memberships__company=company)
                .order_by("email")
                .distinct()
            )

            # Och visa bara org units i det företaget
            self.fields["org_unit"].queryset = (
                OrgUnit.objects
                .filter(company=company)
                .order_by("name")
            )


class CompanyMemberAddForm(forms.Form):
    users = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(is_superuser=False, is_staff=False).order_by("email"),
        required=True,
        widget=forms.SelectMultiple(attrs={"class": "form-select", "size": "10"}),
        label="Välj användare",
    )
    role = forms.ChoiceField(
        choices=CompanyMember.ROLE_CHOICES,
        initial=CompanyMember.ROLE_MEMBER,
        required=True,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Roll",
    )


class CompanyMemberRoleForm(forms.Form):
    role = forms.ChoiceField(
        choices=CompanyMember.ROLE_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
        label="",
    )


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company

        fields = [
            "name",
            "org_number",
            "migration_onboarding_enabled",
        ]

        labels = {
            "name": "Företagsnamn",
            "org_number": "Org.nr",
            "migration_onboarding_enabled": (
                "Befintlig kund från Sova"
            ),
        }

        help_texts = {
            "org_number": (
                "Valfritt. Ex: 556677-8899"
            ),
            "migration_onboarding_enabled": (
                "Visa en välkomstintroduktion för "
                "företagets användare om importerade "
                "historiska testprocesser och kandidater."
            ),
        }

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex: Panem",
                    "autocomplete": "organization",
                }
            ),
            "org_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex: 12345",
                    "autocomplete": "off",
                }
            ),
            "migration_onboarding_enabled": (
                forms.CheckboxInput(
                    attrs={
                        "class": "form-check-input",
                    }
                )
            ),
        }

    def clean_name(self):
        name = (
            self.cleaned_data.get("name")
            or ""
        ).strip()

        if not name:
            raise forms.ValidationError(
                "Företagsnamn är obligatoriskt."
            )

        return name

    def clean_org_number(self):
        org = (
            self.cleaned_data.get(
                "org_number"
            )
            or ""
        ).strip()

        return org or None
    

class CompanyInviteMemberForm(forms.Form):
    invite_language = forms.ChoiceField(
        label="Email language",
        choices=INVITE_LANGUAGE_CHOICES,
        required=False,
        initial="en",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    invite_subject = forms.CharField(
        label="Email subject",
        max_length=160,
        initial=DEFAULT_INVITE_SUBJECT,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "data-invite-default-en": DEFAULT_INVITE_SUBJECT,
            "data-invite-default-sv": DEFAULT_INVITE_SUBJECT_SV,
        }),
    )
    invite_message = forms.CharField(
        label="Email message",
        max_length=3000,
        initial=DEFAULT_INVITE_MESSAGE,
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 5,
            "data-invite-default-en": DEFAULT_INVITE_MESSAGE,
            "data-invite-default-sv": DEFAULT_INVITE_MESSAGE_SV,
        }),
    )

    def clean_invite_subject(self):
        return clean_invite_subject(self.cleaned_data["invite_subject"])

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "name@company.com"})
    )
    first_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Förnamn"})
    )
    last_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Efternamn"})
    )

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()


class OrgUnitAccessAddForm(forms.Form):
    users = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=True,
        widget=forms.SelectMultiple(attrs={"class": "form-select", "size": "8"})
    )

    def __init__(self, *args, company=None, org_unit=None, **kwargs):
        super().__init__(*args, **kwargs)

        if not company or not org_unit:
            self.fields["users"].queryset = User.objects.none()
            return

        already_ids = UserOrgUnitAccess.objects.filter(org_unit=org_unit).values_list("user_id", flat=True)

        self.fields["users"].queryset = (
            User.objects
            .filter(company_memberships__company=company)
            .exclude(id__in=already_ids)
            .order_by("email")
            .distinct()
        )


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean

        if isinstance(data, (list, tuple)):
            return [single_file_clean(file, initial) for file in data]

        return [single_file_clean(data, initial)]


class HistoricalAssessmentImportForm(forms.Form):
    files = MultipleFileField(
        widget=MultipleFileInput(attrs={
            "multiple": True,
            "class": "form-control",
            "accept": ".xlsx,.xls",
        }),
        label="SOVA data extract files",
        help_text="Upload one or more Excel files exported from SOVA.",
    )

    legacy_personality_scale = forms.ChoiceField(
        required=False,
        label="Personality scale for combined SOVA extracts",
        choices=(
            ("", "Select if uploading a combined extract"),
            ("sten", "STEN (1–10)"),
            ("one_to_five", "1 to 5"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
        help_text="Use the scale selected when downloading the combined extract from SOVA.",
    )

    def clean(self):
        from apps.processes.services.legacy_sova_extract import (
            is_legacy_sova_extract, parse_legacy_sova_extract,
        )

        cleaned = super().clean()
        scale = cleaned.get("legacy_personality_scale")
        for uploaded in cleaned.get("files") or []:
            try:
                if is_legacy_sova_extract(uploaded):
                    if not scale:
                        raise ValueError("Select the personality scale for the combined extract.")
                    parse_legacy_sova_extract(uploaded, scale)
            except (ValueError, OSError, KeyError) as exc:
                raise forms.ValidationError(f"{uploaded.name}: {exc}") from exc
            finally:
                uploaded.seek(0)
        return cleaned
