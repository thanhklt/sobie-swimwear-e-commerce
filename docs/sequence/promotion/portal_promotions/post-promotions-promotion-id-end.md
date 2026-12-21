# UC-28 / UC-29 / UC-30 — Kết thúc / Ngừng chương trình

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as promotion.routers.portal_promotions
    participant M as promotion.services.management
    participant PR as promotion.repository.promotions
    participant CCa as catalog.cache
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: promotion_end() — POST /portal/promotion/promotions/{promotion_id}/end
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 Yêu cầu không hợp lệ
    end
    R->>R: _safe_return_url(form.return_to_value())
    R->>M: management.end_promotion(session_factory, promotion_id)
    rect rgb(240, 245, 250)
        Note over M,DB: transaction(db)
        M->>PR: update_a_promotion_to_disabled(db, promotion_id)
        PR->>DB: update_a_promotion_to_disabled() — UPDATE promotion ENABLED thành DISABLED RETURNING promotion_type
    end
    alt Loại PRODUCT
        M->>CCa: invalidate(PRODUCTS)
        Note over M,CCa: Qua catalog.facade.invalidate_product_list(), facade gọi thẳng catalog.cache
        CCa->>Redis: invalidate() — DEL PRODUCTS
    else Loại CODE
        M->>CCa: invalidate(HOME_VOUCHERS)
        Note over M,CCa: Qua catalog.facade.invalidate_home_vouchers(), facade gọi thẳng catalog.cache
        CCa->>Redis: invalidate() — DEL HOME_VOUCHERS
    end
    alt Không có chương trình đang bật
        R-->>B: 303 → return_to?error=Khuyến mãi không tồn tại hoặc đã kết thúc
    else Thành công
        R-->>B: 303 → return_to
    end
```
