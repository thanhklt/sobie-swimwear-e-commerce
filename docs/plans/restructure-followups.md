# Plan — Xử lý các câu hỏi mở sau tái cấu trúc

Ngày 13/12/2026. Trạng thái: **dev đã duyệt 13/12/2026** (GD-L1 "Tôi đồng ý với nhãn theo đặc tả"; GD-F1, GD-F4, GD-PR, GD-EX "Duyệt theo đề xuất").

Căn cứ: dev đồng ý các đề xuất trong mục "Việc còn lại và câu hỏi mở" của `docs/plans/restructure-execution.md` (A1–A5, B6–B8, C9–C11) ngày 13/12/2026: "Tôi đồng ý với các câu hỏi mở. Hãy xây dựng plan để tôi duyệt".

Nền: `refactor/code_structure` @ `61a8397`, PR #106 đang mở.

## Phát hiện khi khảo sát (lệch so với lúc đề xuất)

1. **Nhãn trạng thái đơn không phải là bản trùng.** Có ba bộ chữ khác nhau:

   | Trạng thái | Đặc tả (BR-GIAIDOAN1, data model, UC-19…UC-40) | `reporting/services/dashboard.py` | `ordering/services/staff_orders.py` (portal) | `ordering/errors.py` (khách, giao vận) |
   |---|---|---|---|---|
   | PENDING | Chưa xử lý | Chưa xử lý | Chưa xử lý | **Chờ xác nhận** |
   | CONFIRMED | Đã xác nhận | Đã xác nhận | Đã xác nhận | Đã xác nhận |
   | AWAITING_PICKUP | Chờ lấy hàng | Chờ lấy hàng | Chờ lấy hàng | Chờ lấy hàng |
   | SHIPPING | Đang giao | Đang giao | **Đang giao hàng** | Đang giao |
   | DELIVERED | Giao thành công | Giao thành công | **Đã giao hàng** | **Đã giao** |
   | DELIVERY_FAILED | Giao không thành công | Giao không thành công | Giao không thành công | **Giao thất bại** |
   | CANCELLED | Đã hủy | Đã hủy | Đã hủy | Đã hủy |

   Reporting khớp đặc tả. Hai bộ của ordering lệch đặc tả: các ô in đậm. UC-21 3d có nhắc "Giao thất bại", nhưng đó là tên bước cuối trên thanh tiến trình đơn của khách, không phải tên trạng thái. Theo AGENTS §1, lệch đặc tả phải báo dev quyết (GD-L1).
2. **SQL thuần nhiều hơn dự kiến:** 31 truy vấn `text(...)` trong repository: ordering `repository/orders.py` 14, shopping `carts.py` 8 + `wishlists.py` 5, catalog `products.py` 2 + `storefront.py` 1 + `variants.py` 1. Các `text(...)` trong `models/` chỉ là `server_default`, không tính. Shopping chưa có lớp ORM cho `cart`, `cart_item`, `cart_merge`.
3. **Hộp thoại tạo tài khoản** trong `shared/layouts/admin.html` chỉ được mở từ hai trang identity: `portal/accounts/accounts.html` và `portal/overview/_overview.html`. `identity/css/admin.css` (74 dòng) gồm `.admin-shell` (khung chung) cùng các class riêng của identity (`.account-create-*`, `.roles-*`).

## Các job

### F1 — Thống nhất tên file trang (A1)

**Quy tắc** (ghi vào AGENTS.md §2, theo ordering):

| Loại trang | Tên file |
|---|---|
| Danh sách / kết quả tìm | `list.html` |
| Chi tiết một bản ghi | `detail.html` |
| Form tạo và sửa | `form.html` |
| Tài nguyên chỉ có một trang | `page.html` |
| Trang mang mục đích riêng | tên theo mục đích (`placed.html`, `invoice.html`, `profile.html`, `password.html`, `error.html`, `unauthorized.html`) |

Partial giữ tiền tố `_`. Không đặt lặp tên thư mục (`products/products.html`).

**Ánh xạ:**

