# POST /portal/identity/accounts/{account_key}/lock

UC-08 · Khóa tài khoản.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_accounts
    participant Service as identity.services.admin
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: POST /portal/identity/accounts/{account_key}/lock — Gửi Origin, confirm và ngữ cảnh nguồn (accounts: group/q/page/role_filter/status/sort hoặc customers: status/q/page) nếu có
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Route: Kiểm tra phiên và vai trò
    alt Hủy xác nhận
        Route-->>Browser: 303 về đúng danh sách nguồn (accounts hoặc customers với selected) hoặc trang chi tiết đã gửi form
    else Xác nhận khóa
        Route->>Service: Khóa tài khoản trong phạm vi được phép
        Service->>Data: Kiểm tra quyền và bảo toàn Admin Hoạt động cuối cùng
        Service->>Data: Ghi LOCKED và xóa mọi phiên trong cùng transaction
        Service-->>Route: Kết quả xử lý
        Route-->>Browser: 303 về trang xuất phát (kèm lock=locked, giữ bộ lọc và selected cho màn danh sách–chi tiết) hoặc đăng nhập lại khi tự khóa, 400 nếu vướng ràng buộc Admin, 403 nếu ngoài phạm vi
        opt Khóa thành công từ danh sách Khách hàng
            Browser->>Route: GET danh sách với q, status, page, selected và lock=locked
            Note over Browser,Route: GET chọn đúng hồ sơ trong danh sách hoặc chuyển tới hồ sơ nếu khách đã rời trang kết quả
        end
    end
```
