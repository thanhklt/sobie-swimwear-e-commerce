# GET /api/v1/identity/portal/customers/{account_key}/edit

UC-07 AC-17, AC-19 · Form sửa hồ sơ Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as Router và middleware
    participant Service as AccountService
    participant Repo as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: Mở Chỉnh sửa hồ sơ Khách hàng
    Route->>Route: Xác thực Nhân viên và AccountParams
    Route->>Service: get_account_details(key, role=customer)
    Service->>Repo: Đọc tài khoản và vai trò theo khóa
    Repo->>DB: SELECT hồ sơ
    DB-->>Service: Dữ liệu hiện có
    Service-->>Route: Hồ sơ công khai hoặc không tìm thấy nếu sai vai trò
    Route-->>Browser: 200 form hồ sơ với email chỉ xem và xác nhận khóa hoặc mở khóa theo trạng thái, hoặc 404
```
