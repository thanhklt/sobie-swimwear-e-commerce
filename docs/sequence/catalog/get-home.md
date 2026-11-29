# GET /

Accept chứa text/html gọi catalog đọc dữ liệu thật từ PostgreSQL theo sequence C01; request khác giữ JSON API. Không dùng dữ liệu home_sample hoặc giả định ảnh ngoài luôn tải được.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Main as main.root
    participant Router as catalog.router
    participant Service as catalog.service
    participant Repository as catalog.repository
    participant DB as PostgreSQL catalog
    participant Render as Jinja
    Browser->>Main: GET /
    alt Accept chứa text/html
        Main->>Router: storefront_home(request)
        Router->>Service: home()
        Service->>Repository: Đọc taxonomy và sản phẩm ACTIVE
        Repository->>DB: SELECT parameterized
        DB-->>Repository: Dữ liệu catalog
        Repository-->>Service: Dữ liệu
        Service-->>Router: Context
        Router->>Render: catalog/home.html + context + request
        Render-->>Router: HTML
        Router-->>Main: HTML hoặc lỗi DB 503
        Main-->>Browser: Response; Vary Accept, HX-Request
    else Accept khác
        Main-->>Browser: 200 JSON; Vary Accept
    end
```
