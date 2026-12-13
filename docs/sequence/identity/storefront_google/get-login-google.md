# GET /login/google

UC-01 1b.1 và UC-02 1c, AC-7.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_google
    participant RRg as identity.routers._registration
    participant SG as identity.services.google
    participant SR as identity.services.registration
    participant OIDC as identity.google_oidc
    participant CR as identity.repository.challenges
    participant Redis as Redis
    B->>R: start_google_registration() — GET /login/google
    R->>R: _requested_return_url(request, options.return_url)
    opt Có return_url hợp lệ và đã có phiên
        R-->>B: 303 → return_url
    end
    R->>RRg: _run_registration(request, options, browser, action, create_browser=True, login)
    opt Đã có phiên storefront
        RRg-->>B: 303 → /
    end
    RRg->>RRg: browser = cookie hoặc token_urlsafe(32)
    RRg->>SG: begin_google_registration(session_factory, browser, return_url, login)
    SG->>SR: _read_flow(store, _flow_key(browser))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET identity:registration:flow:...
    opt Lượt trước đang bận
        SG-->>RRg: RegistrationResult 409
    end
    SG->>SG: _Flow.new(google, 600, nonce, verifier, return_url, login)
    SG->>OIDC: get_google_oidc().authorization_url(state, nonce, code_verifier)
    OIDC->>OIDC: client.create_authorization_url(redirect_uri, state, nonce, code_verifier)
    OIDC-->>SG: URL ủy quyền Google
    opt Lỗi cấu hình hoặc tạo URL
        SG-->>RRg: RegistrationResult 503
    end
    SG->>SR: _write_flow(store, _google_flow_key(browser, stamp), None, flow)
    SR->>CR: update_a_challenge_if_unchanged(key, None, flow, ttl)
    CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
    opt Ghi không thành
        SG-->>RRg: RegistrationResult 400
    end
    SG->>SR: _read_flow(store, _google_flow_key(browser, rỗng))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET ngữ cảnh lỗi
    SG->>SR: _write_flow(store, context_key, raw, flow google_error_context)
    SR->>CR: update_a_challenge_if_unchanged(key, raw, flow, ttl)
    CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
    SG-->>RRg: RegistrationResult(location)
    RRg->>RRg: _render_registration(request, options, browser, result)
    alt Có location
        RRg-->>B: 303 → Google, đặt cookie __Host-sobie-registration
    else Lỗi và login=1
        RRg-->>B: identity/storefront/login/page.html kèm thông báo, status theo kết quả
    else Lỗi
        RRg-->>B: identity/storefront/register/page.html kèm thông báo, status theo kết quả
    end
```

Khi bắt đầu đăng nhập Google, router chỉ lưu đích return_url thuộc danh sách đường dẫn hợp lệ của storefront (trang chủ, tìm kiếm kèm query, chi tiết sản phẩm, yêu thích và checkout).
