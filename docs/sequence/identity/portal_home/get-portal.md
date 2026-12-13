# GET /portal

UC-02 · Trang đích portal.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_home
    participant SAd as identity.services.admin
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: portal_home() — GET /portal
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    opt Phiên của Admin
        R->>SAd: account_overview(session_factory, role)
        loop Mỗi vai trò trong Role
            SAd->>AR: read_account_counts_by_status(db, roles=(item,))
            AR->>DB: read_account_counts_by_status() — SELECT count và sum theo trạng thái
        end
        SAd->>AR: read_accounts_recent(db, role, limit=4)
        AR->>DB: read_accounts_recent() — SELECT account JOIN role ORDER BY account_created_at DESC LIMIT 4
        SAd->>SAd: public_account(account, role) cho từng dòng
        SAd-->>R: overview
    end
    R-->>B: 200 identity/portal/overview/page.html
```
