# Lỗi quyền truy cập storefront

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Endpoint storefront
    participant Handler as app.error.handlers
    participant Render as Jinja
    Browser->>Route: Gửi yêu cầu HTML
    Route->>Handler: SessionAccessError 403
    Handler->>Handler: Lấy đường dẫn route root của storefront
    Handler->>Render: Trang lỗi 403 với đường dẫn trang chủ
    Handler-->>Browser: 403 HTML có nút Về trang chủ
```

Trang 404 storefront đầy đủ dùng identity.facade nạp tên Khách hàng cho header. Phản hồi HTMX chỉ trả nội dung lỗi trong vùng nội dung.
