# Xuất PDF hóa đơn nhân viên

`GET /portal/ordering/orders/{order_code}/invoice.pdf`

UC-27 xuất PDF. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.invoices
    participant InvRepo as ordering.repository.invoices
    participant Repo as ordering.repository.orders
    participant PDF as ordering.presenters.invoice_pdf
    participant DB as PostgreSQL
    participant FS as static/fonts

    Browser->>Router: employee_invoice_pdf() — GET /portal/ordering/orders/{order_code}/invoice.pdf
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. OrderCodeParams sai trả trang 404
    Router->>Service: get_staff_invoice_by_order(session_factory, order_code)
    rect rgb(235, 245, 255)
        Note over Service,DB: session_factory() + transaction(db)
        Service->>InvRepo: read_a_invoice_by_order_code(db, code)
        InvRepo->>DB: read_a_invoice_by_order_code() — SELECT invoice JOIN order WHERE order_code
        DB-->>InvRepo: row
        InvRepo-->>Service: dict | None
        opt Không có hóa đơn
            Service->>Repo: read_a_order_status_by_code(db, code)
            Repo->>DB: read_a_order_status_by_code() — SELECT order_status
            DB-->>Repo: status | None
            Repo-->>Service: str | None
            Service-->>Router: LookupError (không có đơn hoặc đơn chưa có hóa đơn)
            Router-->>Browser: 404 "Không tìm thấy hóa đơn."
        end
        Service->>Service: _normalize_invoice_snapshot(invoice_snapshot_json)
    end
    Service-->>Router: dict hóa đơn
    Router->>PDF: build_invoice_pdf(invoice)
    PDF->>FS: build_invoice_pdf() — add_font DejaVuSans.ttf, DejaVuSans-Bold.ttf
    FS-->>PDF: font
    PDF->>PDF: _draw_table_header(pdf, widths), vẽ dòng, ngắt trang
    alt Thiếu font hoặc lỗi vẽ
        PDF-->>Router: RuntimeError, OSError, ValueError, KeyError, TypeError
        Router-->>Browser: 500 "Không xuất được PDF hóa đơn."
    else Thành công
        PDF-->>Router: bytes
        Router-->>Browser: 200 application/pdf, Content-Disposition attachment {invoice_id}.pdf, no-store
    end
```
