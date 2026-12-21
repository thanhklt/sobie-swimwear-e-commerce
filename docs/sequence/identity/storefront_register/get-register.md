# GET /register

UC-01 Main 1, 1a, AC-18.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_register
    participant RRg as identity.routers._registration
    participant SR as identity.services.registration
    participant CR as identity.repository.challenges
    participant Redis as Redis
    B->>R: registration_form() — GET /register
    opt Đã có phiên storefront
        R-->>B: 303 → /
    end
    R->>R: _browser_cookie(request)
    alt Có cookie và restart khác 1
        R->>RRg: _run_registration(request, options, browser, action)
        opt Đã có phiên storefront
            RRg-->>B: 303 → /
        end
        opt Không có cookie __Host-sobie-registration
            RRg->>RRg: _render_registration(request, options, None, RegistrationResult 400)
            RRg-->>B: 400 identity/storefront/register/page.html Lượt xác minh đã hết hạn
        end
        RRg->>SR: get_registration_stage(session_factory, browser)
        SR->>SR: _read_flow(store, _flow_key(browser))
        SR->>CR: read_a_challenge(key)
        CR->>Redis: read_a_challenge() — GET key
        alt Lượt ở bước otp hoặc password
            SR->>SR: with_resend_wait(store, result)
            opt Kết quả ở bước otp
                SR->>CR: read_a_challenge_ttl(_cooldown_key(otp, email))
                CR->>Redis: read_a_challenge_ttl() — PTTL cooldown
            end
        else Không có lượt
            SR->>SR: RegistrationResult() bước email
        end
        SR-->>RRg: RegistrationResult
        opt Lỗi bất ngờ trong action
            RRg->>RRg: RegistrationResult 503
        end
        RRg->>RRg: _render_registration(request, options, browser, result)
        RRg-->>B: 200 identity/storefront/register/page.html theo bước, đặt cookie trình duyệt
    else Bắt đầu mới
        R->>RRg: _render_registration(request, options, browser, RegistrationResult())
        RRg->>RRg: browser = cookie hoặc token_urlsafe(32)
        RRg-->>B: 200 identity/storefront/register/page.html bước email, đặt cookie __Host-sobie-registration
    end
```
