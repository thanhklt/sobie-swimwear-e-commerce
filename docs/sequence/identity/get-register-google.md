# GET /api/v1/identity/register/google

UC-01 1b.1 và UC-02 1c, AC-7.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router storefront
    participant Service as GoogleAuthService
    participant Redis as Trạng thái đăng ký (Redis)
    participant Google as Google OIDC
    Browser->>Route: Chọn Google, kèm login=1 và return_url từ checkout, danh sách yêu thích hoặc chi tiết sản phẩm
    Route->>Route: Kiểm tra đường dẫn nội bộ được phép
    Route->>Service: Khởi tạo lượt OIDC
    Service->>Redis: Lưu đích hợp lệ nếu có, nonce và PKCE verifier theo cặp trình duyệt và state
    Service-->>Route: URL ủy quyền Google
    Route-->>Browser: Chuyển hướng
    Browser->>Google: Xác thực với Google
```
