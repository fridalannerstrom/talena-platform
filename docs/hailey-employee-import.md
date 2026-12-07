# Hailey integration and employee import

Talena admins enable Hailey for a company from its **Integrations** tab and assign a responsible company user. The customer-side **Integrations** page appears only after an integration is enabled. The assigned user enters the Hailey API key and activates the connection. The key is encrypted before it is stored. The API host defaults to the Hailey sandbox projection and can be overridden with `HAILEY_API_BASE_URL`.

On a project, editors can select **Import → Import from Hailey**, search employees, and add them to the project. The import list shows Hailey employees with employment status `In service` by default; editors can switch to all employees. The import stores only first name, last name, and company email in Talena. New invitations follow the project's automatic invitation setting. **Add candidate** always opens the manual entry form. Excel import is available from the Import menu.

Each integration has a unique callback URL, shown to its responsible user when the connection is active. Add that URL as a webhook in Hailey. Hailey posts the changed employee ID; Talena then fetches that employee and updates the linked candidate's first name, last name, and company email. Only employees previously linked by an import are updated. The webhook never adds a person to a project or sends an assessment. Company-level change notifications without an employee ID are acknowledged and ignored. The responsible user can generate a new callback URL if the current one is exposed; after rotation, update the URL in Hailey.

Configure the sandbox API host in the local `.env` file or deployment environment if it differs from the default:

```dotenv
HAILEY_API_BASE_URL=https://open-api-projection.hhrdemo.app
```

The token-encryption key is derived from Django's `SECRET_KEY`. Keep that deployment secret stable: rotating it requires customers to enter their Hailey keys again.