| Module | Hiện tại | Mới |
|---|---|---|
| catalog | `portal/products/products.html` | `portal/products/list.html` |
| catalog | `portal/products/edit.html` | `portal/products/form.html` |
| catalog | `portal/taxonomy/taxonomy.html` | `portal/taxonomy/page.html` |
| catalog | `storefront/home/home.html` | `storefront/home/page.html` |
| catalog | `storefront/pages/info_page.html` | `storefront/pages/page.html` |
| catalog | `storefront/products/search.html` | `storefront/products/list.html` |
| catalog | `storefront/products/product_detail.html` | `storefront/products/detail.html` |
| identity | `portal/account/portal_account.html` | `portal/account/page.html` |
| identity | `portal/accounts/accounts.html` | `portal/accounts/list.html` |
| identity | `portal/directory/accounts.html` | `portal/directory/list.html` |
| identity | `portal/directory/account.html` | `portal/directory/detail.html` |
| identity | `portal/login/portal_login.html` | `portal/login/page.html` |
| identity | `portal/overview/overview.html` | `portal/overview/page.html` |
| identity | `portal/roles/roles.html` | `portal/roles/list.html` |
| identity | `storefront/account/home.html` | `storefront/account/page.html` |
| identity | `storefront/login/login.html` | `storefront/login/page.html` |
| identity | `storefront/register/register.html` | `storefront/register/page.html` |
| inventory | `portal/_page.html` (khung trang, không phải partial) | `portal/page.html` |
| reporting | `portal/dashboard/dashboard.html` | `portal/dashboard/page.html` |
| reporting | `portal/statistics/statistics.html` | `portal/statistics/page.html` |
| search | `portal/search/results.html` | `portal/search/list.html` |

ordering, promotion, shopping đã đúng quy tắc. `identity/_common/password.html`, `storefront/account/profile.html` giữ tên vì là trang mục đích riêng.

### F2 — Thống nhất tên router JSON (A2)

Quy tắc `api_<tầng>_<tài-nguyên>.py`:

| Hiện tại | Mới |
|---|---|
| `ordering/routers/api_storefront.py` | `api_storefront_discount_preview.py` |
| `shopping/routers/api_carts.py` | `api_storefront_carts.py` |
| `shopping/routers/api_wishlists.py` | `api_storefront_wishlists.py` |

`catalog/api_storefront_navigation.py` và `promotion/api_portal_promotions.py` đã đúng. `shipping/internal_shipping.py` giữ tên: `internal_<module>` là module máy gọi máy chỉ có một nhóm route.

### F3 — Nhãn trạng thái đơn (A3, theo GD-L1)

- Tạo `app/modules/ordering/statuses.py`, một module lá chỉ chứa hằng, không import service: `ORDER_STATUS_LABELS` theo đặc tả, và `ORDER_PROGRESS_FAILED_LABEL = "Giao thất bại"` cho thanh tiến trình UC-21 3d.
- `errors.py`, `services/*` của ordering dùng `statuses.ORDER_STATUS_LABELS`. Bỏ `STAFF_ORDER_STATUS_LABELS` và bản trong `errors.py`.
- `ordering/facade.py` thêm `order_status_labels() -> dict[str, str]`. Reporting bỏ bản sao, gọi facade.
- Sửa test AC đang assert chữ cũ cho khớp đặc tả (theo memory "sửa test AC cùng lúc với code").

### F4 — Bỏ SQL thuần trong repository (A4)

- Thêm lớp ORM `Cart`, `CartItem`, `CartMerge` vào `shopping/models/`, khớp `init.sql`.
- Viết lại 31 truy vấn `text(...)` bằng `sqlmodel.select`, `insert(...).on_conflict_do_*` của `sqlalchemy.dialects.postgresql`, `update`, `delete` và biểu thức core (`func`, CTE, `with_for_update`). **Giữ nguyên ngữ nghĩa SQL:** thứ tự khóa, `ON CONFLICT`, `FOR UPDATE`, `SKIP LOCKED`, `RETURNING`, kiểu trả về.
- Truy vấn nào không viết được bằng ORM mà vẫn giữ đúng ngữ nghĩa thì dừng và ghi `[GD]`, không tự chọn.
- Thêm luật `RAW_SQL` vào `check_structure.py`: cấm `text(` và `db.execute(` trong `repository/`.
- Chia ba job theo module: F4a shopping (kèm ORM), F4b ordering, F4c catalog.

### F5 — Layout admin và icon (A5)

- `shared/layouts/admin.html` chỉ còn khung: bỏ hộp thoại tạo tài khoản, bỏ link `identity_css /admin.css` và `admin-account-create.js`. Thêm `{% block layout_head %}` và `{% block layout_dialogs %}` rỗng.
- Tạo `identity/templates/portal/accounts/_create_dialog.html` chứa hộp thoại. `accounts/list.html` và `overview/page.html` (trang admin) điền hai block: CSS, JS và hộp thoại.
- Tách `identity/css/admin.css`:
  - rule `.admin-shell` sang `app/shared/static/css/_admin/shell.css`, do layout nạp;
  - phần `.account-create-*` và `.roles-*` ở lại identity.
