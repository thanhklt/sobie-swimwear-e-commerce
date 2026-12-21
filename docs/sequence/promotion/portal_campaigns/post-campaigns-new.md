# UC-28 / UC-29 / UC-30 — POST /portal/promotion/campaigns/new

Tạo chiến dịch khuyến mãi mới sau khi Nhân viên xác nhận popup (`campaign_create`). Mọi kiểm tra dữ liệu, khóa advisory `create_a_promotion_lock` và cấp mã `CD-xxxx` chạy trong một transaction; chiến dịch đã tạo không sửa được thời gian và hạn mức ngân sách. Trả JSON `CampaignRedirect` khi `Accept: application/json`, ngược lại `303` về `/portal/promotion/promotions?campaign=CD-xxxx&notice=...`. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt (Nhân viên)
    participant R as promotion.routers.portal_campaigns
    participant CS as promotion.services.campaigns
    participant C as promotion.services._common
    participant PR as promotion.repository.promotions
    participant CR as promotion.repository.campaigns
    participant DB as PostgreSQL
    B->>R: campaign_create() — POST /portal/promotion/campaigns/new
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 Yêu cầu không hợp lệ
    end
    R->>CS: create_campaign(session_factory, body.service_form())
    CS->>CS: _normalise_campaign_form(form) và schemas.CampaignCreate(...)
    CS->>C: _as_utc(start_date) và _as_utc(end_date, next_day=True)
    alt Dữ liệu không hợp lệ
        CS-->>R: raise PromotionValidationErrors hoặc PromotionValidationError
        R-->>B: 422 JSON PromotionFieldErrors hoặc 303 → /portal/promotion/promotions?error=...
    else Hợp lệ
        rect rgb(240, 245, 250)
            Note over CS,DB: transaction(db)
            CS->>PR: create_a_promotion_lock(db)
            PR->>DB: create_a_promotion_lock() — SELECT pg_advisory_xact_lock(64213, 1)
            CS->>CR: create_a_campaign(db, data)
            CR->>CR: _next_campaign_id(db)
            CR->>DB: _next_campaign_id() — SELECT max(campaign_id) cộng 1 → CD-xxxx
            CR->>DB: create_a_campaign() — INSERT promotion.campaign (flush)
        end
        CS->>CS: campaign_display_status(created)
        CS-->>R: created (campaign_id, ...)
        alt Accept application/json
            R-->>B: 200 JSON CampaignRedirect, no-store
        else Form chuẩn
            R-->>B: 303 → /portal/promotion/promotions?campaign=CD-xxxx&notice=...
        end
    end
```
