# Hailey employee import (sandbox)

Talena's first Hailey flow reads the employee list from `GET /Employees` and lets a Talena platform admin add selected people to an existing test project. The import stores only first name, last name, and company email in Talena. It does not import Hailey's other employee fields or send assessment invitations.

The import is limited to Talena platform admins while it uses one environment-level sandbox token. This avoids exposing the connected Hailey sandbox company to customer tenants.

Configure these values in the local `.env` file or the deployment environment:

```dotenv
HAILEY_API_BASE_URL=https://open-api-projection.hhrdemo.app
HAILEY_API_TOKEN=
```

Create a Hailey sandbox access token with permission to view employees. Keep the token in the environment variable; do not commit it or put it in a Talena database field. The sandbox API address can be overridden with `HAILEY_API_BASE_URL` if Hailey provides a different API host.

From a project, choose **Add candidate → Import employees from Hailey**, select the people to add, then use the project's existing test-sending action when ready. Re-importing an employee already in the project will not create a duplicate invitation.

When customer companies need their own Hailey accounts, replace the shared sandbox token with a company-scoped credential setup before enabling this flow for customer users.
