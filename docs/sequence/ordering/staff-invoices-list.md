# Danh sách hóa đơn nhân viên

`GET /portal/ordering/invoices`

UC-27 alternative 1a + UI quản lý hóa đơn (main–sub form: bộ lọc trên, danh sách trái, chi tiết phải). Cache: `Cache-Control: no-store`.

Query: `q`, `payment` (Tất cả, COD, Chuyển khoản QR), `preset`, `date_from`/`date_to`, `amount_preset`, `amount_from`/`amount_to`, `sort`, `page`, `selected` (mã đơn hoặc mã hóa đơn).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_invoices
    participant S as ordering.services.invoices
    participant P as ordering.repository.invoices
    participant DB as PostgreSQL
    NV->>R: GET /portal/ordering/invoices với bộ lọc, sort, page, selected
    R->>R: EMPLOYEE; validate StaffInvoicesQuery
    alt Khoảng tùy chỉnh không hợp lệ
        R->>S: empty_staff_invoices_page(filters đã nhập)
        R-->>NV: Giữ form, báo lỗi; không truy vấn DB
    else Hợp lệ
        R->>S: list_staff_invoices(... sort, page, selected)
        S->>S: Bounds HCM; amount từ snapshot; sort trước phân trang
        opt Liên kết trực tiếp có selected và bỏ trống page
            S->>P: read_a_staff_invoice_position(selected, cùng bộ lọc + sort)
            P->>DB: ROW_NUMBER() OVER (ORDER BY sort) WHERE order_code = selected OR invoice_id = selected
            DB-->>P: order_code + vị trí (hoặc không có)
            opt Không có trong bộ lọc hiện tại
                S->>P: read_a_staff_invoice_position(selected, không lọc, cùng sort)
                opt Có hóa đơn
                    S->>S: Bỏ q / thời gian / tổng tiền / payment, giữ sort; filters_cleared = true
                end
            end
            opt Tìm thấy
                S->>S: page = ceil(vị trí / page_size)
            end
        end
        S->>P: read_a_staff_invoice_count
        S->>S: Kẹp page vào [1, page_count]
        S->>P: read_staff_invoices
        P->>DB: JOIN invoice × order × payment; OR tìm; AND lọc; ORDER BY sort
        Note over P,DB: page_size = 20
        DB-->>P: Trang kết quả
        P-->>S: Dòng hóa đơn
        S->>S: Giữ lựa chọn nếu có trong kết quả, nếu không chọn dòng đầu
        alt Trang rỗng hoặc liên kết trực tiếp không tìm thấy hóa đơn
            S->>S: Khung chi tiết để trống
        else Có dòng được chọn
            S->>P: read_a_invoice_by_order_code(mã đơn của dòng được chọn)
            P-->>S: Snapshot chi tiết
            S->>S: Chuẩn hóa tiền dòng, nhóm đơn giá, liên hệ, trạng thái thanh toán và ảnh
        end
        Note over S: Chỉ đọc snapshot (UC-27): image_url lấy từ snapshot, không tra ảnh catalog hiện tại
        Note over NV,R: Dòng không có image_url hiện placeholder 40×40; ảnh tải lỗi được JS thay bằng placeholder; ảnh ẩn khi in
        Note over NV,R: Link từ chi tiết đơn dùng selected và bỏ page. Form lọc dùng page=1. Nút Đặt lại về /portal/ordering/invoices.
        alt HX-Request
            R-->>NV: Fragment list+detail no-store
        else Full page
            R-->>NV: HTML quản lý hóa đơn no-store
        end
        Note over NV: JS chỉ chỉnh scrollTop của vùng danh sách để dòng đang chọn hiện đủ (không cuộn cả trang)
    end
```
