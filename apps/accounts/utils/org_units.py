import re
import unicodedata

from django.db import transaction

from apps.accounts.models import CompanyMember, OrgUnit, UserOrgUnitAccess


DEFAULT_ORG_UNIT_NAME = "Main account"
DEFAULT_ORG_UNIT_CODE = "MAIN"


def generate_org_unit_code(company, name):
    """Create a readable, unique unit code from its name within a company."""
    normalized_name = unicodedata.normalize("NFKD", name)
    ascii_name = normalized_name.encode("ascii", "ignore").decode("ascii")
    base_code = re.sub(r"[^A-Z0-9]+", "_", ascii_name.upper()).strip("_") or "UNIT"
    max_length = OrgUnit._meta.get_field("unit_code").max_length

    suffix_number = 1
    while True:
        suffix = "" if suffix_number == 1 else f"_{suffix_number}"
        code = f"{base_code[:max_length - len(suffix)]}{suffix}"
        if not OrgUnit.objects.filter(company=company, unit_code__iexact=code).exists():
            return code
        suffix_number += 1


def get_or_create_main_org_unit(company):
    """
    Ensures that a company always has a default/root org unit.

    This is used when the company does not need a custom account structure.
    """
    unit, created = OrgUnit.objects.get_or_create(
        company=company,
        unit_code=DEFAULT_ORG_UNIT_CODE,
        defaults={
            "name": DEFAULT_ORG_UNIT_NAME,
            "parent": None,
        },
    )

    return unit


@transaction.atomic
def ensure_user_has_default_orgunit(user, company, permission="editor"):
    """
    Ensures that a user:
    - is a member of the company
    - has a primary org unit
    - has access to the default/main org unit

    Returns:
        membership, main_unit, access
    """
    main_unit = get_or_create_main_org_unit(company)

    membership, _ = CompanyMember.objects.get_or_create(
        company=company,
        user=user,
        defaults={
            "primary_org_unit": main_unit,
        },
    )

    if not membership.primary_org_unit_id:
        membership.primary_org_unit = main_unit
        membership.save(update_fields=["primary_org_unit"])

    access, created_access = UserOrgUnitAccess.objects.get_or_create(
        user=user,
        org_unit=membership.primary_org_unit,
        defaults={
            "permission": permission,
        },
    )

    return membership, membership.primary_org_unit, access