# POST /portal/identity/password

UC-05 · Đổi mật khẩu portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_password
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: POST /portal/identity/password — Gửi Origin, mật khẩu hiện tại, mật khẩu mới và xác nhận
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Service: Khóa account và xác nhận phiên nội bộ
    Service->>Data: Xác thực mật khẩu hiện tại và mật khẩu mới
    Service->>Data: Ghi bcrypt mới và xóa tất cả phiên của account cùng transaction
    Service-->>Route: Kết quả xử lý nghiệp vụ
    Route-->>Browser: 303 /portal/identity/login để đăng nhập lại hoặc 400 lỗi theo trường
```
