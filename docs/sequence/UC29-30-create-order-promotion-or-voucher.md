# UC-29 / UC-30 — Tạo khuyến mãi hóa đơn hoặc voucher

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant P as Promotion Repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/promotions/validate
    R->>R: Kiểm tra phiên Nhân viên, Origin và giải mã UTF-8
    R->>S: validate_promotion(db, ORDER hoặc CODE)
    S->>S: Chuẩn hóa trường (kèm home_order_no nếu CODE), mã voucher in hoa và gom lỗi theo từng trường
    opt Là CODE và mã hợp lệ cú pháp
        S->>P: code_promotion_exists(db, code)
        P->>DB: Kiểm tra trùng mã không phân biệt hoa thường
        DB-->>P: Tồn tại / chưa tồn tại
    end
    alt Dữ liệu chưa hợp lệ hoặc trùng mã
        R-->>NV: HTTP 422 JSON errors theo từng trường, không hiện popup
    else Dữ liệu hợp lệ
        R-->>NV: HTTP 200 valid — hiện popup tóm tắt để xác nhận
        alt Nhân viên hủy
            NV->>NV: Giữ nguyên dữ liệu form, không ghi database
        else Nhân viên xác nhận
            NV->>R: POST /admin/promotions/create
            R->>S: create_promotion(db, ORDER hoặc CODE)
            S->>P: acquire_promotion_lock(db) trong transaction
            S->>S: Kiểm tra lại dữ liệu và tham chiếu
            S->>P: create_promotion(db, data)
            P->>DB: INSERT promotion + bảng con; unique index bảo vệ mã voucher
            opt Loại CODE
                S->>S: catalog.invalidate_home_vouchers() sau commit
            end
            DB-->>R: KM-xxxx
            R-->>NV: HTTP 303 /admin/promotions
        end
    end
```
