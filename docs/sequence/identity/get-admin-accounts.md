# GET /portal/identity/accounts

UC-07 và UC-08 · Danh sách, tìm kiếm và điểm vào khóa/mở khóa cho Admin.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_accounts
    participant Service as identity.services.admin
    participant Repository as identity.repository.accounts
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/accounts — Mở danh sách với q, role_filter, status, sort, page và selected (UUID tùy chọn)
    Route->>Route: Xác thực phiên Admin, kiểm tra AccountListQuery
    opt Có selected nhưng chưa chỉ định page (mở từ Tổng quan)
        Route->>Service: account_page(selected, roles, search, status, sort)
        Service->>Repository: read_a_account_position(selected, roles, search, status, sort)
        Repository->>DB: ROW_NUMBER theo cùng bộ lọc và thứ tự danh sách
        DB-->>Service: Vị trí tài khoản hoặc không thuộc kết quả lọc
        Service-->>Route: Trang chứa tài khoản (20 dòng/trang) nếu có
    end
    Route->>Service: count_accounts(roles, search, status)
    Service->>Repository: read_a_account_count(roles, search, status)
    Repository->>DB: Đếm cùng điều kiện lọc
    DB-->>Route: Tổng số tài khoản phù hợp
    Route->>Route: Giới hạn trang theo tổng mới, về trang 1 nếu không còn kết quả
    Route->>Service: search_accounts_page(roles, search, page, status, sort)
    Service->>Repository: read_accounts(roles, search, offset, limit, status, sort)
    Repository->>DB: Lọc vai trò/trạng thái, tìm theo họ tên/email/số điện thoại, sắp tên A–Z hoặc Z–A theo vi-x-icu, phân trang 20 dòng
    DB-->>Repository: Tài khoản thuộc nhóm đã chọn, gồm cả Admin trong nhóm nội bộ
    Repository-->>Service: Các dòng và vai trò
    Service-->>Route: Tài khoản và has_next
    opt selected không thuộc trang hiện tại
        Route->>Service: identity.services.accounts.get_account_details(session_factory, selected)
        Service->>Repository: read_a_account_record(selected)
        Repository->>DB: Đọc tài khoản được chọn
        DB-->>Route: Hồ sơ công khai hoặc không tìm thấy
    end
    Route-->>Browser: 200 danh sách bên trái, hồ sơ/form sửa bên phải; Cache-Control no-store (identity/portal/accounts/accounts.html)
    Note over Browser: Không có selected thì không tự chọn dòng đầu và không hiển thị form sửa.<br/>Hiển thị lời nhắc chọn tài khoản; form chỉ hiện sau khi chọn dòng hoặc mở từ Tổng quan.
    Browser->>Browser: Đánh dấu và cuộn danh sách tới dòng được chọn
    Browser->>Route: Chọn tài khoản qua fetch GET giữ bộ lọc và phân trang
    Route-->>Browser: HTML trang theo cùng endpoint và kiểm tra quyền
    Browser->>Browser: Chỉ thay nội dung khung chi tiết, đổi dòng chọn và URL bằng replaceState
    Note over Browser: Giữ DOM danh sách và vị trí cuộn, không tải lại toàn trang.<br/>Hỏi bỏ dữ liệu chưa lưu trước khi chuyển; hủy request chọn trước nếu chọn nhanh.<br/>Lỗi tải giữ hồ sơ hiện tại và báo lỗi; hết phiên chuyển về đăng nhập.<br/>Không có JavaScript thì liên kết GET vẫn dùng được.
    Note over Browser: Form Khách hàng không có trường đổi vai trò.<br/>Nhân viên/Admin chỉ được chọn employee hoặc admin.<br/>Địa chỉ dùng trường nhập hiện có, ngày gửi ISO và kiểm tra theo múi giờ Việt Nam.
    Note over Browser: So sánh giá trị form với dữ liệu đã lưu: có khác biệt mới hiện Hủy và bật Lưu thay đổi.<br/>Khôi phục các giá trị ban đầu sẽ ẩn Hủy và tắt Lưu; áp dụng cả sau đổi tài khoản hoặc phản hồi lỗi kiểm tra dữ liệu.
```

Theo UC-07 và UC-08, Admin xem và quản lý được cả ba vai trò. URL cũ `group=employees` (Nhân viên & Admin) và `group=customers` vẫn được hỗ trợ. `role_filter` nhận `all/customer/employee/admin/internal`, `status` nhận `all/active/locked`, `sort` nhận `name_asc/name_desc`. `internal` giữ ngữ nghĩa nhóm nội bộ của URL cũ. Bảng vẫn hiển thị họ tên, email, số điện thoại, vai trò và trạng thái theo AC-1. Hồ sơ được chọn vẫn mở được sau khi lưu làm tài khoản không còn thuộc kết quả lọc. Nút Hủy tải lại thông tin đã lưu; trình duyệt cảnh báo khi rời form có thay đổi chưa lưu. Không thay đổi phân quyền hoặc ràng buộc Admin hoạt động cuối cùng.
