# GET /portal/identity/accounts/{account_key}/edit

UC-04/07/08 · Mở chi tiết quản trị.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_accounts
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: edit_account_form() — GET /portal/identity/accounts/{account_key}/edit
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN) chặn 401/403
    R->>RA: _get_account(session_factory, account_key)
    RA->>SA: get_account_details(session_factory, key)
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    DB-->>AR: dòng account và role_code
    AR-->>SA: (IdentityAccount, Role) | None
    SA->>SA: public_account(account, role)
    SA-->>RA: dict | None
    opt Không có tài khoản
        RA-->>B: 404 HTTPException
    end
    RA-->>R: account
    R->>R: _edit_account_page(request, account, account, saved)
    R->>RA: _account_form(request, saved, title, account, values, roles)
    RA-->>B: 200 identity/portal/accounts/_account_form.html
```
