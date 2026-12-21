# UC-30 — POST /portal/promotion/promotions/home-order (Sắp xếp hàng loạt thứ tự Voucher trên trang chủ)

Biểu mẫu gửi home_order_version nhận khi tải hộp thoại cùng danh sách `promotion_id` theo thứ tự từ trên xuống (`1..N`). Các voucher `CODE` không nằm trong danh sách được gỡ thứ tự (`NULL`).

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as promotion.routers.portal_promotions
    participant HV as promotion.services.home_vouchers
    participant PR as promotion.repository.promotions
    participant CCa as catalog.cache
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: promotion_home_order_batch() — POST /portal/promotion/promotions/home-order
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 Yêu cầu không hợp lệ
    end
    R->>R: _safe_return_url(form.return_to[0]) hoặc ?kind=CODE
    R->>HV: reorder_home_vouchers(session_factory, form.promotion_id, form.expected_version())
    HV->>HV: schemas.HomeVoucherOrderBatch(promotion_ids) và kiểm định dạng KM-xxxx
    rect rgb(240, 245, 250)
        Note over HV,DB: transaction(db)
        HV->>PR: create_a_promotion_lock(db)
        PR->>DB: create_a_promotion_lock() — SELECT pg_advisory_xact_lock(64213, 1)
        HV->>PR: read_promotion_home_orders(db)
        PR->>DB: read_promotion_home_orders() — SELECT voucher có home_order_no
        HV->>HV: _home_order_version(current_orders)
        opt Phiên bản khác expected_version
            HV-->>R: raise PromotionValidationError(home_order_version)
        end
        HV->>PR: update_promotions_home_order_no(db, promotion_ids)
        PR->>DB: update_promotions_home_order_no() — SELECT kiểm tồn tại, UPDATE gỡ thứ tự, UPDATE 1..N
        opt Có mã không phải voucher tồn tại
            HV-->>R: raise PromotionValidationError(home_order_no)
        end
    end
    HV->>CCa: invalidate(HOME_VOUCHERS)
    Note over HV,CCa: Qua catalog.facade.invalidate_home_vouchers(), facade gọi thẳng catalog.cache
    CCa->>Redis: invalidate() — DEL HOME_VOUCHERS
    alt PromotionValidationError
        R-->>B: 303 → return_to?error
    else Thành công
        R-->>B: 303 → return_to?notice=Đã lưu thứ tự hiển thị
    end
```
