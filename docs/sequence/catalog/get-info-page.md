# C05 — GET /api/v1/catalog/pages/{slug}

Trả HTML với `Cache-Control: private, no-cache`. Nội dung cố định trong `CatalogService`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant Route as catalog.router
    participant Service as CatalogService
    Client->>Route: GET /api/v1/catalog/pages/{slug}
    break Slug ngoài about, policies, faq
        Route-->>Client: HTML 404
    end
    Route->>Service: get_info_page(slug)
    Service-->>Route: Tiêu đề và nội dung
    Route-->>Client: HTML 200, info_page.html
```