- **Giữ hai bộ icon** (`components/icons.html`, `components/auth_icons.html`), vì SVG khác nhau và gộp sẽ đổi giao diện.
- Kiểm tra: trang admin (tài khoản, vai trò, tổng quan, tìm kiếm) giữ giao diện; hộp thoại tạo tài khoản mở và lưu được.

### F6 — Ghi nhận quyết định đã chấp nhận (B6–B8)

Không đổi code. Ghi vào `docs/plans/restructure-execution.md` là **đã chấp nhận 13/12/2026**:
- promotion: không còn nhánh lỗi UTF-8 của body thô; multipart parse đúng; `discount_percentage` dạng số.
- ordering: `next` không giữ tham số lạ; ô form không phải chuỗi coi như không gửi; file phụ `_*.py`.
- Giai đoạn 5: `default_session()`, `repository/_queries.py`, facade identity nhận session factory, `search_accounts_page`.

Thêm vào AGENTS.md §2 mục cấu trúc: "file phụ dùng chung trong cùng thư mục đặt tên `_<tên>.py`".

### F7 — Dọn môi trường (C10), chỉ trên máy dev

- Xóa 8 DB `uc01test_<module>` (`DROP DATABASE`). Giữ `uc01test`, `uc37_test`, `sobieDB`.
- Gỡ 4 worktree `.claude/worktrees/agent-*` và nhánh cục bộ `worktree-agent-*`. Các commit đã được cherry-pick vào `refactor/code_structure`.
- Ghi `REPORTING_TEST_DATABASE_URL` (trỏ `uc37_test`) vào memory chạy test.

### F8 — Tài liệu

Cập nhật mục "Việc còn lại" trong `restructure-execution.md` (bỏ dòng "Giai đoạn 5 chưa làm", đánh dấu các mục đã xử lý). README nếu còn mô tả cấu trúc cũ (`router.py`, `service.py`).

### Việc dev tự làm (C9, C11)

- Đổi `GOOGLE_REDIRECT_URI` sang `/login/google/callback` (`.env`, Google Console).
- Review và merge PR #106.

## Thứ tự

F7 và F8 làm bất cứ lúc nào. F1 → F2 → F5 (đều chạm template và router, làm tuần tự) → F3 → F4a → F4b → F4c. Sau mỗi job:
- Claude kiểm chứng:
  - script cấu trúc;
  - `import app.main`;
  - test các module có file đổi, ngoài sandbox (reporting dùng `uc37_test`);
  - soát assert;
  - mở app các trang bị đụng.
- Đạt thì commit.

## Ràng buộc

- Không đổi URL, `name=` route, thông báo lỗi (trừ nhãn trạng thái theo GD-L1), transaction, thứ tự khóa. Không đổi DB schema, `infra/`, `.env`, dependency.
- Không dùng skill superpowers và gitnexus. Không sửa nội dung `docs/plans/` cũ (trừ F6, F8).
- Không push khi dev chưa yêu cầu.

## Câu hỏi mở `[GD]` (đã chốt 13/12/2026)

- ~~GD-L1~~ **Đã chốt 13/12/2026** (dev: "Tôi đồng ý với nhãn theo đặc tả"): mọi màn hình dùng nhãn theo `data_model_v2.dbml` dòng 80–83 / BR-GIAIDOAN1 dòng 262; bước cuối thanh tiến trình đơn của khách giữ "Giao thất bại" (UC-21 3d). Nội dung gốc: Nhãn trạng thái đơn đang lệch đặc tả ở hai bộ của ordering (bảng mục "Phát hiện" 1). Đề xuất: mọi màn hình (khách, portal, báo cáo, trang giả lập vận chuyển) dùng nhãn **theo đặc tả**; riêng bước cuối thanh tiến trình đơn của khách giữ "Giao thất bại" như UC-21 3d. Chữ hiển thị sẽ đổi ở trang đơn của khách ("Chờ xác nhận" → "Chưa xử lý", "Đã giao" → "Giao thành công") và portal ("Đang giao hàng" → "Đang giao", "Đã giao hàng" → "Giao thành công").
- **GD-F1** `[GD]`: Quy tắc tên trang và bảng ánh xạ F1 như trên?
- **GD-F4** `[GD]`: Làm F4 (31 truy vấn, thêm ORM cho shopping) trong đợt này, hay tách sau khi PR #106 merge? Đề xuất: trong đợt này nhưng là các commit riêng F4a, F4b, F4c.
- **GD-PR** `[GD]`: Đưa các job vào PR #106 (cùng nhánh) hay nhánh và PR mới sau khi #106 merge? Đề xuất: nhánh mới `refactor/followups` tách từ `refactor/code_structure`, mở PR riêng, để #106 review được ngay.
- **GD-EX** `[GD]`: Người thực thi. Đề xuất: Codex chạy tuần tự từng job (model theo lựa chọn gần nhất của bạn: `gpt-6.3-astra` effort `low`, tier `priority`), Claude kiểm chứng. F6, F7, F8 Claude làm trực tiếp.

