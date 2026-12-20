# UC-28 / UC-29 / UC-30 — POST /api/v1/portal/promotion/campaigns/validate

Kiểm tra form tạo chiến dịch khuyến mãi trước popup xác nhận (`campaign_validate`); không ghi DB, không khóa advisory. Form `CampaignForm` gồm `campaign_name`, `campaign_description`, `budget_amount` (VND nguyên dương > 0) và `[start_date, end_date]` theo ngày `Asia/Ho_Chi_Minh`. Cache: `Cache-Control: no-store`, `Vary: HX-Request`, `Referrer-Policy: strict-origin`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt (Nhân viên)
    participant R as promotion.routers.api_portal_campaigns
    participant CS as promotion.services.campaigns
    participant C as promotion.services._common
    B->>R: campaign_validate() — POST /api/v1/portal/promotion/campaigns/validate
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 JSON PromotionFieldErrors _form
    end
    R->>CS: validate_campaign(session_factory, body.service_form())
    CS->>CS: _normalise_campaign_form(form) — kiểm tra tên, mô tả, hạn mức VND > 0 và ngày hiệu lực
    CS->>C: _as_utc(start_date) và _as_utc(end_date, next_day=True)
    CS->>CS: schemas.CampaignCreate(...)
    alt Có lỗi dữ liệu trường
        CS-->>R: raise PromotionValidationErrors hoặc PromotionValidationError
        R-->>B: 422 JSON PromotionFieldErrors, no-store
    else Hợp lệ
        CS-->>R: data đã chuẩn hóa
        R-->>B: 200 JSON CampaignValidation(valid=True), no-store
    end
```
