# GET /portal/identity/password

UC-05 · Form đổi mật khẩu portal.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_password
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: portal_password_form() — GET /portal/identity/password
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    R->>RA: _password_form(request, actor, session_factory)
    RA->>RA: _get_account(session_factory, actor.account_key)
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
    alt Tài khoản chưa có mật khẩu (chỉ Google)
        RA-->>B: raise SessionAccessError(403)
    else Có mật khẩu
        RA->>RA: _password_page(request)
        RA-->>B: 200 identity/_common/password.html
    end
```
