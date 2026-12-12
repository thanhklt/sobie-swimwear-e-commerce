# POST /login

UC-02 · Đăng nhập bằng mật khẩu storefront.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.storefront_login
    participant Service as identity.services.sessions
    participant Redis
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: POST /login — Gửi Origin, identifier, password và return_url tùy chọn
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi gia hạn phiên hoặc đếm Redis
    end
    Route->>Route: Chỉ dùng đích nội bộ chuẩn hóa gồm trang chủ, tìm kiếm kèm query, chi tiết sản phẩm, yêu thích và checkout
    alt Phiên storefront đã hợp lệ
        Route-->>Browser: 303 tới trang đích
    else Chưa có phiên
        Route->>Service: Xác thực tại storefront
        Service->>Redis: Đếm lần gửi mật khẩu theo IP
        alt Vượt giới hạn
            Service-->>Route: 429
        else Trong giới hạn
            Service->>Data: Kiểm tra mật khẩu, vai trò Khách hàng và trạng thái
            opt Tài khoản hợp lệ
                Service->>Data: Lưu hash mã phiên và thời hạn 30 phút
            end
            Service-->>Route: Mã phiên hoặc lỗi biểu mẫu
        end
        Route-->>Browser: 303 tới trang đích kèm storefront_session, hoặc lỗi
    end
```
