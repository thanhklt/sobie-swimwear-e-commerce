# GET /portal/identity/customers/{account_key}/edit

UC-07 AC-17, AC-19 · Form sửa hồ sơ Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_customers
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: employee_customer_edit() — GET /portal/identity/customers/{account_key}/edit
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE) chặn 401/403
    R->>RA: _get_account(session_factory, account_key, role=Role.CUSTOMER)
    RA->>SA: get_account_details(session_factory, key, role=Role.CUSTOMER)
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    DB-->>AR: dòng account và role_code
    AR-->>SA: (IdentityAccount, Role) | None
    SA->>SA: public_account(account, role)
    SA-->>RA: dict | None
    opt Không có hoặc không phải Khách hàng
        RA-->>B: 404 HTTPException
    end
    RA-->>R: account
    R->>RA: _account_form(request, saved, title, account, values=account, email_readonly=True)
    RA-->>B: 200 identity/portal/accounts/_account_form.html
```
