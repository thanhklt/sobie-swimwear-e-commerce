# Plan — Thống nhất một nhãn cho mỗi trạng thái đơn; chặn race khi gỡ sản phẩm khỏi bộ sưu tập

Ngày 13/12/2026. Trạng thái: **đã duyệt 13/12/2026**, thứ tự tab theo đề xuất GD-S1.

Căn cứ: các câu hỏi mở GD-N1, N2, N3, N5 trong `docs/plans/restructure-followups.md`. Dev chốt ngày 13/12/2026:
- "Thống nhất 1 nhãn dùng cho tất cả trường hợp."
- "Với tab đang xử lý, hãy tách thành 2 tab ứng với 2 trạng thái: Đã xác nhận và Chờ lấy hàng."
- "GD-N5: Tôi đồng ý."

Nền: nhánh `refactor/followups` @ `a979311`, chưa push.

## Phần S1 — Một nhãn cho mỗi trạng thái, ở mọi chỗ

Nhãn duy nhất (nguồn: `specs/entity-model/data_model_v2.dbml` dòng 80–83, `app/modules/ordering/statuses.py`):

| Mã | Nhãn |
|---|---|
| PENDING | Chưa xử lý |
| CONFIRMED | Đã xác nhận |
| AWAITING_PICKUP | Chờ lấy hàng |
| SHIPPING | Đang giao |
| DELIVERED | Giao thành công |
| DELIVERY_FAILED | Giao không thành công |
| CANCELLED | Đã hủy |

### Thay đổi code

| Chỗ | Hiện tại | Sau |
|---|---|---|
| `ordering/services/customer_orders.py` `LIST_TAB_LABELS` | tab `PROCESSING` "Đang xử lý" gom CONFIRMED + AWAITING_PICKUP | bỏ `PROCESSING`; thêm tab `CONFIRMED` "Đã xác nhận" và `AWAITING_PICKUP` "Chờ lấy hàng", mỗi tab một trạng thái. Thứ tự tab: Chưa xử lý, Đã xác nhận, Chờ lấy hàng, Đang giao, Giao thành công, Giao không thành công, Đã hủy |
| cùng file, tab `DELIVERY_FAILED` | "Giao thất bại" | "Giao không thành công" |
| cùng file, `_LIST_TAB_STATUSES`, đếm số đơn theo tab | có nhóm `PROCESSING` | mỗi tab đúng một trạng thái; mọi nhãn tab lấy từ `statuses.ORDER_STATUS_LABELS` (không còn chuỗi viết cứng) |
| cùng file, `_TIMELINE_STEPS` bước đầu | "Đã đặt hàng" | "Chưa xử lý" (lấy từ `statuses`) |
| cùng file, bước cuối khi giao hỏng | `ORDER_PROGRESS_FAILED_LABEL` "Giao thất bại" | nhãn `DELIVERY_FAILED` "Giao không thành công" |
| `ordering/statuses.py` | có `ORDER_PROGRESS_FAILED_LABEL` | bỏ hằng này |
| `shipping/services/simulator.py` | `FAILED_DELIVERY_LABEL = "Giao hàng thất bại"` | bỏ; dùng nhãn lấy qua `ordering.facade.order_status_labels()` |
| `shipping_mock/shipping_mock/templates/shipping.html` (KPI, ô lọc, stepper, bản React dòng 74, 105, 163, 168, 262, 267, 484, 554) | "Giao hàng thất bại", "Giao thất bại" | "Giao không thành công" |

- Tham số cũ `?status=PROCESSING` trên trang đơn của khách sẽ không còn hợp lệ, nên được xử lý như bộ lọc không hợp lệ hiện nay (về tab "Tất cả"). Không redirect.
- Nút thao tác của trang giả lập ("Đã nhận hàng", "Đã giao", "Giao không thành công") là tên thao tác theo UC-36, giữ nguyên.

### Đặc tả (sửa cho khớp quyết định, thêm dòng changelog ngày 13/12/2026)
- `specs/use-cases/ordering/UC-21-track-order.md`:
  - Bước 1: thay câu tab "Giao thất bại" bằng danh sách tab theo từng trạng thái (Tất cả, Chưa xử lý, Đã xác nhận, Chờ lấy hàng, Đang giao, Giao thành công, Giao không thành công, Đã hủy).
  - Luồng 3d: bước cuối hiển thị "Giao không thành công".
  - Các chỗ khác nhắc "Đã đặt hàng" là bước tiến trình, nếu có: đổi thành "Chưa xử lý".
