# GET /portal/identity/login

UC-02 · Hiển thị đăng nhập portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_login
    participant Service as identity.services.sessions
    participant Data as identity.repository.sessions
    Browser->>Route: GET /portal/identity/login — Mở trang đăng nhập quản trị
    Route->>Service: Middleware kiểm tra portal_session nếu có
    Service->>Data: Đọc và gia hạn phiên hợp lệ
    Service-->>Route: Dữ liệu và trạng thái phiên
    Route-->>Browser: 200 strict-origin và biểu mẫu đăng nhập hoặc 303 /portal nếu đã có phiên (identity/portal/login/portal_login.html)
```
