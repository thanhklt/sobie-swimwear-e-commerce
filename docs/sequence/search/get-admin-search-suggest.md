# GET /portal/search/suggestions

[UC-41](../../../specs/use-cases/search/UC-41-portal-global-search.md) · Gợi ý trên header

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant R as search.routers.portal_search
    participant S as search.services.global_search
    participant F as Facade của từng module
    participant M as Service của module
    participant D as Repository / PostgreSQL
    U->>R: GET /portal/search/suggestions?q=…
    R->>R: Xác thực phiên portal và kiểm tra vai trò
    alt Thiếu phiên hoặc sai quyền
        R-->>U: 303 đăng nhập hoặc 403
    else Từ khóa chuẩn hóa dưới 2 ký tự
        R-->>U: 200 mảnh rỗng, no-store
    else Từ khóa hợp lệ
        R->>S: search(db, role, q, limit=5)
        loop Nhân viên dùng ordering, catalog, identity (khách) hoặc Admin chỉ dùng identity (mọi vai trò)
            S->>F: Tìm theo từ khóa, phạm vi và giới hạn
            F->>M: Gọi service sở hữu dữ liệu
            M->>D: Lấy các dòng đầu và đếm theo cùng điều kiện
            D-->>M: Dòng và tổng
            M-->>F: Kết quả
            F-->>S: Kết quả
        end
        S-->>R: Nhóm có kết quả
        R-->>U: 200 HTML gợi ý hoặc thông báo rỗng, no-store
    end
```

Nếu truy vấn lỗi, toàn bộ yêu cầu thất bại. Header báo lỗi và giữ chức năng Enter.