- `specs/use-cases/shipping/UC-36-update-shipment-status.md`: "Giao hàng thất bại" (bước 2, 2-gạch 3, AC-9 hai chỗ) → "Giao không thành công".
- `specs/diagrams/activity-dat-hang-khach-hang.md` dòng 34: nhãn cạnh "Giao thất bại" → "Giao không thành công".

### Test AC (sửa theo nhãn mới, không làm yếu assert)
- `tests/ordering/test_uc21_track_order.py` dòng 58, 83: "Giao thất bại" → "Giao không thành công". Kiểm tra lại assert tab `status=DELIVERY_FAILED` (dòng 60) vẫn đúng.
- Nếu có test AC về tab "Đang xử lý" thì đổi sang hai tab mới. Hiện không có test nào nhắc `PROCESSING`; thêm assert cho hai tab mới vào test UC-21 bước 1 nếu test bước 1 đang liệt kê tab.
- `tests/shipping/test_uc36_40_shipping.py` dòng 220 và `shipping_mock/tests/test_uc36.py` dòng 64, 79: "Giao hàng thất bại" → "Giao không thành công".

### Sơ đồ sequence
`docs/sequence/ordering/customer-orders.md` và `docs/sequence/UC36-*.md` nếu nhắc tên tab hoặc nhãn cũ.

## Phần S2 — Chặn race khi gỡ sản phẩm khỏi bộ sưu tập (GD-N5)

**Hiện trạng:** khung `.category-workspace` (`catalog/templates/portal/taxonomy/_taxonomy_workspace.html` dòng 40–42) dùng `hx-boost` và thay toàn bộ khung khi đổi bộ lọc, trang hay bộ sưu tập. Form gỡ `#taxonomy-remove-selected` (dòng 198), checkbox chọn (`form="taxonomy-remove-selected"`, dòng 174) và thanh chọn (dòng 155) nằm trong khung. Trong lúc request đang chạy, người dùng vẫn chọn được và gửi được form của khung **cũ**, nên trang có thể quay về bộ lọc cũ hoặc gỡ nhầm sản phẩm.

**Thay đổi:**
1. Trên khung `.category-workspace`, thêm `hx-sync="this:drop"`: khi khung đang có request, request mới (kể cả gửi form gỡ) bị bỏ, không gửi dữ liệu cũ.
2. Trong lúc khung đang tải, khóa thao tác chọn:
   - Gắn trạng thái đang tải lên khung (`hx-indicator` trỏ vào khung, HTMX tự thêm class `htmx-request`).
   - CSS trong `app/static/css/` của catalog: khi khung có `.htmx-request` thì checkbox chọn, nút "Bỏ chọn", nút mở hộp thoại gỡ và nút xác nhận trong hộp thoại bị vô hiệu (`pointer-events: none`, giảm độ đậm), có `aria-busy="true"` cho khung.
   - Nếu `app/static/js/staff-taxonomy.js` mở hộp thoại bằng JS: không mở hộp thoại khi khung đang tải.
3. Không đổi URL, route, thông báo, hành vi khi không có request đang chạy.

**Kiểm chứng S2:**
- Test trình duyệt UC-17 hiện có (AC-65 và các AC khác của `test_uc17_taxonomy.py`) vẫn pass.
- Thêm một kiểm tra trình duyệt trong `.artifact/` (không phải test AC, theo AGENTS §4): làm chậm phản hồi request bộ lọc (Playwright `page.route` trì hoãn), bấm "Đang bán", ngay lập tức tick và bấm gỡ. Kỳ vọng: không có request gỡ nào gửi đi trước khi khung mới hiện; sau khi khung mới hiện, gỡ được bình thường với đúng bộ lọc.

## Phần S3 — Trả CSS của identity khỏi `app/shared` (GD-N4, dev chọn cách b ngày 13/12/2026)

**Hiện trạng:** `app/shared/static/css/_admin/shell.css` (F5) còn các rule chỉ style class của identity: `.account-table` (3 rule), `.account-table-hint` (2, gồm `@media (max-width: 1150px)`), `.account-email`, `.account-actions`, `.account-panel nav`, `.identity-form` (trong `@media (max-width: 635px)`). Một số trang identity dùng layout admin nhưng không nạp `identity/css/admin.css`, nên đang dựa vào `shell.css`.

