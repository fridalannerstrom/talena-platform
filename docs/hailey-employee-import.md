# Hailey integration and employee import

Talena admins enable Hailey for a company from its **Integrations** tab and assign a responsible company user. The customer-side **Integrations** page appears only after an integration is enabled. The assigned user enters the Hailey API key and activates the connection. The key is encrypted before it is stored. The API host defaults to the Hailey sandbox projection and can be overridden with `HAILEY_API_BASE_URL`.

On a project, editors can select **Import → Import from Hailey**, choose employees, and add them to the project. The import stores only first name, last name, and company email in Talena. It does not import other Hailey employee fields or send assessment invitations. **Add candidate** always opens the manual entry form. Excel import is available from the Import menu.

Configure the sandbox API host in the local `.env` file or deployment environment if it differs from the default:

```dotenv
HAILEY_API_BASE_URL=https://open-api-projection.hhrdemo.app
```

The token-encryption key is derived from Django's `SECRET_KEY`. Keep that deployment secret stable: rotating it requires customers to enter their Hailey keys again.
