# UC-31 — Tính thử mức giảm đơn hàng trên Portal Nhân viên

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant P as Promotion Repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/promotions/quote-preview (subtotal, voucher_code)
    R->>R: Kiểm tra phiên Nhân viên, Origin và giải mã UTF-8
    R->>S: quote_preview_for_employee(db, form)
    S->>S: Kiểm tra QuotePreviewInput (subtotal >= 0, chuẩn hóa voucher_code)
    alt Tạm tính hoặc định dạng đầu vào không hợp lệ
        S-->>R: ValueError
        R-->>NV: HTTP 422 JSON error
    else Đầu vào hợp lệ
        S->>S: quote_order_discount(db, subtotal, voucher_code)
        S->>P: find_eligible_order_promotions(db, subtotal, now)
        P->>DB: Đọc khuyến mãi hóa đơn đang hiệu lực, còn lượt, đạt ngưỡng
        DB-->>P: Danh sách khuyến mãi hóa đơn đủ điều kiện
        opt Có nhập mã voucher khác rỗng
            S->>P: find_code_promotion(db, normalized_voucher)
            P->>DB: Đọc voucher theo lower(code)
            DB-->>P: Bản ghi voucher hoặc None
        end
        S->>S: Chọn mức giảm lớn hơn (bằng nhau ưu tiên Voucher), không trừ lượt
        S-->>R: Kết quả DiscountQuote + cờ voucher_error
        R-->>NV: HTTP 200 JSON (subtotal, selected_discount, selected_source, notice, voucher_error)
    end
```
