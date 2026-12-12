# GET /portal

UC-02 · Trang đích portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_home
    participant Service as identity.services.sessions
    participant AdminService as identity.services.admin
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: GET /portal — Mở trang đích của portal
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
        Route-->>Browser: 200 Tổng quan Admin, Cache-Control no-store; ngày hiển thị Asia/Ho_Chi_Minh (identity/portal/overview/overview.html)
        Note over Browser: Tab Tất cả / Khách hàng / Nhân viên / Admin tải lại GET ?role=...<br/>Chỉ lọc bảng mới tạo; các thống kê giữ phạm vi toàn hệ thống<br/>Mã, tên và mũi tên tài khoản mở GET /portal/identity/accounts?selected=account_key<br/>Danh sách và subform hiển thị tài khoản được chọn
    else Phiên Nhân viên hợp lệ
        Route-->>Browser: 200 Khung trang Tổng quan Nhân viên với sidebar và liên kết khách hàng (identity/portal/overview/overview.html)
        Browser->>Route: GET /portal/reporting/dashboard (HTMX, HX-Target: main-content)
        alt Tải Tổng quan bán hàng thành công
            Route-->>Browser: 200 Nội dung Tổng quan bán hàng kèm sidebar OOB (identity/portal/overview/overview.html)
        else Lỗi tải Tổng quan bán hàng
            Browser->>Browser: Ẩn dòng Đang tải và hiện thông báo Không tải được tổng quan bán hàng. Vui lòng tải lại trang.
        end
    else Chưa đăng nhập
        Route-->>Browser: 303 /portal/identity/login
    end
```
