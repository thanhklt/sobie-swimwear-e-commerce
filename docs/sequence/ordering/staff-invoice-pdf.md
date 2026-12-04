# Xuất PDF hóa đơn nhân viên

`GET /api/v1/ordering/staff/orders/{code}/invoice.pdf`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant PDF as ordering.invoice_pdf
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /orders/{code}/invoice.pdf
    R->>R: EMPLOYEE
    R->>S: get_staff_invoice(code)
    S->>P: get_invoice_by_order_code
    P->>DB: SELECT invoice + order
    alt Không có hóa đơn
        DB-->>P: empty
        R-->>NV: 404
    else Có hóa đơn
        DB-->>P: snapshot
        P-->>S: invoice
        S-->>R: dữ liệu chỉ đọc từ snapshot
        R->>PDF: build_invoice_pdf(invoice)
        PDF-->>R: bytes PDF A4
        R-->>NV: application/pdf attachment HD-….pdf
    end
```
