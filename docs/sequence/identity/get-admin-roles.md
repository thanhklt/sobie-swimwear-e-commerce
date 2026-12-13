# GET /portal/identity/roles

Danh sách vai trò chỉ đọc dành cho Admin. Hệ thống sử dụng ba vai trò cố định theo UC-06; các nút "Thêm vai trò", "Sửa" và "Khóa" bị vô hiệu hóa, chưa có endpoint thay đổi vai trò hệ thống.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_roles
    participant Session as identity.services.sessions
    participant Service as identity.services.admin
    participant Repository as identity.repository.accounts
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/roles
    Route->>Session: Xác thực portal_session
    Session-->>Route: Phiên và vai trò hiện tại
    alt Phiên Admin hợp lệ
        Route->>Service: list_roles()
        Service->>Repository: read_roles(db)
        Repository->>DB: ORM SELECT identity.role ORDER BY role_code
        DB-->>Repository: Các vai trò
        Repository-->>Service: Danh sách ORM
        Service-->>Route: Tên và mã vai trò
        Route-->>Browser: 200 HTML, Cache-Control no-store, nút thêm disabled (identity/portal/roles/roles.html)
        Browser->>Browser: Tìm theo tên/mã không phân biệt hoa thường; sắp xếp tên A–Z hoặc Z–A
        Note over Browser: Lọc và sắp xếp danh sách đã tải bằng JavaScript; không gửi yêu cầu thay đổi dữ liệu
    else Phiên đăng nhập không có quyền Admin
        Route-->>Browser: 403 Từ chối truy cập
    else Chưa đăng nhập portal
        Route-->>Browser: 303 Trang đăng nhập portal
    end
```
