# GET /login/google/callback

UC-01 1b.2–5, E1, E6, E8 và UC-02 1c, 1d, AC-7.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_google
    participant RRg as identity.routers._registration
    participant SG as identity.services.google
    participant SR as identity.services.registration
    participant OIDC as identity.google_oidc
    participant SS as identity.services.sessions
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant CR as identity.repository.challenges
    participant SC as shopping.services.customer_setup
    participant CaR as shopping.repository.carts
    participant WR as shopping.repository.wishlists
    participant DB as PostgreSQL
    participant Redis as Redis
    participant G as Google OIDC
    B->>R: google_registration_callback() — GET /login/google/callback
    R->>R: options.parameters() lấy state, code, error
    R->>RRg: _run_registration(request, options, browser, action)
    opt Đã có phiên storefront
        RRg-->>B: 303 → /
    end
    opt Không có cookie trình duyệt
        RRg-->>B: 400 register/page.html Lượt xác minh đã hết hạn
    end
    RRg->>SG: complete_google_registration(session_factory, browser, state, code, provider_error)
    SG->>SR: _read_flow(store, _google_flow_key(browser, state))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET lượt Google theo state
    opt Thiếu lượt hoặc sai state
        SG->>SR: _read_flow(store, _google_flow_key(browser, rỗng))
        SR->>CR: read_a_challenge(key)
        CR->>Redis: read_a_challenge() — GET ngữ cảnh lỗi
        SG-->>RRg: RegistrationResult 400 kèm login, return_url của ngữ cảnh
    end
    SG->>SR: _write_flow(store, google_key, raw, None)
    SR->>CR: update_a_challenge_if_unchanged(key, raw, None)
    CR->>Redis: update_a_challenge_if_unchanged() — EVAL xóa lượt dùng một lần
    SG->>SG: _finish_google_registration(session_factory, store, browser, flow, code, provider_error)
    opt Google trả lỗi hoặc thiếu code
        SG-->>RRg: RegistrationResult 400
    end
    SG->>OIDC: get_google_oidc().exchange_code(code, nonce, code_verifier)
    OIDC->>G: client.fetch_access_token(redirect_uri, code, code_verifier) — POST token endpoint
    G-->>OIDC: token kèm id_token
    OIDC->>G: client.parse_id_token(token, nonce, claims_options) — kiểm chữ ký qua JWKS
    OIDC->>OIDC: kiểm nonce, sub, email
    OIDC-->>SG: GoogleIdentity(sub, email, email_verified)
    opt Xác thực Google lỗi
        SG-->>RRg: RegistrationResult 400
    end
    SG->>SR: _read_flow(store, _flow_key(browser))
    SR->>CR: read_a_challenge(key)
    CR->>Redis: read_a_challenge() — GET lượt đăng ký của trình duyệt
    SG->>SR: _write_flow(store, key, raw, pending busy)
    SR->>CR: update_a_challenge_if_unchanged(key, raw, pending, ttl)
    CR->>Redis: update_a_challenge_if_unchanged() — EVAL _COMPARE_AND_SET
    opt Đang bận hoặc ghi không thành
        SG-->>RRg: RegistrationResult 409
    end
    SG->>SG: _resolve_google(session_factory, identity)
    opt email_verified khác True
        SG->>SG: raise _GoogleRejected
    end
    rect rgb(240, 245, 250)
        Note over SG,DB: transaction(db) cho tài khoản, liên kết và phiên
        SG->>AR: read_a_account_for_update(db, google_sub=sub)
        AR->>DB: read_a_account() — SELECT account JOIN role theo sub FOR UPDATE
        opt Chưa có theo sub
            SG->>RU: normalize_email(identity.email)
            SG->>AR: read_a_account_for_update(db, email=email)
            AR->>DB: read_a_account() — SELECT account JOIN role theo lower(email) FOR UPDATE
        end
        alt Chưa có tài khoản
            SG->>SR: create_customer(db, email, google_sub=sub)
            SR->>AR: read_a_account_next_suffix(db, prefix=KH)
            AR->>DB: read_a_account_next_suffix() — SELECT identity.next_account_suffix(KH)
            SR->>AR: create_a_account_customer(db, account_id, email, password_hash=None, google_sub, created_at)
            AR->>DB: create_a_account_customer() — SELECT role customer, INSERT account (flush)
            SR->>SC: initialize_customer_shopping(db, account_key)
            SC->>CaR: create_a_cart(db, account_key)
            CaR->>DB: create_a_cart() — INSERT shopping.cart
            SC->>WR: create_a_wishlist(db, account_key)
            WR->>DB: create_a_wishlist() — INSERT shopping.wishlist
            SG->>AR: read_a_account_for_update(db, account_key)
            AR->>DB: read_a_account() — SELECT account JOIN role FOR UPDATE
        else Tài khoản hiện có
            SG->>SG: _check_customer(account)
            alt Chưa liên kết Google
                SG->>AR: update_a_account_google_sub(db, account_key, google_sub)
                AR->>DB: update_a_account_google_sub() — UPDATE account_google_sub
            else sub đã lưu khác sub Google
                SG->>SG: raise _GoogleRejected
            end
        end
        SG->>SS: issue_session(db, account, STOREFRONT)
        SS->>SeR: create_a_session(db, account_key, token_hash, created_at, expires_at)
        SeR->>DB: create_a_session() — INSERT session (flush)
        Note over SG,DB: Commit khi thành công, rollback khi lỗi
    end
    opt IntegrityError trên account_account_email_key hoặc account_account_google_sub_key
        SG->>SG: _google_conflict(exc) rồi _resolve_google(session_factory, identity) trong transaction mới
    end
    alt _GoogleRejected hoặc lỗi khác
        SG->>SR: _write_flow(store, key, pending, previous)
        SR->>CR: update_a_challenge_if_unchanged(key, pending, previous)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL khôi phục lượt trước
        SG-->>RRg: RegistrationResult 400 hoặc 500
    else Thành công
        SG->>SR: clear_completed_flow(store, key, pending)
        SR->>CR: update_a_challenge_if_unchanged(key, pending, None)
        CR->>Redis: update_a_challenge_if_unchanged() — EVAL xóa lượt
        SG-->>RRg: RegistrationResult signed_in, session_token, return_url, login
    end
    RRg->>RRg: _render_registration(request, options, browser, result)
    alt stage signed_in
        RRg->>RRg: _valid_storefront_return_url(request, result.return_url)
        RRg-->>B: 303 → đích nội bộ hợp lệ hoặc /, đặt cookie storefront_session, xóa cookie trình duyệt
    else Lỗi và login
        RRg-->>B: identity/storefront/login/page.html kèm thông báo, giữ return_url hợp lệ
    else Lỗi
        RRg-->>B: identity/storefront/register/page.html kèm thông báo
    end
```
