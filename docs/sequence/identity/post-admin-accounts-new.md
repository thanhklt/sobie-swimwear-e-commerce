# POST /api/v1/identity/portal/accounts/new

UC-06 · Tạo tài khoản.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Gửi Origin, vai trò, hồ sơ và mật khẩu
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Service: Xác nhận quyền Admin trong transaction
    Service->>Data: Kiểm tra dữ liệu, cấp mã, băm mật khẩu và ghi account
    Note over Service: Ngày sinh không được sau ngày hiện tại theo Asia/Ho_Chi_Minh
    Service->>Data: Nếu vai trò Khách hàng, gọi ShoppingService tạo cart và wishlist trong cùng transaction
    Service-->>Route: Kết quả xử lý nghiệp vụ
    Route-->>Browser: 303 về nhóm customers khi tạo Khách hàng, employees khi tạo Nhân viên/Admin; hoặc 400 lỗi theo trường
```

Admin mới được tạo theo UC-06 và xuất hiện trong nhóm Nhân viên & Admin, phù hợp phạm vi quản lý tài khoản của UC-07/08.

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
