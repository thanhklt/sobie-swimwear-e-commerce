# GET /api/v1/identity/portal/employees

UC-07 AC-16, AC-20 · Danh sách Nhân viên chỉ đọc trong portal Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as Router và middleware
    participant Service as AdminAccountService
    participant Repo as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: GET danh sách với q và page
    Route->>Route: Xác thực Nhân viên và AccountListQuery
    Route->>Service: search_accounts(role=employee)
    Service->>Repo: Lọc vai trò Nhân viên, từ khóa và phân trang
    Repo->>DB: SELECT tài khoản và vai trò, loại Khách hàng và Admin
    DB-->>Service: Các tài khoản khớp
    Service-->>Route: Hồ sơ công khai và trang kế tiếp
    Route-->>Browser: 200 bảng có liên kết Xem hồ sơ, Cache-Control no-store
```
