# GET /portal/identity/customers/{account_key}/edit

UC-07 AC-17, AC-19 · Form sửa hồ sơ Khách hàng cho Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as identity.routers.portal_customers
    participant Service as identity.services.accounts
    participant Repo as identity.repository.accounts
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/customers/{account_key}/edit — Mở Chỉnh sửa hồ sơ Khách hàng
    Route->>Route: Xác thực Nhân viên và AccountParams
    Route->>Service: get_account_details(key, role=customer)
    Service->>Repo: Đọc tài khoản và vai trò theo khóa
    Repo->>DB: SELECT hồ sơ
    DB-->>Service: Dữ liệu hiện có
    Service-->>Route: Hồ sơ công khai hoặc không tìm thấy nếu sai vai trò
    Route-->>Browser: 200 form hồ sơ với email chỉ xem và xác nhận khóa hoặc mở khóa theo trạng thái, hoặc 404 (identity/portal/accounts/_account_form.html)
```
