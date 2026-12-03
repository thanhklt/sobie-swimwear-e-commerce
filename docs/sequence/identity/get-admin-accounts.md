# GET /api/v1/identity/portal/accounts

UC-07 và UC-08 · Danh sách, tìm kiếm và điểm vào khóa/mở khóa cho Admin.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Repository as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: Mở danh sách với group (all/employees/customers, mặc định all), q và page
    Route->>Route: Xác thực phiên Admin, kiểm tra AccountListQuery
    Route->>Service: search_accounts(roles, search, page)
    Service->>Repository: list_accounts(roles, search, offset, limit)
    Repository->>DB: Chọn cả ba vai trò, chỉ employee và admin, hoặc chỉ customer; tìm kiếm rồi phân trang 20 dòng
    DB-->>Repository: Tài khoản thuộc nhóm đã chọn, gồm cả Admin trong nhóm nội bộ
    Repository-->>Service: Các dòng và vai trò
    Service-->>Route: Tài khoản và has_next
    Route-->>Browser: 200 trang Tài khoản, Tất cả và hai bộ lọc nhóm, bảng hoặc trạng thái trống; sidebar Tài khoản và Vai trò chưa triển khai
```

Theo UC-07 và UC-08, Admin xem và quản lý được tài khoản của cả ba vai trò, gồm Admin khác và chính mình. Mặc định `all` hiển thị và tìm trên cả ba vai trò, kể cả URL cũ chỉ có `q`. Nhóm `employees` hiển thị Nhân viên & Admin, nhóm `customers` chỉ hiển thị Khách hàng. Bảng có họ tên, email, số điện thoại, vai trò và trạng thái. Tìm kiếm, phân trang và thao tác khóa/mở khóa giữ nhóm đang chọn. Không thay đổi phân quyền và ràng buộc phải còn ít nhất một Admin hoạt động.
