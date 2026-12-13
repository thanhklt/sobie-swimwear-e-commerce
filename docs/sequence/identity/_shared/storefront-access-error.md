# Lỗi quyền truy cập storefront

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant MW as app.security.session
    participant SS as identity.services.sessions
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    participant R as Router storefront
    participant H as app.error.handlers
    B->>MW: dispatch(request, call_next) — yêu cầu HTML storefront
    opt Có cookie storefront_session
        MW->>SS: authenticate_session(session_factory, token, STOREFRONT)
        rect rgb(240, 245, 250)
            Note over SS,DB: transaction(db)
            SS->>SeR: update_a_session_expiry(db, token_hash, allowed_roles, seen_at, expires_at)
            SeR->>DB: update_a_session_expiry() — UPDATE session còn hạn RETURNING role, tên, email
            SeR-->>SS: AuthenticatedSession | None
        end
        SS-->>MW: AuthenticatedSession | None
    end
    MW->>R: call_next(request) với request.state.auth_session
    R->>MW: check_role(request) — dependency require_roles(...)
    alt auth_session là None
        MW-->>R: raise SessionAccessError(401, login_route)
    else Vai trò không được phép
        MW-->>R: raise SessionAccessError(403)
    end
    R->>H: session_access_error(request, exc)
    H->>H: _path_for(request, exc.login_route)
    alt Yêu cầu HTMX
        H-->>B: 401 hoặc 403 rỗng, HX-Redirect tới trang đăng nhập hoặc HX-Refresh
    else Route khai báo login_route
        H-->>B: 303 → trang đăng nhập
    else Không có login_route
        H->>H: _path_for(request, LOGIN_ROUTES hoặc HOME_ROUTES theo status)
        H-->>B: 401 hoặc 403 error.html với nút Đăng nhập hoặc Về trang chủ
    end
```

Trang 404 storefront đầy đủ dùng identity.facade nạp tên Khách hàng cho header. Phản hồi HTMX chỉ trả nội dung lỗi trong vùng nội dung.
