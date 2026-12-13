# GET /portal/identity/customers/{account_key}

UC-07 · Chi tiết khách cho Nhân viên.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_customers
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts
    Browser->>Route: GET /portal/identity/customers/{account_key} — Mở hồ sơ Khách hàng, có thể kèm saved hoặc lock và q, status, page
    Route->>Service: Xác thực phiên Nhân viên
    Service->>Data: Đọc hồ sơ theo khóa và giới hạn ở vai trò Khách hàng
    Service-->>Route: Dữ liệu và trạng thái phiên
    alt Có hồ sơ Khách hàng
        Route-->>Browser: 200 hồ sơ, trạng thái, liên kết sửa và xác nhận khóa hoặc mở khóa theo trạng thái (identity/portal/directory/account.html)
        Note over Browser: Hiển thị kết quả thao tác nếu có. Nút Danh sách khách hàng mang theo q, status, page nếu có ngữ cảnh
    else Sai vai trò hoặc không tìm thấy hồ sơ
        Route-->>Browser: 404
    end
```
