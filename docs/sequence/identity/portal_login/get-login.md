# GET /portal/identity/login

UC-02 · Hiển thị đăng nhập portal.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_login
    participant RAu as identity.routers._auth
    B->>R: portal_login() — GET /portal/identity/login
    alt Đã có phiên portal
        R-->>B: 303 → /portal
    else Chưa đăng nhập
        R->>RAu: _login_page(request, options)
        RAu-->>B: 200 identity/portal/login/page.html
    end
```
