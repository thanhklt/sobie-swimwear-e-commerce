# Danh sách hóa đơn nhân viên

`GET /admin/invoices`

UC-27 alternative 1a + UI quản lý hóa đơn (main–sub form: bộ lọc trên, danh sách trái, chi tiết phải). Cache: `Cache-Control: no-store`.

Query: `q`, `payment` (optional, backend), `preset`, `date_from`/`date_to`, `amount_preset`, `amount_from`/`amount_to`, `sort`, `page`, `selected` (mã đơn hoặc mã hóa đơn).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.invoice_router
    participant S as ordering.staff_portal_service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /admin/invoices?q&preset&amount_preset&sort&page&selected
    R->>R: EMPLOYEE; validate StaffInvoicesQuery
    alt Khoảng tùy chỉnh không hợp lệ
        R->>S: empty_staff_invoices_page(filters đã nhập)
        R-->>NV: Giữ form, báo lỗi; không truy vấn DB
    else Hợp lệ
        R->>S: list_staff_invoices(... sort, page, selected)
        S->>S: Bounds HCM; amount từ snapshot; sort trước phân trang
        opt Có selected
            S->>P: locate_staff_invoice(selected, cùng bộ lọc + sort)
            P->>DB: ROW_NUMBER() OVER (ORDER BY sort) WHERE order_code = selected OR invoice_id = selected
            DB-->>P: order_code + vị trí (hoặc không có)
            opt Không có trong bộ lọc hiện tại
                S->>P: locate_staff_invoice(selected, không lọc, cùng sort)
                opt Có hóa đơn và không truyền page (mở từ link)
                    S->>S: Bỏ q / thời gian / tổng tiền / payment, giữ sort; filters_cleared = true
                end
            end
            opt Tìm thấy và không truyền page
                S->>S: page = ceil(vị trí / page_size)
            end
        end
        S->>P: count_staff_invoices
        S->>S: Kẹp page vào [1, page_count]
        S->>P: list_staff_invoices
        P->>DB: JOIN invoice × order × payment; OR tìm; AND lọc; ORDER BY sort
        Note over P,DB: page_size = 20
        DB-->>P: Trang kết quả
        P-->>S: Dòng hóa đơn
        alt Có selected
            S->>P: get_invoice_by_order_code(selected)
            alt Có hóa đơn
                P-->>S: Snapshot chi tiết
            else Không có hóa đơn
                S->>S: selected_missing = selected; không chọn dòng, panel chi tiết để trống
            end
        else Không có selected
            S->>P: get_invoice_by_order_code(dòng đầu trang)
            P-->>S: Snapshot chi tiết
        end
        S->>S: Chuẩn hóa snapshot + line_total / payment_status / image_url
        opt Dòng snapshot chưa có image_url (snapshot cũ)
            S->>P: list_order_details
            S->>S: Ghép ảnh catalog theo variant_id; snapshot không có variant_id thì theo tên + size; không ghép theo thứ tự dòng
        end
        Note over NV,R: Link mã hóa đơn ở popup / trang chi tiết đơn trỏ tới /admin/invoices?selected={invoice_id hoặc order_code} (không kèm page). Form lọc luôn gửi page=1.
        alt HX-Request
            R-->>NV: Fragment list+detail no-store
        else Full page
            R-->>NV: HTML quản lý hóa đơn no-store
        end
        Note over NV: JS chỉ chỉnh scrollTop của vùng danh sách để dòng đang chọn hiện đủ (không cuộn cả trang)
    end
```
