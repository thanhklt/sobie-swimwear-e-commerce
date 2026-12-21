# POST /login

UC-02 · Đăng nhập bằng mật khẩu storefront.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_login
    participant RAu as identity.routers._auth
    participant SS as identity.services.sessions
    participant RU as identity.services._rules
    participant CR as identity.repository.challenges
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: password_login() — POST /login
    Note over B,R: SessionMiddleware kiểm Origin và gắn request.state.auth_portal
    R->>RAu: _password_login(request, options, body, session_factory)
    opt Đã có phiên
        RAu-->>B: 303 → return_url hợp lệ hoặc /
    end
    RAu->>SS: login_with_password(session_factory, identifier, password, STOREFRONT, client_ip)
    SS->>RU: hash_token(client_ip)
    SS->>CR: update_a_challenge_password_attempts(ip_key)
    CR->>Redis: update_a_challenge_password_attempts() — EVAL _LOGIN_ATTEMPT, cửa sổ 60 giây
    Redis-->>CR: số lần thử
    alt Quá 5 lần trong 60 giây
        SS-->>RAu: RegistrationResult 429
    else Thiếu định danh hoặc mật khẩu
        SS-->>RAu: RegistrationResult 400
    else Định danh dài hơn 255 hoặc chứa NUL
        SS-->>RAu: RegistrationResult 401
    else Đủ dữ liệu
        opt Định danh chứa @
            SS->>RU: normalize_email(identifier)
        end
        rect rgb(240, 245, 250)
            Note over SS,DB: transaction(db)
            SS->>AR: read_a_account_for_update(db, email hoặc phone)
            AR->>AR: read_a_account(..., for_update=True)
            AR->>DB: read_a_account() — SELECT account JOIN role FOR UPDATE
            AR-->>SS: Account | None
            SS->>AR: read_a_account_password_matches(db, password, account.password_hash)
            AR->>DB: read_a_account_password_matches() — SELECT crypt(password, hash) = hash
            alt Không có tài khoản, sai mật khẩu hoặc sai vai trò của cổng
                SS-->>RAu: RegistrationResult 401
            else Tài khoản không ACTIVE
                SS-->>RAu: RegistrationResult 403
            else Hợp lệ
                SS->>SS: issue_session(db, account, STOREFRONT)
                SS->>SeR: create_a_session(db, account_key, token_hash, created_at, expires_at)
                SeR->>DB: create_a_session() — INSERT session (flush)
                SS-->>RAu: RegistrationResult signed_in, session_token
            end
            Note over SS,DB: Commit khi thành công, rollback khi lỗi
        end
    end
    opt RedisError
        RAu->>RAu: RegistrationResult 503
    end
    alt Không có session_token
        RAu->>RAu: _login_page(request, options, result, identifier)
        RAu-->>B: 4xx hoặc 503 identity/storefront/login/page.html kèm thông báo
    else Đăng nhập thành công
        RAu->>RAu: _set_session_cookie(response, STOREFRONT, token)
        RAu-->>B: 303 → return_url hợp lệ hoặc /, đặt cookie storefront_session
    end
```
