# GET /portal/identity/employees/{account_key}

UC-07 AC-15, AC-16 · Hồ sơ Nhân viên chỉ đọc.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as identity.routers.portal_employees
    participant Service as identity.services.accounts
    participant Repo as identity.repository.accounts
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/employees/{account_key} — Chọn một Nhân viên
    Route->>Route: Xác thực Nhân viên và AccountParams
    Route->>Service: get_account_details(key, role=employee)
    Service->>Repo: Đọc tài khoản và vai trò theo khóa
    Repo->>DB: SELECT theo khóa
    DB-->>Service: Tài khoản nếu có
    Service-->>Route: Đầy đủ trường hồ sơ Nhân viên hoặc không tìm thấy nếu sai vai trò
    Route-->>Browser: 200 hồ sơ chỉ đọc gồm mã, họ tên, ngày sinh, địa chỉ, email, điện thoại, vai trò và trạng thái hoặc 404 (identity/portal/directory/account.html)
```
