# GET /

Trang chủ catalog render dữ liệu demo từ `catalog/home_sample.py`. Bốn thẻ bán chạy theo thứ tự của seed demo. Trình duyệt tải ảnh danh mục và sản phẩm từ R2.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Main as main.root
    participant Router as catalog.router
    participant Service as catalog.service
    participant Sample as catalog.home_sample
    participant Render as Jinja
    participant R2 as Cloudflare R2
    Browser->>Main: GET /
    alt Accept chứa text/html
        Main->>Router: storefront_home(request)
        Router->>Service: get_home_page()
        Service->>Sample: Đọc dữ liệu mẫu
        Sample-->>Service: HomePage
        Service-->>Router: HomePage
        Router->>Render: catalog/home.html + HomePage + request
        Render-->>Router: HTML (khu vực tài khoản dựa trên phiên middleware đã xác thực)
        Router-->>Main: HTML (private, no-cache; Vary: Accept)
        Main-->>Browser: 200 HTML
        Browser->>R2: GET ảnh danh mục và ảnh sản phẩm
        R2-->>Browser: 200 ảnh
    else Accept khác
        Main-->>Browser: 200 JSON (Vary: Accept)
    end
```
