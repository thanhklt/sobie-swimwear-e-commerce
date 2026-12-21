# POST /register/password

UC-01 Main 6–8, E1, E6, E7.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_register
    participant RRg as identity.routers._registration
    participant SR as identity.services.registration
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant CR as identity.repository.challenges
    participant SC as shopping.services.customer_setup
    participant CaR as shopping.repository.carts
    participant WR as shopping.repository.wishlists
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: create_registration_password() — POST /register/password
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
    RRg->>SR: complete_email_registration(session_factory, browser, password, password_confirmation)
    SR->>SR: _read_flow(store, _flow_key(browser))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET key
    opt Không có lượt password
        SR-->>RRg: RegistrationResult 400 bắt đầu lại
    end
    SR->>RU: password_validation_error(password, confirmation)
    opt Mật khẩu không hợp lệ
        SR-->>RRg: RegistrationResult 400 bước password
    end
    SR->>SR: _write_flow(store, key, raw, pending busy)
    SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
    CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
    rect rgb(240, 245, 250)
        Note over SR,DB: transaction(db)
        SR->>AR: read_a_account(db, email=grant.email)
        AR->>DB: read_a_account() — SELECT account JOIN role theo lower(email)
        opt Email chưa có tài khoản
            SR->>SR: create_customer(db, email, password)
            SR->>AR: read_a_account_password_hash(db, password)
            AR->>DB: read_a_account_password_hash() — SELECT crypt(password, gen_salt bf 10)
            SR->>AR: read_a_account_next_suffix(db, prefix=KH)
            AR->>DB: read_a_account_next_suffix() — SELECT identity.next_account_suffix(KH)
            SR->>AR: create_a_account_customer(db, account_id, email, password_hash, google_sub=None, created_at)
            AR->>DB: create_a_account_customer() — SELECT role customer, INSERT account (flush)
            SR->>SC: initialize_customer_shopping(db, account_key)
            SC->>CaR: create_a_cart(db, account_key)
            CaR->>DB: create_a_cart() — INSERT shopping.cart
            SC->>WR: create_a_wishlist(db, account_key)
            WR->>DB: create_a_wishlist() — INSERT shopping.wishlist
        end
        Note over SR,DB: Commit khi thành công, rollback khi lỗi
    end
    alt Lỗi khác ràng buộc email duy nhất
        SR->>SR: _write_flow(store, key, pending, grant)
        SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        SR-->>RRg: RegistrationResult 500 bước password
    else Email đã tồn tại hoặc trùng ràng buộc email
        SR->>SR: _write_flow(store, key, pending, None)
        SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
        SR-->>RRg: RegistrationResult 409 Email đã được sử dụng
    else Tạo thành công
        SR->>SR: mark_success(store, key, pending)
        SR->>SR: _write_flow(store, key, pending, flow registered)
        SR->>CR: update_a_challenge_if_unchanged(key, expected, value, ttl)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
    end
    SR-->>RRg: RegistrationResult
    opt Lỗi bất ngờ trong action
        RRg->>RRg: RegistrationResult 503
    end
    RRg->>RRg: _render_registration(request, options, browser, result)
    alt stage registered
        RRg-->>B: 303 → /login kèm return_url nếu có, giữ cookie trình duyệt
    else Lỗi
        RRg-->>B: register/page.html kèm thông báo, status theo kết quả
    end
```
