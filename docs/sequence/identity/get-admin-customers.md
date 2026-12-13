# GET /portal/identity/customers

UC-07 · Danh sách và sub-form chi tiết Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_customers
    participant Service as identity.services.admin
    participant Data as identity.repository.accounts
    Browser->>Route: GET /portal/identity/customers — Mở danh sách hoặc gửi q, status, page, selected và kết quả lưu, khóa hoặc mở khóa
    Route->>Service: Xác thực phiên Nhân viên
    Route->>Route: Kiểm tra EmployeeAccountListQuery; cố định phạm vi Khách hàng
    Service->>Data: Truy vấn danh sách theo vai trò Khách hàng, từ khóa, trạng thái và trang
    Service-->>Route: Danh sách tài khoản và thông tin trang kế tiếp
    alt Vừa lưu, khóa hoặc mở khóa và selected hợp lệ nhưng đã rời trang kết quả
        Route-->>Browser: 303 đến hồ sơ selected kèm q, status, page và kết quả thao tác
    else Hiển thị danh sách
        Route->>Service: Yêu cầu thống kê tổng số Khách hàng theo trạng thái
        Service->>Data: Đếm tài khoản theo vai trò và trạng thái
        Service-->>Route: Tổng số, số hoạt động và số bị khóa
        Route-->>Browser: 200 giao diện hai khung, Cache-Control no-store (identity/portal/directory/accounts.html)
        Note over Browser: Nếu khách vừa thao tác còn trên trang, chọn khách đó và hiện thông báo trong khung hồ sơ của họ
        Note over Browser: Khách đang Hoạt động có nút Khóa; khách Bị khóa có nút Mở khóa, đều yêu cầu xác nhận
    end
```
