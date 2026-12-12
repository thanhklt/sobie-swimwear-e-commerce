# GET /login

Đích chuyển trang sau khi đăng ký bằng email ở UC-01 Main 8. Điểm vào đăng nhập bằng mật khẩu và Google của UC-02.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.storefront_login
    participant Registration as identity.services.registration
    participant Redis as Trạng thái đăng ký (Redis)
    Browser->>Route: GET /login với return_url tùy chọn
    Route->>Route: Chỉ dùng đích nội bộ chuẩn hóa gồm trang chủ, tìm kiếm kèm query, chi tiết sản phẩm, yêu thích và checkout
    alt Có phiên storefront
        Route-->>Browser: 303 tới đích hợp lệ hoặc trang chủ
    else Chưa có phiên storefront
        opt Có cookie đăng ký
            Route->>Registration: Lấy thông báo đăng ký một lần
            Registration->>Redis: Đọc và xóa thông báo
        end
        Route-->>Browser: 200 strict-origin và biểu mẫu đăng nhập (identity/storefront/login/login.html)
        Note over Browser,Route: Giữ đích hợp lệ trong action của form và liên kết Google, Đăng ký
    end
```
