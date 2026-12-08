# GET /api/v1/identity/portal/employees

UC-07 AC-16, AC-20 · Danh sách và sub-panel chi tiết Nhân viên chỉ đọc trong portal Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Repo as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: GET danh sách với q, status (all/active/locked), page, selected
    Route->>Route: Xác thực Nhân viên và EmployeeAccountListQuery
    Route->>Service: search_accounts(roles=(employee,)) và account_status_summary(roles=(employee,))
    Service->>Repo: Lọc vai trò Nhân viên, từ khóa, trạng thái và phân trang; đếm tổng theo trạng thái
    Repo->>DB: SELECT tài khoản và vai trò, loại Khách hàng và Admin
    DB-->>Service: Các tài khoản khớp và tổng hợp trạng thái
    Service-->>Route: Hồ sơ công khai, trang kế tiếp và KPI trạng thái
    Route-->>Browser: 200 giao diện Main/Sub chỉ đọc (bảng trái + sub-panel chi tiết đầy đủ bên phải), Cache-Control no-store
```

Danh sách và sub-panel hiển thị mã tài khoản, họ tên, ngày sinh, địa chỉ, email, số điện thoại, vai trò và trạng thái ở chế độ chỉ đọc.