## Kết quả

Thực thi 13/12/2026 trên `refactor/followups`.

| Job | Thực thi | Commit |
|---|---|---|
| F6, F7, F8 | Claude | `44d63ea` (F7 không có commit: đã xóa 8 DB tạm, 4 worktree) |
| F1 tên trang | Codex `gpt-6.3-astra` low | `27652d2` |
| HTMX local (dev yêu cầu thêm) | Claude | `ff2f340` |
| F4a shopping ORM | Codex | `9244bda` |
| F2 router JSON | sub-agent Claude (worktree) | `0690bfe` |
| F4b ordering | Codex | `6609197` |
| F5 layout admin | sub-agent Claude (worktree) | `4316d6c` |
| F3 nhãn trạng thái | sub-agent Claude (worktree) | `a480d11` |
| F4c catalog + luật RAW_SQL | Codex | `ee2cb69` |
| Sửa race trong test UC-17 AC-65 | Claude | `b0fa53b` |

- `check_structure.py` toàn dự án 0 vi phạm, kể cả luật mới RAW_SQL. Không còn `text(`/`db.execute(` trong `repository/`.
- Test: F1, F4a, F4b, F4c Claude chạy lại ngoài sandbox (các module liên quan) — chỉ còn lỗi baseline. F2, F5, F3 do sub-agent chạy test liên quan (dev yêu cầu Claude không chạy lại); sau khi gộp Claude chạy script cấu trúc và `import app.main`.
- App dev: HTMX 2.0.11 nạp từ `/static/js/vendor/` (sha384 khớp integrity cũ), HTMX swap UC-13 chạy; hộp thoại tạo tài khoản mở và tải form, chỉ có ở trang tài khoản và tổng quan admin; trang đơn của khách hiện nhãn theo đặc tả.
- Test UC-17 AC-65 (trình duyệt) fail ngẫu nhiên sau khi HTMX nạp local: test bấm "Đang bán" rồi gỡ ngay, form cũ chưa có `product_status` có thể được gửi trước khi HTMX thay khung. Sửa bằng chờ URL có `product_status=active` (không đổi assert), 3/3 pass.

### Câu hỏi mở mới `[GD]`
- **GD-N1** `[GD]`: Tab lọc trang đơn của khách vẫn là "Đang xử lý" (gom Đã xác nhận + Chờ lấy hàng) và "Giao thất bại" vì UC-21 bước 1 đặt tên tab như vậy; data model gọi trạng thái là "Giao không thành công". Thẻ đơn đã theo đặc tả.
- **GD-N2** `[GD]`: Trang giả lập vận chuyển (`app/modules/shipping/services/simulator.py`, `shipping_mock/`) vẫn hiện "Giao hàng thất bại" theo UC-36 (bước 2, 3c, AC-9), lệch data model và GD-L1.
- **GD-N3** `[GD]`: Thanh tiến trình khách giữ bước đầu "Đã đặt hàng" (tên bước); hai bước sau đổi thành "Đang giao", "Giao thành công".
- **GD-N4** `[GD]`: `app/shared/static/css/_admin/shell.css` (F5) còn rule style class của identity (`.account-table`, `.account-panel`, `.identity-form`…) vì nằm dưới `.admin-shell` trong file gốc; giữ thì giao diện không đổi, tách hẳn thì 3 trang hồ sơ, sửa tài khoản, đổi mật khẩu phải tự nạp `admin.css`.
- **GD-N5** `[GD]`: Race giống AC-65 có thể xảy ra với người dùng thật nếu bấm gỡ rất nhanh sau khi đổi bộ lọc (form gỡ mang bộ lọc cũ). Có muốn chặn ở giao diện (khóa thanh chọn khi HTMX đang tải) không?
