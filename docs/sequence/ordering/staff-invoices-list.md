# Danh sách hóa đơn nhân viên

`GET /api/v1/ordering/staff/orders?view=invoices`

UC-27 alternative 1a + UI quản lý hóa đơn (split pane). Cache: `Cache-Control: no-store`.

Query: `view=invoices`, `q`, `payment` (optional, backend), `preset`, `date_from`/`date_to`, `amount_preset`, `amount_from`/`amount_to`, `sort`, `page`, `selected`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET ?view=invoices&q&preset&amount_preset&sort&page&selected
    R->>R: EMPLOYEE; validate StaffInvoicesQuery
    alt Khoảng tùy chỉnh không hợp lệ
        R-->>NV: Giữ form, báo lỗi; không áp filter lỗi
    else Hợp lệ
        R->>S: list_staff_invoices(... sort, selected)
        S->>S: Bounds HCM; amount từ snapshot; sort trước phân trang
        S->>P: count_staff_invoices + list_staff_invoices
        P->>DB: JOIN invoice × order × payment; OR tìm; AND lọc; ORDER BY sort
        Note over P,DB: page_size = 5
        DB-->>P: Trang kết quả
        P-->>S: Dòng hóa đơn
        alt Có selected trên trang hoặc chọn dòng đầu
            S->>P: get_invoice_by_order_code
            P-->>S: Snapshot chi tiết
        end
        alt HX-Request
            R-->>NV: Fragment list+detail no-store
        else Full page
            R-->>NV: HTML quản lý hóa đơn no-store
        end
    end
```
