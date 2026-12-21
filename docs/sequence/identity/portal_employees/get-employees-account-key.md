# GET /portal/identity/employees/{account_key}

UC-07 AC-15, AC-16 · Hồ sơ Nhân viên chỉ đọc.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_employees
    participant RE as identity.routers._employee
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: employee_account() — GET /portal/identity/employees/{account_key}
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE) chặn 401/403
    R->>RE: _account_page(request, options, session_factory, account_key, Role.EMPLOYEE)
    RE->>RA: _get_account(session_factory, key, role=Role.EMPLOYEE)
    RA->>SA: get_account_details(session_factory, key, role=Role.EMPLOYEE)
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    DB-->>AR: dòng account và role_code
    AR-->>SA: (IdentityAccount, Role) | None
    SA->>SA: public_account(account, role)
    SA-->>RA: dict | None
    opt Không có hoặc không phải Nhân viên
        RA-->>B: 404 HTTPException
    end
    RA-->>RE: account
    RE-->>B: 200 identity/portal/directory/detail.html (chỉ đọc)
```