**Thay đổi:**
1. Chuyển nguyên văn các rule trên (giữ selector `.admin-shell ...` và `@media`) từ `shell.css` sang `app/modules/identity/static/css/admin.css`. `shell.css` chỉ còn rule khung chung (`.store-icon`, `md-*`, `.content ...`).
2. Mọi trang identity kế thừa `layouts/admin.html` mà dùng các class trên (trực tiếp hoặc qua partial, ví dụ `directory/detail.html`, form sửa tài khoản dùng `_account_form_fields.html`, trang đổi mật khẩu portal dùng `_common/password.html`, `account/page.html`) nạp `admin.css` qua `{% block layout_head %}`, như `accounts/list.html` đang làm.
3. Không đổi markup, class, URL.

**Kiểm chứng S3:** script cấu trúc (luật SHARED), test identity; mở app dev bằng tài khoản admin: danh sách tài khoản, chi tiết tài khoản, sửa tài khoản, đổi mật khẩu, hồ sơ — giao diện như trước (so computed style của các phần tử dùng class trên trước và sau).

## Thứ tự và kiểm chứng chung
- S1 và S2 độc lập (S1: ordering, shipping, shipping_mock, specs; S2: template, CSS, JS của catalog); Codex làm S1, S2, S3 trong cùng một lần chạy.
- Sau mỗi phần chạy:
  - script cấu trúc;
  - `import app.main`;
  - test liên quan: S1 gồm `tests/ordering`, `tests/shipping`, `tests/reporting` (`uc37_test`), `shipping_mock/tests`; S2 gồm `tests/catalog/test_uc17_*`;
  - mở app dev: trang đơn của khách (tab, tiến trình), trang giả lập vận chuyển, trang Bộ sưu tập portal.

  Đạt thì commit riêng từng phần.

## Ràng buộc
- Không đổi DB, URL, `name=` route. Không dùng skill superpowers và gitnexus. Không push khi dev chưa yêu cầu.

## Câu hỏi mở `[GD]`
- **GD-S1** `[GD]`: Thứ tự 8 tab trên trang đơn của khách như bảng S1 (Tất cả, Chưa xử lý, Đã xác nhận, Chờ lấy hàng, Đang giao, Giao thành công, Giao không thành công, Đã hủy)? Đề xuất: đồng ý (theo thứ tự vòng đời đơn).
- **GD-EX**: Người thực thi — **dev chốt 13/12/2026: giao Codex thực thi S1, S2 và S3 trong một lần chạy** (`gpt-6.3-astra`, effort low, tier fast, không sub-agent). Claude kiểm chứng: script cấu trúc, `import app.main`, test liên quan, mở app kiểm tra giao diện.
- **GD-N4**: dev chọn cách b (13/12/2026), đưa vào plan thành phần S3.

## Kết quả

Thực thi 13/12/2026 bằng Codex (`gpt-6.3-astra` low, một lần chạy S1–S3); Claude kiểm chứng.

- Script cấu trúc 0 vi phạm; `import app.main` đạt.
- Test (Claude chạy lại): `tests/ordering tests/shipping tests/reporting tests/identity tests/catalog/test_uc17_taxonomy.py` 330 passed, 2 skipped, 6 error baseline UC-03; `shipping_mock/tests` 4 passed.
- Kiểm tra trong `.artifact/taxonomy-race/` (Claude chạy lại, 3 passed): race gỡ sản phẩm khi khung đang tải (không có POST gỡ trước khi khung mới hiện), style các trang identity admin sau khi chuyển CSS, tab trang đơn.
- App dev (khách mẫu): 8 tab đúng thứ tự, tổng số đơn các tab khớp "Tất cả"; `?status=PROCESSING` về "Tất cả"; đơn giao không thành công hiện tiến trình Chưa xử lý → Đã xác nhận → Đang giao → Giao không thành công; không còn chữ cũ.
- Chữ cũ chỉ còn trong dòng changelog đặc tả (ghi lại quyết định).
- S3: trang sửa tài khoản (`portal/accounts/_account_form.html`) và đổi mật khẩu (`_common/password.html`) nạp `admin.css`; `directory/detail.html` dùng layout portal (không có `.admin-shell`) nên không cần.
