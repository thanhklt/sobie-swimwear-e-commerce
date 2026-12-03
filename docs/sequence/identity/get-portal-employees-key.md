# GET /api/v1/identity/portal/employees/{account_key}

UC-07 AC-15, AC-16 · Hồ sơ Nhân viên chỉ đọc.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as Router và middleware
    participant Service as AccountService
    participant Repo as AccountRepository
    participant DB as PostgreSQL
    Browser->>Route: Chọn một Nhân viên
    Route->>Route: Xác thực Nhân viên và AccountParams
    Route->>Service: get_account_details(key, role=employee)
    Service->>Repo: Đọc tài khoản và vai trò theo khóa
    Repo->>DB: SELECT theo khóa
    DB-->>Service: Tài khoản nếu có
    Service-->>Route: Đầy đủ trường hồ sơ Nhân viên hoặc không tìm thấy nếu sai vai trò
    Route-->>Browser: 200 hồ sơ chỉ đọc gồm mã, họ tên, ngày sinh, địa chỉ, email, điện thoại, vai trò và trạng thái hoặc 404
```
