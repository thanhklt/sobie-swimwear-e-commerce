# GET /portal/identity/accounts/new

UC-06 · Mở form tạo tài khoản.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_accounts
    participant RA as identity.routers._account
    B->>R: new_account_form() — GET /portal/identity/accounts/new
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN) chặn 401/403
    R->>RA: _account_form(request, options.saved, title, account={}, values={}, roles=list(Role), creating=True)
    alt HX-Request true
        RA-->>B: 200 identity/portal/accounts/_account_form_fields.html (modal), Vary HX-Request
    else Tải trang thường
        RA-->>B: 200 identity/portal/accounts/_account_form.html, Vary HX-Request
    end
```
