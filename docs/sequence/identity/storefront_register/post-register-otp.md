# POST /register/otp

UC-01 Main 4–5, E4, AC-17, AC-18.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_register
    participant RRg as identity.routers._registration
    participant SR as identity.services.registration
    participant CR as identity.repository.challenges
    participant Redis as Redis
    B->>R: verify_registration_otp() — POST /register/otp
    R->>RRg: _run_registration(request, options, browser, action)
    opt Origin không hợp lệ
        RRg-->>B: 403 origin_rejected()
    end
    opt Đã có phiên storefront
        RRg-->>B: 303 → /
    end
    opt Không có cookie __Host-sobie-registration
        RRg->>RRg: _render_registration(request, options, None, RegistrationResult 400)
        RRg-->>B: 400 identity/storefront/register/page.html Lượt xác minh đã hết hạn
    end
    RRg->>SR: verify_registration_email(session_factory, browser, body.otp)
    SR->>SR: _verify_otp(store, _flow_key(browser), otp)
    SR->>SR: _read_flow(store, _flow_key(browser))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET key
    opt Không có lượt otp
        SR-->>RRg: RegistrationResult 400 bắt đầu lại
    end
    SR->>SR: _otp_digest(flow, otp) so khớp bằng compare_digest
    loop Khi lượt vẫn là cùng OTP
        alt attempts bằng 0
            SR->>SR: _locked_otp(flow) 429
        else OTP đã hết hạn
            SR->>SR: dừng vòng, trả OTP không đúng
        else Mã đúng
            SR->>SR: _write_flow(store, key, raw, flow password)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        else Sai lần cuối
            SR->>CR: update_a_challenge_to_exhausted(key, raw, locked, ttl, cooldown_key, 300)
            CR->>Redis: update_a_challenge_to_exhausted() — EVAL _EXHAUST_OTP
            SR->>SR: _locked_otp(locked) 429
        else Sai và còn lượt
            SR->>SR: _write_flow(store, key, raw, attempts - 1)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        end
        opt Ghi không thành vì cập nhật đồng thời
            SR->>SR: _read_flow(store, _flow_key(browser))
            SR->>CR: read_a_challenge(key)
            CR->>Redis: read_a_challenge() — GET key
        end
    end
    alt Có lỗi
        SR->>SR: with_resend_wait(store, result)
        opt Kết quả ở bước otp
            SR->>CR: read_a_challenge_ttl(_cooldown_key(otp, email))
            CR->>Redis: read_a_challenge_ttl() — PTTL cooldown
        end
    else Hợp lệ
        SR->>SR: RegistrationResult(password, email)
    end
    SR-->>RRg: RegistrationResult
    opt Lỗi bất ngờ trong action
        RRg->>RRg: RegistrationResult 503
    end
    RRg->>RRg: _render_registration(request, options, browser, result)
    RRg-->>B: register/page.html bước password, hoặc bước otp kèm lỗi 400 hay 429
```
