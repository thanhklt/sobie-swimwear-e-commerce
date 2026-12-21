# GET /portal/identity/account

UC-07 · Luồng 1c — Xem tài khoản của tôi trong portal.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_account
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: portal_account() — GET /portal/identity/account
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    R->>RA: _get_account(session_factory, actor.account_key)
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
    R->>R: _portal_account_page(request, options.saved, account, values)
    R-->>B: 200 identity/portal/account/page.html
```
