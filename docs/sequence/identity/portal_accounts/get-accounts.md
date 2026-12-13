# GET /portal/identity/accounts

UC-07 và UC-08 · Danh sách, tìm kiếm và điểm vào khóa/mở khóa cho Admin.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_accounts
    participant SAd as identity.services.admin
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: admin_accounts() — GET /portal/identity/accounts
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN) chặn 401/403
    R->>R: _account_list(request, session_factory, query)
    opt Có selected và không gửi page
        R->>SAd: account_page(session_factory, key, roles, search, status, sort)
        SAd->>AR: read_a_account_position(db, key, roles, search, status, sort)
        AR->>DB: read_a_account_position() — SELECT row_number() OVER theo bộ lọc
        SAd-->>R: số trang | None
    end
    R->>SAd: count_accounts(session_factory, roles, search, status)
    SAd->>AR: read_a_account_count(db, roles, search, status)
    AR->>DB: read_a_account_count() — SELECT count(*) account JOIN role
    SAd-->>R: total
    R->>SAd: search_accounts_page(session_factory, roles, search, page, status, sort)
    SAd->>AR: read_accounts(db, roles, search, offset, limit=21, status, sort)
    AR->>DB: read_accounts() — SELECT account JOIN role ORDER BY LIMIT OFFSET
    SAd->>SAd: public_account(account, role) cho từng dòng
    SAd-->>R: (accounts, has_next)
    opt selected không nằm trong trang hiện tại
        R->>SA: get_account_details(session_factory, query.selected)
        SA->>AR: read_a_account_record(db, key)
        AR->>DB: read_a_account_record() — SELECT account JOIN role
        SA-->>R: dict | None
    end
    R-->>B: 200 identity/portal/accounts/list.html
```

Theo UC-07 và UC-08, Admin xem và quản lý được cả ba vai trò. URL cũ `group=employees` (Nhân viên & Admin) và `group=customers` vẫn được hỗ trợ. `role_filter` nhận `all/customer/employee/admin/internal`, `status` nhận `all/active/locked`, `sort` nhận `name_asc/name_desc`. `internal` giữ ngữ nghĩa nhóm nội bộ của URL cũ. Bảng vẫn hiển thị họ tên, email, số điện thoại, vai trò và trạng thái theo AC-1. Hồ sơ được chọn vẫn mở được sau khi lưu làm tài khoản không còn thuộc kết quả lọc. Nút Hủy tải lại thông tin đã lưu; trình duyệt cảnh báo khi rời form có thay đổi chưa lưu. Không thay đổi phân quyền hoặc ràng buộc Admin hoạt động cuối cùng.
