# GET /api/v1/identity/portal

UC-02 · Trang đích portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as SessionService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Mở trang đích của portal
    Route->>Service: Middleware xác thực và gia hạn portal_session
    Service->>Data: Lấy vai trò hiện tại
    Service-->>Route: Phiên và vai trò
    alt Phiên Admin hợp lệ
        Route-->>Browser: 200 Tổng quan Admin với liên kết quản lý tài khoản
    else Phiên Nhân viên hợp lệ
        Route-->>Browser: 200 Khung trang Tổng quan Nhân viên với sidebar và liên kết khách hàng
        Browser->>Route: GET /api/v1/reporting/staff/dashboard (HTMX, HX-Target: main-content)
        alt Tải Tổng quan bán hàng thành công
            Route-->>Browser: 200 Nội dung Tổng quan bán hàng kèm sidebar OOB
        else Lỗi tải Tổng quan bán hàng
            Browser->>Browser: Ẩn dòng Đang tải và hiện thông báo Không tải được tổng quan bán hàng. Vui lòng tải lại trang.
        end
    else Chưa đăng nhập
        Route-->>Browser: 303 /api/v1/identity/portal/login
    end
```
