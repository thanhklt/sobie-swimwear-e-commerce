# GET /portal/identity/password

UC-05 · Form đổi mật khẩu portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_password
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts
    Browser->>Route: GET /portal/identity/password — Mở trang với phiên nội bộ
    Route->>Service: Xác thực phiên và kiểm tra tài khoản có mật khẩu Sobie
    Service-->>Route: Dữ liệu và trạng thái phiên
    Route-->>Browser: 200 strict-origin và biểu mẫu đổi mật khẩu (identity/_common/password.html)
```
