# GET /login

Đích chuyển trang sau khi đăng ký bằng email ở UC-01 Main 8. Điểm vào đăng nhập bằng mật khẩu và Google của UC-02.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_login
    participant RAu as identity.routers._auth
    participant SR as identity.services.registration
    participant CR as identity.repository.challenges
    participant Redis as Redis
    B->>R: storefront_login_form() — GET /login
    opt Đã có phiên storefront
        R-->>B: 303 → return_url hợp lệ hoặc /
    end
    R->>R: _browser_cookie(request)
    opt Có cookie __Host-sobie-registration
        R->>SR: consume_registration_success(session_factory, browser)
        SR->>SR: _read_flow(store, _flow_key(browser))
        SR->>CR: read_a_challenge(key)
        CR->>Redis: read_a_challenge() — GET identity:registration:flow:...
        opt Lượt có kind registered
            SR->>SR: _write_flow(store, key, raw, None)
            SR->>CR: update_a_challenge_if_unchanged(key, raw, None)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET xóa key
        end
        SR-->>R: registered
        Note over R,SR: Lỗi Redis chỉ ghi log, registered = False
    end
    R->>RAu: _login_page(request, options, registered)
    RAu-->>B: 200 identity/storefront/login/page.html, thông báo đã đăng ký nếu registered
```
