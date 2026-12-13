# UC-27 — GET /account/orders/{order_code}/invoice

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_orders
    participant InvService as ordering.services.invoices
    participant InvRepo as ordering.repository.invoices
    participant ErrHandlers as app.error.handlers
    participant DB as PostgreSQL

    Browser->>Router: customer_order_invoice() — GET /account/orders/{order_code}/invoice
    Note over Router: require_roles(Role.CUSTOMER): thiếu phiên chuyển tới /login, sai vai trò 403. _PAGE_DEPENDENCIES chạy trước. OrderCodeParams sai trả trang 404
    Router->>InvService: get_customer_invoice(session_factory, account_key, order_code)
    Note over InvService,DB: session_factory() — chỉ đọc, không mở transaction
    InvService->>InvRepo: read_a_invoice_for_customer(db, account_key, order_code)
    InvRepo->>DB: read_a_invoice_for_customer() — SELECT order_status, invoice FROM order LEFT JOIN invoice
    DB-->>InvRepo: (status, invoice) | None
    InvRepo-->>InvService: row | None
    alt Không có đơn của khách
        InvService-->>Router: None
        Router->>ErrHandlers: render_not_found_page(request, "Không tìm thấy hóa đơn", ...)
        ErrHandlers-->>Browser: 404 trang lỗi
    else Đơn chưa DELIVERED hoặc chưa có hóa đơn
        InvService-->>Router: InvoiceUnavailableError
        Router->>ErrHandlers: render_not_found_page(request, "Đơn chưa có hóa đơn", ...)
        ErrHandlers-->>Browser: 404 trang lỗi
    else Có hóa đơn
        InvService->>InvService: _invoice_view(invoice, order_code)
        InvService-->>Router: invoice dict
        Router-->>Browser: 200 ordering/storefront/orders/invoice.html (no-store, Vary HX-Request)
    end
```
