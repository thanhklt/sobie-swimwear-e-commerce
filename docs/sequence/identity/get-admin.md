# GET /api/v1/identity/portal

UC-02 · Trang đích portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as SessionService
    participant AdminService as AdminAccountService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Mở trang đích của portal
    Route->>Service: Middleware xác thực và gia hạn portal_session
    Service->>Data: Lấy vai trò hiện tại
    Service-->>Route: Phiên và vai trò
    alt Phiên Admin hợp lệ
        Route->>AdminService: account_overview(role từ AdminOverviewQuery)
        AdminService->>Data: Đếm tổng, hoạt động và bị khóa cho từng vai trò
        AdminService->>Data: Lấy tối đa 4 tài khoản mới nhất, lọc vai trò nếu có
        Note over Data: ORDER BY account_created_at DESC, account_key DESC
        Data-->>AdminService: Thống kê toàn hệ thống và danh sách mới tạo
        AdminService-->>Route: Chỉ số, phân bố vai trò, trạng thái và hồ sơ công khai
        Route-->>Browser: 200 Tổng quan Admin, Cache-Control no-store; ngày hiển thị Asia/Ho_Chi_Minh
        Note over Browser: Tab Tất cả / Khách hàng / Nhân viên / Admin tải lại GET ?role=...<br/>Chỉ lọc bảng mới tạo; các thống kê giữ phạm vi toàn hệ thống<br/>Mã, tên và mũi tên tài khoản mở GET /portal/accounts?selected=account_key<br/>Danh sách và subform hiển thị tài khoản được chọn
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
