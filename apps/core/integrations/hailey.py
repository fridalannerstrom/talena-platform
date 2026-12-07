"""Small, read-only client for importing Hailey employees into Talena projects."""

from __future__ import annotations

import base64
import hashlib
from urllib.parse import quote

import requests
from django.conf import settings
from cryptography.fernet import Fernet, InvalidToken


class HaileyApiError(Exception):
    """A safe-to-display error from the Hailey employee endpoint."""


def _token_cipher():
    # Fernet provides authenticated encryption. Derive a purpose-specific key
    # from Django's deployment secret so no additional plaintext key is needed.
    material = f"{settings.SECRET_KEY}:talena:hailey-api-token:v1".encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(material).digest())
    return Fernet(key)


def encrypt_api_token(token):
    return _token_cipher().encrypt(token.strip().encode("utf-8")).decode("ascii")


def decrypt_api_token(encrypted_token):
    try:
        return _token_cipher().decrypt(encrypted_token.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
        raise HaileyApiError(
            "Hailey-nyckeln kunde inte läsas. Spara integrationen igen med en ny nyckel."
        ) from exc


class HaileyClient:
    def __init__(self, token=None):
        self.base_url = settings.HAILEY_API_BASE_URL.rstrip("/")
        self.token = (token or "").strip()
        if not self.token:
            raise HaileyApiError("Hailey API-nyckel saknas. Lägg till den under Integrationer.")
        if not self.base_url.startswith("https://"):
            raise HaileyApiError("Haileys API-adress måste använda HTTPS.")

    def get_employees(self) -> list[dict]:
        try:
            response = requests.get(
                f"{self.base_url}/Employees",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=(5, 25),
            )
        except requests.RequestException as exc:
            raise HaileyApiError(
                "Kunde inte nå Hailey. Kontrollera API-adressen och försök igen."
            ) from exc

        if response.status_code == 401:
            raise HaileyApiError(
                "Hailey avvisade API-nyckeln. Kontrollera att nyckeln är giltig."
            )
        if response.status_code == 403:
            raise HaileyApiError(
                "API-nyckeln saknar behörighet att läsa medarbetare i Hailey."
            )
        if response.status_code == 404:
            raise HaileyApiError(
                "Hailey hittade inget företag eller inga medarbetare för nyckeln."
            )
        try:
            response.raise_for_status()
            employees = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise HaileyApiError(
                "Hailey svarade oväntat. Försök igen eller kontrollera API-versionen."
            ) from exc

        if not isinstance(employees, list):
            raise HaileyApiError("Hailey returnerade ett oväntat medarbetarformat.")

        # Only expose fields needed to create Talena candidates. Hailey's
        # employee schema may also contain highly sensitive HR/payroll data.
        return [self._employee_fields(employee) for employee in employees if isinstance(employee, dict)]

    @staticmethod
    def _employee_fields(employee: dict) -> dict:
        # Never pass Hailey's full employee response (which can include
        # sensitive HR data) into Talena's import/sync flow.
        return {
            "employee_id": str(employee.get("employeeId") or ""),
            "first_name": str(employee.get("firstName") or "").strip(),
            "last_name": str(employee.get("lastName") or "").strip(),
            "email": str(employee.get("companyEmail") or "").strip().lower(),
            "employment_status": str(employee.get("employmentStatus") or "").strip(),
        }

    def get_employee(self, employee_id: str) -> dict:
        """Fetch one employee after a Hailey change notification."""
        try:
            response = requests.get(
                f"{self.base_url}/Employees/{quote(str(employee_id), safe='')}",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=(5, 25),
            )
        except requests.RequestException as exc:
            raise HaileyApiError("Kunde inte nå Hailey för att uppdatera medarbetaren.") from exc

        if response.status_code == 401:
            raise HaileyApiError("Hailey avvisade API-nyckeln. Kontrollera att nyckeln är giltig.")
        if response.status_code == 403:
            raise HaileyApiError("API-nyckeln saknar behörighet att läsa medarbetaren i Hailey.")
        if response.status_code == 404:
            raise HaileyApiError("Hailey hittade inte den ändrade medarbetaren.")
        try:
            response.raise_for_status()
            employee = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise HaileyApiError("Hailey svarade oväntat vid hämtning av medarbetaren.") from exc
        if not isinstance(employee, dict):
            raise HaileyApiError("Hailey returnerade ett oväntat medarbetarformat.")
        return self._employee_fields(employee)
