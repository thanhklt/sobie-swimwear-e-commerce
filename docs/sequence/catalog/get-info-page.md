# C05 — GET /api/v1/about, /api/v1/policy, /api/v1/faq

Nội dung nằm trong template Jinja. Trang đầy đủ và mảnh HTML đều có `Cache-Control: private, no-cache` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Router as FastAPI router
    participant Route as Catalog route
    participant Service as CatalogService
    participant Error as Handler 404
    participant Template as Jinja
    Client->>Router: GET URL trang thông tin
    alt Khớp /api/v1/about, /api/v1/policy hoặc /api/v1/faq
        Router->>Route: Gọi endpoint theo URL
        Route->>Service: get_info_page(slug)
        Service-->>Route: Tiêu đề và tên template
        alt HX-Request là true
            Route->>Template: Render catalog/info/_fragment.html
            Template-->>Route: Mảnh HTML
            Route-->>Client: 200, mảnh HTML
            Client->>Client: Thay nội dung #main-content và cập nhật URL
        else Truy cập trực tiếp
            Route->>Template: Render catalog/info_page.html
            Template-->>Route: Trang HTML đầy đủ
            Route-->>Client: 200, trang HTML đầy đủ
        end
    else Không khớp route
        Router->>Error: HTTPException 404
        alt HX-Request là true
            Error->>Template: Render _storefront/not_found_fragment.html
            Template-->>Error: Mảnh HTML
            Error-->>Client: 404, mảnh HTML
            Client->>Client: htmx:beforeSwap cho phép chèn mảnh vào #main-content
        else Accept có text/html
            Error->>Template: Render storefront_not_found.html
            Template-->>Error: Trang HTML đầy đủ
            Error-->>Client: 404, trang HTML đầy đủ
        else Request API
            Error-->>Client: 404, JSON Not Found
        end
    end
```
