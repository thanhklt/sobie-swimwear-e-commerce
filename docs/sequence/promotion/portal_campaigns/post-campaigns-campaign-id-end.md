# UC-28 / UC-29 / UC-30 — POST /portal/promotion/campaigns/{campaign_id}/end

Ngừng toàn bộ một chiến dịch khuyến mãi trước hạn (`campaign_end`). Trong cùng một transaction, cập nhật `campaign_status = 'DISABLED'` và tắt đồng thời mọi chương trình khuyến mãi con (`PRODUCT`, `ORDER`, `CODE`) đang `ENABLED` thuộc chiến dịch đó, sau đó xóa cache Redis tương ứng.

```mermaid
sequenceDiagram
    actor B as Trình duyệt (Nhân viên)
    participant R as promotion.routers.portal_campaigns
    participant CS as promotion.services.campaigns
    participant CR as promotion.repository.campaigns
    participant CCa as catalog.cache
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: campaign_end() — POST /portal/promotion/campaigns/{campaign_id}/end
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 Yêu cầu không hợp lệ
    end
    R->>R: _safe_return_url(form.return_to_value())
    R->>CS: end_campaign(session_factory, campaign_id)
    rect rgb(240, 245, 250)
        Note over CS,DB: transaction(db)
        CS->>CR: update_a_campaign_to_disabled(db, campaign_id)
        CR->>DB: update_a_campaign_to_disabled() — UPDATE campaign ENABLED → DISABLED RETURNING campaign_key
        opt Chiến dịch đang mở
            CR->>DB: update_a_campaign_to_disabled() — UPDATE promotion ENABLED → DISABLED thuộc chiến dịch RETURNING promotion_type
        end
    end
    alt Chiến dịch không tồn tại hoặc đã kết thúc
        CS-->>R: False
        R-->>B: 303 → return_to?error=Chiến dịch không tồn tại hoặc đã kết thúc
    else Đã ngừng chiến dịch
        opt Tập promotion_type bị tắt có PRODUCT
            CS->>CCa: invalidate(PRODUCTS)
            Note over CS,CCa: Qua catalog.facade.invalidate_product_list()
            CCa->>Redis: invalidate() — DEL catalog:products
        end
        opt Tập promotion_type bị tắt có CODE
            CS->>CCa: invalidate(HOME_VOUCHERS)
            Note over CS,CCa: Qua catalog.facade.invalidate_home_vouchers()
            CCa->>Redis: invalidate() — DEL catalog:home_vouchers
        end
        CS-->>R: True
        R-->>B: 303 → return_to?notice=Đã ngừng chiến dịch ...
    end
```
