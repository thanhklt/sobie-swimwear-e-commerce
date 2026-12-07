# GET /api/v1/identity/portal/customers

UC-07 · Danh sách và sub-form chi tiết Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Mở danh sách hoặc gửi q, status (all/active/locked), page, selected
    Route->>Service: Xác thực phiên Nhân viên
    Route->>Route: Kiểm tra EmployeeAccountListQuery; cố định phạm vi Khách hàng
    Service->>Data: Truy vấn danh sách theo vai trò Khách hàng, từ khóa, trạng thái và trang
    Service->>Data: Thống kê tổng số Khách hàng theo trạng thái (total/active/locked)
    Service-->>Route: Danh sách tài khoản, số lượng theo trạng thái và trạng thái phiên
    Route-->>Browser: 200 giao diện Main/Sub Khách hàng (bảng trái + sub-form xem/sửa/khóa bên phải), Cache-Control no-store
```
