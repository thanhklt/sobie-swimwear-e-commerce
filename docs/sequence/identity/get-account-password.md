# GET /account/password

UC-05 · Form đổi mật khẩu storefront.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.storefront_password
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts
    Browser->>Route: GET /account/password — Mở trang với phiên Khách hàng
    Route->>Service: Xác thực phiên và kiểm tra tài khoản đã có mật khẩu Sobie
    Service-->>Route: Dữ liệu và trạng thái phiên
    Route-->>Browser: 200 strict-origin và biểu mẫu đổi mật khẩu hoặc 403 (identity/_common/password.html)
```
