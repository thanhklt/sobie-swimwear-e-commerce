# POST /portal/identity/logout

UC-03 · Đăng xuất portal qua form; chống CSRF bằng `SameSite=Lax` và Origin, không dùng CSRF token.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_logout
    participant RAu as identity.routers._auth
    participant SS as identity.services.sessions
    participant RU as identity.services._rules
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: logout() — POST /portal/identity/logout
    Note over B,R: SessionMiddleware trả 403 nếu Origin không hợp lệ, không cần CSRF token
    R->>RAu: _logout(request, session_factory)
    RAu->>SS: logout(session_factory, cookie portal_session, PORTAL)
    opt Có token
        SS->>RU: hash_token(token)
        rect rgb(240, 245, 250)
            Note over SS,DB: transaction(db)
            SS->>SeR: delete_a_session_for_portal(db, token_hash, roles)
            SeR->>DB: delete_a_session_for_portal() — DELETE session theo hash và vai trò của cổng
        end
    end
    RAu-->>B: 303 → /portal/identity/login, xóa cookie portal_session
```
