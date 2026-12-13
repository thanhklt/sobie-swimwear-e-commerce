# GET /register

UC-01 Main 1, 1a, AC-18.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.storefront_register
    participant Service as identity.services.registration
    participant Store as identity.repository.challenges
    participant Redis as Redis
    Browser->>Route: GET /register — Mở trang đăng ký với return_url tùy chọn
    Note over Route: Nếu có return_url, áp dụng danh sách đích nội bộ của GET storefront login
    Route->>Route: Kiểm tra đích quay lại theo danh sách cho phép của storefront
    Route->>Route: Đọc phiên storefront do middleware xác thực
    alt Có phiên hợp lệ
        Route-->>Browser: Chuyển về trang chủ (identity/storefront/register/register.html)
    else Khách vãng lai
        opt Có cookie đăng ký và không yêu cầu bắt đầu lại
            Route->>Service: Đọc bước đăng ký hiện tại
            Service->>Store: Đọc trạng thái lượt đăng ký
            Store->>Redis: GET khóa của lượt
            Redis-->>Store: Trạng thái lượt đăng ký
            Store-->>Service: Trạng thái lượt đăng ký
            opt Lượt đang ở bước OTP đăng ký qua email
                Service->>Store: Đọc TTL cooldown theo email
                Store->>Redis: PTTL khóa cooldown OTP
                Redis-->>Store: Mili giây còn lại
                Store-->>Service: Số giây còn lại
            end
            Service-->>Route: Kết quả bước đăng ký
        end
        Route-->>Browser: Biểu mẫu tương ứng, đếm ngược và khóa nút gửi lại nếu còn thời gian chờ OTP (identity/storefront/register/register.html)
        Note over Browser,Route: Giữ đích hợp lệ trong form OTP và các liên kết điều hướng đăng ký, đăng nhập, Google
    end
```
