# POST /portal/identity/password

UC-05 · Đổi mật khẩu portal.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_password
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: portal_password_save() — POST /portal/identity/password
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    R->>RA: _save_password(request, body, actor, session_factory)
    RA->>SA: change_password(session_factory, actor, PORTAL, current, password, confirmation)
    rect rgb(240, 245, 250)
        Note over SA,DB: transaction(db)
        SA->>SA: active_actor(db, actor, roles của cổng)
        SA->>AR: read_a_account_record_for_update(db, actor.account_key)
        AR->>DB: read_a_account_record(lock=True) — SELECT account JOIN role FOR UPDATE
        SA->>SeR: read_a_session_exists(db, actor, now)
        SeR->>DB: read_a_session_exists() — SELECT session còn hạn
        opt Sai vai trò, tài khoản không ACTIVE hoặc phiên đã hết
            SA-->>RA: raise SessionAccessError(403)
        end
        SA->>AR: read_a_account_password_matches(db, current, account.account_hash_password)
        AR->>DB: read_a_account_password_matches() — SELECT crypt(current, hash) = hash
        SA->>RU: password_validation_error(password, password)
        opt Sai mật khẩu hiện tại, mật khẩu mới không hợp lệ, trùng mật khẩu cũ hoặc nhập lại không khớp
            SA-->>RA: raise AccountFormError(field)
        end
        SA->>AR: read_a_account_password_hash(db, password)
        AR->>DB: read_a_account_password_hash() — SELECT crypt(password, gen_salt bf 10)
        SA->>AR: update_a_account(db, account)
        AR->>DB: update_a_account() — UPDATE account_hash_password (flush)
        SA->>SeR: delete_sessions_for_account(db, actor.account_key)
        SeR->>DB: delete_sessions_for_account() — DELETE mọi session của tài khoản
        Note over SA,DB: Commit khi thành công, rollback khi lỗi
    end
    alt AccountFormError
        RA->>RA: _password_page(request, error)
        RA-->>B: 400 identity/_common/password.html kèm lỗi
    else Đổi thành công
        RA-->>B: 303 → /portal/identity/login?password_changed=1, xóa cookie portal_session
    end
```
