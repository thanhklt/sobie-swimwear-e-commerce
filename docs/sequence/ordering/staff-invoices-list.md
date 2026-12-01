# Danh sách hóa đơn nhân viên

`GET /api/v1/ordering/staff/orders?view=invoices`

UC-27 alternative 1a; AC-3, AC-6–AC-10. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET ?view=invoices&q&payment&preset&amount_preset&page
    R->>R: EMPLOYEE; validate StaffInvoicesQuery
    Note over R: custom UI 2 tang; clear khi roi Tuy chinh
    alt Khoang tuy chinh khong hop le
        R-->>NV: Giu form, bao loi; khong goi list voi filter loi
    else Hop le
        R->>S: list_staff_invoices(...)
        S->>S: Bounds HCM; amount tu snapshot; bo qua leftover non-custom
        S->>P: count_staff_invoices + list_staff_invoices
        P->>DB: JOIN invoice x order x payment; OR tim; AND loc
        Note over P,DB: Tong loc = snapshot total_payment hoac total_price
        DB-->>P: Trang 20, issued_at DESC
        P-->>S: Dong hoa don kem payment_name
        S-->>R: Nhan HCM, VND, PTTT, today_hcm
        alt HX-Request
            R-->>NV: Fragment results + OOB count
        else Full page
            R-->>NV: HTML list no-store hoac empty message
        end
    end
```
