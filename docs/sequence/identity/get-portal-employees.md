# GET /portal/identity/employees

UC-07 AC-16, AC-20 · Danh sách và sub-panel chi tiết Nhân viên chỉ đọc trong portal Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as identity.routers.portal_employees
    participant Service as identity.services.admin
    participant Repo as identity.repository.accounts
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/employees — danh sách với q, status (all/active/locked), page, selected
    Route->>Route: Xác thực Nhân viên và EmployeeAccountListQuery
    Route->>Service: search_accounts_page(roles=(employee,)) và account_status_summary(roles=(employee,))
    Service->>Repo: Lọc vai trò Nhân viên, từ khóa, trạng thái và phân trang; đếm tổng theo trạng thái
    Repo->>DB: SELECT tài khoản và vai trò, loại Khách hàng và Admin
    DB-->>Service: Các tài khoản khớp và tổng hợp trạng thái
    Service-->>Route: Hồ sơ công khai, trang kế tiếp và KPI trạng thái
    Route-->>Browser: 200 giao diện Main/Sub chỉ đọc (bảng trái + sub-panel chi tiết đầy đủ bên phải), Cache-Control no-store (identity/portal/directory/accounts.html)
```

Danh sách và sub-panel hiển thị mã tài khoản, họ tên, ngày sinh, địa chỉ, email, số điện thoại, vai trò và trạng thái ở chế độ chỉ đọc.
