# GET /api/v1/identity/portal/accounts

UC-07 và UC-08 · Danh sách, tìm kiếm và điểm vào khóa/mở khóa cho Admin.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Repository as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: Mở danh sách với group (employees/customers), q và page
    Route->>Route: Xác thực phiên Admin, kiểm tra AccountListQuery
    Route->>Service: search_accounts(roles, search, page)
    Service->>Repository: list_accounts(roles, search, offset, limit)
    Repository->>DB: Lọc employee và admin cho nhóm nội bộ, hoặc customer cho nhóm Khách hàng; tìm kiếm rồi phân trang 20 dòng
    DB-->>Repository: Tài khoản thuộc nhóm đã chọn, gồm cả Admin trong nhóm nội bộ
    Repository-->>Service: Các dòng và vai trò
    Service-->>Route: Tài khoản và has_next
    Route-->>Browser: 200 trang Tài khoản, hai nhóm, bảng hoặc trạng thái trống; sidebar Tài khoản và Vai trò chưa triển khai
```

Theo UC-07 và UC-08, Admin xem và quản lý được tài khoản của cả ba vai trò, gồm Admin khác và chính mình. Nhóm `employees` hiển thị Nhân viên & Admin, nhóm `customers` chỉ hiển thị Khách hàng. Bảng có họ tên, email, số điện thoại, vai trò và trạng thái. Tìm kiếm, phân trang và thao tác khóa/mở khóa giữ nhóm đang chọn. Không thay đổi phân quyền và ràng buộc phải còn ít nhất một Admin hoạt động.

Câu hỏi mở:
- [GD] Gộp Nhân viên và Admin vào một nhóm để giữ bố cục hai nhóm tài khoản; UC quy định quyền quản lý, không quy định cách chia nhóm giao diện.
- [GD] Mặc định mở nhóm Nhân viên & Admin khi chưa có `group`; developer chưa chốt nhóm mặc định.
