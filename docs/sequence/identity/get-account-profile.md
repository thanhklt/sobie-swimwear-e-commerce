# GET /account/profile

UC-04 · Xem hồ sơ của mình. Thêm `?edit=1` để mở chế độ Sửa.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AccountService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Mở hồ sơ với phiên Khách hàng (tùy chọn edit=1)
    Route->>Service: Xác thực phiên và đọc hồ sơ theo khóa tài khoản trong phiên
    Service-->>Route: Dữ liệu và trạng thái phiên
    alt Query edit=1
        Route-->>Browser: 200 strict-origin, form Sửa với mã tài khoản và email chỉ xem
    else Mặc định
        Route-->>Browser: 200 strict-origin, trang Xem và thông báo khi saved=1
    end
```
