# UC-30 — POST /portal/promotion/promotions/{promotion_id}/home-order

Biểu mẫu `home_order_no` nhận số nguyên dương hoặc chuỗi trống để gỡ thứ tự.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as promotion.routers.portal_promotions
    participant HV as promotion.services.home_vouchers
    participant C as promotion.services._common
    participant PR as promotion.repository.promotions
    participant CCa as catalog.cache
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: promotion_home_order() — POST /portal/promotion/promotions/{promotion_id}/home-order
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 Yêu cầu không hợp lệ
    end
    R->>R: _safe_return_url(form.return_to[0]) nếu có
    R->>HV: set_voucher_home_order(session_factory, promotion_id, form.home_order_no_value())
    HV->>C: _home_order_no(value)
    opt Không phải số nguyên dương hoặc rỗng
        C-->>R: raise PromotionValidationError(home_order_no)
    end
    rect rgb(240, 245, 250)
        Note over HV,DB: transaction(db)
        HV->>PR: create_a_promotion_lock(db)
        PR->>DB: create_a_promotion_lock() — SELECT pg_advisory_xact_lock(64213, 1)
        HV->>PR: update_a_promotion_home_order_no(db, promotion_id, home_order_no)
        PR->>DB: update_a_promotion_home_order_no() — UPDATE promotion CODE RETURNING promotion_id
        opt Không tìm thấy voucher
            HV-->>R: raise PromotionValidationError(home_order_no)
        end
    end
    HV->>CCa: invalidate(HOME_VOUCHERS)
    Note over HV,CCa: Qua catalog.facade.invalidate_home_vouchers(), facade gọi thẳng catalog.cache
    CCa->>Redis: invalidate() — DEL HOME_VOUCHERS
    alt KeyError hoặc PromotionValidationError
        R-->>B: 303 → return_to?error hoặc /portal/promotion/promotions?error, kind=CODE
    else Thành công
        R-->>B: 303 → return_to?notice hoặc ?kind=CODE
    end
```
