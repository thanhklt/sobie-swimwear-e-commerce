# POST /logout

UC-03 · Đăng xuất storefront qua form; chống CSRF bằng `SameSite=Lax` và Origin, không dùng CSRF token.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_logout
    participant RAu as identity.routers._auth
    participant SS as identity.services.sessions
    participant RU as identity.services._rules
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: logout() — POST /logout
    Note over B,R: SessionMiddleware trả 403 nếu Origin không hợp lệ, không cần CSRF token
    R->>RAu: _logout(request, session_factory)
    RAu->>SS: logout(session_factory, cookie storefront_session, STOREFRONT)
    opt Có token
        SS->>RU: hash_token(token)
        rect rgb(240, 245, 250)
            Note over SS,DB: transaction(db)
            SS->>SeR: delete_a_session_for_portal(db, token_hash, roles)
            SeR->>DB: delete_a_session_for_portal() — DELETE session theo hash và vai trò của cổng
        end
    end
    RAu-->>B: 303 → /, xóa cookie storefront_session
```
