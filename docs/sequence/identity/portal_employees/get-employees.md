# GET /portal/identity/employees

UC-07 AC-16, AC-20 · Danh sách và sub-panel chi tiết Nhân viên chỉ đọc trong portal Nhân viên.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_employees
    participant RE as identity.routers._employee
    participant SAd as identity.services.admin
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: employee_accounts() — GET /portal/identity/employees
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE) chặn 401/403
    R->>RE: _account_list(request, session_factory, query, Role.EMPLOYEE)
    RE->>SAd: search_accounts_page(session_factory, roles=(Role.EMPLOYEE,), search, page, status)
    SAd->>AR: read_accounts(db, roles, search, offset, limit=21, status, sort)
    AR->>DB: read_accounts() — SELECT account JOIN role ORDER BY LIMIT OFFSET
    SAd->>SAd: public_account(account, role) cho từng dòng
    SAd-->>RE: (accounts, has_next)
    RE->>SAd: account_status_summary(session_factory, roles=(Role.EMPLOYEE,))
    SAd->>AR: read_account_counts_by_status(db, roles)
    AR->>DB: read_account_counts_by_status() — SELECT count và sum theo trạng thái
    SAd-->>RE: total, active, locked
    RE-->>B: 200 identity/portal/directory/list.html
```

Danh sách và sub-panel hiển thị mã tài khoản, họ tên, ngày sinh, địa chỉ, email, số điện thoại, vai trò và trạng thái ở chế độ chỉ đọc.
