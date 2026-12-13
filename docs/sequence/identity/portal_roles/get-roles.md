# GET /portal/identity/roles

Danh sách vai trò chỉ đọc dành cho Admin. Hệ thống sử dụng ba vai trò cố định theo UC-06; các nút "Thêm vai trò", "Sửa" và "Khóa" bị vô hiệu hóa, chưa có endpoint thay đổi vai trò hệ thống.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_roles
    participant SAd as identity.services.admin
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: admin_roles() — GET /portal/identity/roles
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN) chặn 401/403
    R->>SAd: list_roles(session_factory)
    SAd->>AR: read_roles(db)
    AR->>DB: read_roles() — SELECT role ORDER BY role_code
    AR-->>SAd: list IdentityRole
    SAd-->>R: list code, name
    R-->>B: 200 identity/portal/roles/list.html
```
