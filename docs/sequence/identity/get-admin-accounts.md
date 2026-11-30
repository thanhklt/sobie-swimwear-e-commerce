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
    Route->>Service: search_accounts(role, search, page)
    Service->>Repository: list_accounts(role, search, offset, limit)
    Repository->>DB: Lọc đúng employee hoặc customer, tìm kiếm rồi phân trang 20 dòng
    DB-->>Repository: Tài khoản thuộc nhóm đã chọn (không có Admin)
    Repository-->>Service: Các dòng và vai trò
    Service-->>Route: Tài khoản và has_next
    Route-->>Browser: 200 trang Tài khoản, hai nhóm, bảng hoặc trạng thái trống; sidebar Tài khoản và Vai trò chưa triển khai
```

Quyết định giao diện ngày 30/11/2026: chỉ hiển thị Nhân viên và Khách hàng; ẩn Admin khỏi hai danh sách. Tìm kiếm, phân trang và thao tác khóa/mở khóa giữ nhóm đang chọn. Đây là cập nhật phạm vi hiển thị theo yêu cầu developer, thay cho danh sách gộp mọi vai trò trước đây; không thay đổi quyền quản lý tài khoản.

Câu hỏi mở:
- [GD] Mặc định mở nhóm Nhân viên khi chưa có `group`; developer chưa chốt nhóm mặc định.
