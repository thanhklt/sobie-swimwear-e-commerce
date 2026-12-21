# GET /portal/identity/customers

UC-07 · Danh sách và sub-form chi tiết Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_customers
    participant RE as identity.routers._employee
    participant SAd as identity.services.admin
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: employee_customers() — GET /portal/identity/customers
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE) chặn 401/403
    R->>RE: _account_list(request, session_factory, query, Role.CUSTOMER)
    RE->>SAd: search_accounts_page(session_factory, roles=(Role.CUSTOMER,), search, page, status)
    SAd->>AR: read_accounts(db, roles, search, offset, limit=21, status, sort)
    AR->>DB: read_accounts() — SELECT account JOIN role ORDER BY LIMIT OFFSET
    SAd->>SAd: public_account(account, role) cho từng dòng
    SAd-->>RE: (accounts, has_next)
    opt GET có selected kèm saved hoặc lock và selected không thuộc trang
        RE-->>B: 303 → /portal/identity/customers/{selected}?q, status, page, saved hoặc lock
    end
    RE->>SAd: account_status_summary(session_factory, roles=(Role.CUSTOMER,))
    SAd->>AR: read_account_counts_by_status(db, roles)
    AR->>DB: read_account_counts_by_status() — SELECT count và sum theo trạng thái
    SAd-->>RE: total, active, locked
    RE-->>B: 200 identity/portal/directory/list.html
```
