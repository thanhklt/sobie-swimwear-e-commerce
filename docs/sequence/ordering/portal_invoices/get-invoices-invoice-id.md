# UC-27 — GET /portal/ordering/invoices/{invoice_id}

Link cũ tới một hóa đơn; chuyển sang giao diện quản lý hóa đơn và chọn sẵn hóa đơn đó.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_invoices
    participant Service as ordering.services.invoices
    participant InvRepo as ordering.repository.invoices
    participant DB as PostgreSQL

    Browser->>Router: staff_invoice_detail() — GET /portal/ordering/invoices/{invoice_id}
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. StaffInvoiceParams sai trả trang 404 (register_validation_page)
    Router->>Service: get_staff_invoice_by_id(session_factory, invoice_id)
    Note over Service,DB: session_factory() không mở transaction
    Service->>InvRepo: read_a_invoice_by_id(db, invoice_id.upper())
    InvRepo->>DB: read_a_invoice_by_id() — SELECT invoice, order_code JOIN order WHERE invoice_id
    DB-->>InvRepo: row
    InvRepo-->>Service: (Invoice, order_code) | None
    opt Có hóa đơn
        Service->>Service: _invoice_view(invoice, order_code)
    end
    Service-->>Router: dict | None
    alt None
        Router-->>Browser: 404 render_not_found_page "Không tìm thấy hóa đơn"
    else Có hóa đơn
        Router-->>Browser: 303 → /portal/ordering/invoices?selected={INVOICE_ID}, no-store
    end
```
