# GET /api/v1/identity/portal/accounts/new

UC-06 · Mở form tạo tài khoản.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as SessionService
    Browser->>Route: Mở trang với phiên Admin
    Route->>Service: Xác thực phiên và quyền Admin
    Service-->>Route: Trạng thái phiên
    Route->>Route: Chuẩn bị biểu mẫu có ba vai trò cố định
    alt HX-Request true
        Route-->>Browser: 200 fragment form, strict-origin, Vary HX-Request, Cache-Control no-store
        Browser->>Browser: HTMX hx-get thay nội dung #account-create-content, mở dialog
    else Truy cập thông thường
        Route-->>Browser: 200 trang form đầy đủ, strict-origin, Vary HX-Request
    end
    Note over Browser: Nút ở Tổng quan và Tài khoản dùng hx-get, hx-target và hx-sync replace.<br/>Giữ URL, danh sách và hồ sơ đang xem; Đóng/Escape hủy GET bằng htmx:abort.<br/>Lỗi tải có nút Thử lại; không có JavaScript thì href vẫn mở trang form.<br/>ID và label trong popup có tiền tố create- để không trùng form sửa phía sau.
```
