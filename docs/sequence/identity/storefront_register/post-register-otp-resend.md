# POST /register/otp/resend

UC-01 4a, E5, AC-18.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_register
    participant RRg as identity.routers._registration
    participant SR as identity.services.registration
    participant AR as identity.repository.accounts
    participant CR as identity.repository.challenges
    participant NE as notification.services.email
    participant NS as notification.services.smtp
    participant DB as PostgreSQL
    participant Redis as Redis
    participant SMTP as Máy chủ SMTP
    B->>R: resend_registration_otp() — POST /register/otp/resend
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
    RRg->>SR: resend_email_challenge(session_factory, browser)
    SR->>SR: _read_flow(store, _flow_key(browser))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET key
    alt Không có lượt otp
        SR-->>RRg: RegistrationResult 400 bắt đầu lại
    else OTP đang khóa và chưa tới retry_at
        SR->>SR: _locked_otp(previous)
        SR->>SR: with_resend_wait(store, result)
        opt Kết quả ở bước otp
            SR->>CR: read_a_challenge_ttl(_cooldown_key(otp, email))
            CR->>Redis: read_a_challenge_ttl() — PTTL cooldown
        end
    else OTP cũ chưa hết hạn
        SR->>SR: with_resend_wait(store, result)
        opt Kết quả ở bước otp
            SR->>CR: read_a_challenge_ttl(_cooldown_key(otp, email))
            CR->>Redis: read_a_challenge_ttl() — PTTL cooldown
        end
        SR-->>RRg: RegistrationResult 400 gửi lại sau 5 phút
    else Được gửi lại
        rect rgb(240, 245, 250)
            Note over SR,DB: transaction(db)
            SR->>AR: read_a_account(db, email=previous.email)
            AR->>DB: read_a_account() — SELECT account JOIN role theo lower(email)
        end
        opt Email đã có tài khoản
            SR->>SR: _write_flow(store, key, raw, None)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
            SR-->>RRg: RegistrationResult 409 Email đã được sử dụng
        end
        SR->>SR: _send_challenge(store, key, raw, flow otp, previous)
        SR->>SR: _write_flow(store, key, expected, pending busy)
        SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        opt Lượt đang bận
            SR-->>RRg: RegistrationResult 409
        end
        SR->>CR: update_a_challenge_if_unchanged(cooldown_key, None, claim, 300)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET giữ cooldown
        opt Còn trong cooldown
            SR->>SR: _write_flow(store, key, pending, previous)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
            SR-->>RRg: RegistrationResult 400 gửi lại sau 5 phút hoặc OTP đang khóa
        end
        SR->>SR: generate_otp()
        SR->>NE: send(email, registration_otp, otp)
        NE->>NE: render_email(template, data)
        NE->>NS: send_message(email, subject, body)
        NS->>NS: asyncio.to_thread(_send_message, ...)
        NS->>SMTP: _send_message() — SMTP.send_message(message)
        alt Gửi email lỗi
            SR->>CR: update_a_challenge_if_unchanged(cooldown_key, claim, None)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL xóa cooldown
            SR->>SR: _write_flow(store, key, pending, previous)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
            SR-->>RRg: RegistrationResult 503
        else Đã gửi
            SR->>CR: update_a_challenge_if_unchanged(cooldown_key, claim, claim, 300)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL đặt lại TTL cooldown
            SR->>SR: _write_flow(store, key, pending, challenge otp)
            SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
            CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        end
        SR->>SR: with_resend_wait(store, result)
        opt Kết quả ở bước otp
            SR->>CR: read_a_challenge_ttl(_cooldown_key(otp, email))
            CR->>Redis: read_a_challenge_ttl() — PTTL cooldown
        end
    end
    SR-->>RRg: RegistrationResult
    opt Lỗi bất ngờ trong action
        RRg->>RRg: RegistrationResult 503
    end
    RRg->>RRg: _render_registration(request, options, browser, result)
    RRg-->>B: register/page.html bước otp với thời gian chờ gửi lại, status theo kết quả
```
