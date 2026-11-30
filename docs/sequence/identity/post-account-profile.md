# POST /account/profile

UC-04 · Lưu hồ sơ của mình.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Service as AccountService
    participant Data as Repository và PostgreSQL
    Browser->>Route: Gửi Origin và các trường hồ sơ được sửa
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Service: Cập nhật hồ sơ của chủ phiên Khách hàng
    Service->>Service: Bỏ qua email nếu được gửi và kiểm tra dữ liệu được sửa (ngày sinh dd/mm/yyyy)
    Service->>Data: Khóa tài khoản, kiểm tra phiên và số điện thoại trùng
    Service->>Data: Lưu các trường được sửa trong transaction
    Service-->>Route: Kết quả xử lý nghiệp vụ
    alt Lưu thành công
        Route-->>Browser: 303 về chế độ Xem với saved=1
    else Dữ liệu không hợp lệ
        Route-->>Browser: 400, chế độ Sửa với dữ liệu vừa nhập và lỗi theo trường
    end
```
