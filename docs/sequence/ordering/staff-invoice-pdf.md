# Xuất PDF hóa đơn nhân viên

`GET /portal/ordering/orders/{order_code}/invoice.pdf`

UC-27 xuất PDF. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.invoices
    participant PDF as ordering.presenters.invoice_pdf
    NV->>R: GET /portal/ordering/orders/{order_code}/invoice.pdf
    R->>R: EMPLOYEE; validate OrderCodeParams
    R->>S: get_staff_invoice_by_order(session_factory, code)
    alt Không có hóa đơn
        S-->>R: LookupError
        R-->>NV: 404 HTML
    else Có snapshot
        S-->>R: invoice dict
        R->>PDF: build_invoice_pdf(invoice)
        PDF->>PDF: Đo chiều cao dòng trước khi vẽ; chuyển trang và lặp tiêu đề nếu cần
        PDF-->>R: bytes
        R-->>NV: application/pdf attachment
    end
```
