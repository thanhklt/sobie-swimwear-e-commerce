# GET /login/google

UC-01 1b.1 và UC-02 1c, AC-7.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.storefront_google
    participant Service as identity.services.google
    participant Redis as Trạng thái đăng ký (Redis)
    participant Google as Google OIDC
    Browser->>Route: GET /login/google — Chọn Google, kèm login=1 nếu từ đăng nhập và return_url tùy chọn
    Route->>Route: Kiểm tra đường dẫn nội bộ được phép
    Route->>Service: Khởi tạo lượt OIDC
    alt Tạo lượt thành công
        Service->>Redis: Lưu cờ login, đích hợp lệ, nonce và PKCE verifier theo cặp trình duyệt và state
        Service->>Redis: Lưu cờ login và đích của lượt gần nhất để hiển thị lỗi khi thiếu hoặc sai state
        Service-->>Route: URL ủy quyền Google
        Route-->>Browser: Chuyển hướng
        Browser->>Google: Xác thực với Google
    else Khởi tạo thất bại
        Route-->>Browser: Hiển thị lỗi trên trang khởi tạo, giữ đích đã lọc
    end
```

Khi bắt đầu đăng nhập Google, router chỉ lưu đích return_url thuộc danh sách đường dẫn hợp lệ của storefront (trang chủ, tìm kiếm kèm query, chi tiết sản phẩm, yêu thích và checkout).
