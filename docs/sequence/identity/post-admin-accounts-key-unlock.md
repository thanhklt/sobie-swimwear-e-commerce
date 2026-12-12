# POST /portal/identity/accounts/{account_key}/unlock

UC-08 · Mở khóa tài khoản.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_accounts
    participant Service as identity.services.admin
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: POST /portal/identity/accounts/{account_key}/unlock — Gửi Origin, confirm và ngữ cảnh nguồn (accounts: group/q/page/role_filter/status/sort hoặc customers: status/q/page) nếu có
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Route: Kiểm tra phiên Admin hoặc Nhân viên
    alt Hủy xác nhận
        Route-->>Browser: 303 về danh sách nguồn với bộ lọc, q, page hoặc trang chi tiết đã gửi form
    else Xác nhận mở khóa
        Route->>Service: Mở khóa tài khoản
        Service->>Data: Trong transaction, kiểm tra phiên và vai trò hiện tại, khóa dòng tài khoản đích
        break Nhân viên thao tác trên tài khoản nội bộ hoặc không tìm thấy tài khoản
            Service-->>Route: Từ chối, giữ nguyên trạng thái và phiên
            Route-->>Browser: 403
        end
        Service->>Data: Ghi ACTIVE, không khôi phục các phiên cũ đã kết thúc
        Service-->>Route: Kết quả xử lý
        Route-->>Browser: 303 về trang xuất phát với lock=unlocked, giữ bộ lọc và selected cho màn danh sách–chi tiết
        opt Mở khóa thành công từ danh sách Khách hàng
            Browser->>Route: GET danh sách với q, status, page, selected và lock=unlocked
            Note over Browser,Route: GET chọn đúng hồ sơ trong danh sách hoặc chuyển tới hồ sơ nếu khách đã rời trang kết quả
        end
    end
```
