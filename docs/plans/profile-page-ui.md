# Plan: Giao diện trang hồ sơ tài khoản `/account/profile` theo mẫu

> Dev yêu cầu 28/11/2026 (chat): làm trang hồ sơ theo 3 ảnh mẫu, **bỏ thuộc tính quốc gia** khỏi trang. Plan → Codex thực thi → Claude chụp màn hình, so mẫu, lặp lại đến khi đạt.

## Goal

Trang hồ sơ của Khách hàng ở storefront (`GET /api/v1/identity/account/profile`) có 2 chế độ **Xem** và **Chỉnh sửa** giống mẫu, dùng layout storefront (header + footer như trang chủ). Không đổi giao diện portal Admin (UC-07 vẫn dùng `identity/_partials/account_form.html`).

## Context đã đọc

- `specs/use-cases/identity/UC-04-update-customer-profile.md` (Main 1–5, 3a, E1, E2, AC-1..AC-4).
- `app/modules/identity/router/account.py` (`customer_profile`, `save_customer_profile`, `_account_form`), `service/account.py` (`update_profile`), `service/_rules.py` (`validate_profile`), `schemas.py` (`PROFILE_FIELDS`).
- `app/modules/identity/templates/_partials/account_form.html` (đang dùng chung storefront + portal), `_layouts/storefront_auth.html`, `app/shared/web/templates/{storefront.html,_storefront/header.html,_storefront/footer.html,_storefront/icons.html}`, `app/static/css/storefront.css` (token `--store-*`).
- `tests/identity/test_uc04_profile.py`, `tests/identity/identity_support.py`.
- `docs/sequence/identity/{get,post}-account-profile.md`, `docs/plans/home-page-ui.md`, `docs/plans/auth-pages-ui.md`.

## Mẫu

- `docs/design/profile-view-mockup.png` — chế độ Xem.
- `docs/design/profile-edit-mockup-v1.png` — chế độ Sửa, **bản cũ** (ô Địa chỉ gộp). Bản mẫu cập nhật (dev gửi trong chat) tách địa chỉ thành 3 hàng, mô tả bên dưới; khi lệch, theo mô tả này.

Mô tả (viewport 1440px):

1. Header storefront hiện có (thanh hotline/Zalo, logo, menu, ô tìm kiếm, icon tim/user/túi). Icon user ở trạng thái đang chọn: nền lime nhạt bo góc.
2. Nền trang kem rất nhạt (`--store-paper`). Breadcrumb chữ nhỏ xám: `Trang chủ › Hồ sơ tài khoản` (Xem) / `Trang chủ › Hồ sơ tài khoản › Chỉnh sửa` (Sửa), mục cuối đậm màu ink.
3. Tiêu đề `HỒ SƠ TÀI KHOẢN` rất lớn (~64px), Barlow Condensed 800, chữ hoa, màu navy. Chế độ Xem: nút lime bên phải cùng hàng, icon bút + "Chỉnh sửa" (chữ đậm navy, bo góc 4px, cao ~44px). Dưới tiêu đề một đường kẻ mảnh.
4. Bố cục 2 cột: cột trái ~276px, khoảng cách ~28px, cột phải phần còn lại.
5. **Thẻ tài khoản** (cột trái, trên): nền navy với vân nước xanh tối (gradient/texture CSS, không cần ảnh), bo góc 8px. Avatar tròn lime ~44px chữ tắt "MA" (chữ cái đầu của 2 từ cuối họ tên, hoa) màu navy đậm; cạnh đó tên đậm trắng "Nguyễn Minh Anh" và dòng nhỏ "Khách hàng SOBIE". Đường kẻ mờ, rồi hàng "Mã tài khoản" (trái, chữ nhỏ) — mã đậm trắng + icon ổ khóa nhỏ (phải).
6. **Menu tài khoản** (cột trái, dưới, thẻ trắng viền xám nhạt bo 8px): các mục icon + chữ + chevron `›` ở phải: `Hồ sơ tài khoản` (đang chọn: nền lime nhạt, chữ đậm), `Đơn hàng của tôi` (icon hộp), `Sản phẩm yêu thích` (icon tim), `Đổi mật khẩu` (icon ổ khóa). Đường kẻ, rồi `Đăng xuất` (icon cửa ra, chữ xám, không chevron).
7. **Thẻ hỗ trợ** (cột trái, cuối): nền kem nhạt viền nhạt bo 8px, icon bong bóng chat trong vòng tròn trắng, "Bạn cần hỗ trợ?" đậm, dòng dưới "Tư vấn qua Zalo →" xám nhỏ.
8. **Thẻ nội dung** (cột phải): trắng, viền xám nhạt, bo 8px. Đầu thẻ: tiêu đề "Thông tin cá nhân" (Xem) / "Chỉnh sửa thông tin" (Sửa), ~24px đậm, có đường kẻ dưới phủ hết chiều rộng thẻ.
   - **Xem**: các hàng nhãn (trái, cột ~180px, chữ nhỏ đậm xám đậm) – giá trị (chữ thường ~16px ink), ngăn bằng đường kẻ mảnh: Họ và tên · Ngày sinh `17/08/1998` · Email + icon ổ khóa · Số điện thoại `090 000 0123` · Địa chỉ `24 Nguyễn Thị Minh Khai, Phường Sài Gòn, TP. Hồ Chí Minh`.
   - **Sửa**: cùng cột nhãn, giá trị là ô nhập cao ~44px viền xám bo 4px: Họ và tên · Ngày sinh (ô ngày, icon lịch bên phải) · Email (nền xám nhạt, chữ + icon ổ khóa, không sửa được) · Số điện thoại · **Số nhà, tên đường** · **Phường/xã** · **Tỉnh/thành phố**. Không có Quốc gia. Chân thẻ có đường kẻ trên, bên phải: nút viền "Hủy" (trắng, viền xám) và nút lime "✓ Lưu thay đổi".
9. Footer storefront hiện có.

## Quyết định

- D1 (dev chốt 28/11/2026): **Bỏ Quốc gia khỏi trang hồ sơ storefront** (cả Xem và Sửa). Phạm vi `[GD]`: chỉ ở trang hồ sơ của Khách hàng; **không** xóa cột `account_country`, không đổi `PROFILE_FIELDS`, portal Admin (UC-07) và `init.sql`/seed giữ nguyên. Service lưu hồ sơ storefront **giữ nguyên giá trị quốc gia đang lưu** (không ghi đè thành NULL vì form không gửi). Lệch spec UC-04 (Main 2, AC-1 có quốc gia) → đưa vào câu hỏi mở để dev cập nhật spec.
- D2 `[GD]` (dev chưa trả lời, theo đề xuất): chế độ Sửa mở bằng `GET /account/profile?edit=1` (cùng endpoint, không thêm route). Nút "Chỉnh sửa" là link tới `?edit=1`; "Hủy" là link về `/account/profile`. POST lỗi (400) render lại chế độ Sửa với giá trị vừa nhập và lỗi tại trường. Lưu thành công → 303 về `/account/profile?saved=1` (như hiện tại) ở chế độ Xem, hiện thông báo `role="status"` "Đã lưu thông tin tài khoản." phía trên thẻ nội dung.
- D3 `[GD]` (dev chưa trả lời, theo đề xuất): "Đơn hàng của tôi", "Sản phẩm yêu thích" hiện như mẫu, link tạm `#`. "Đổi mật khẩu" chỉ hiện khi `account.has_password` (giữ hành vi cũ), link `customer_password_form`. "Đăng xuất" là form POST hiện có (`identity/_partials/logout.html`).
- D4 `[GD]`: hiển thị — ngày sinh `dd/mm/yyyy`; số điện thoại 10 chữ số nhóm `3-3-4` (`090 000 0123`), khác 10 số thì giữ nguyên; địa chỉ = nối các phần có giá trị trong (số nhà, phường/xã, tỉnh/thành phố) bằng `, `; trường trống hiện `—` màu muted. Định dạng làm trong template/filter Jinja, không đổi dữ liệu lưu. Ô ngày ở chế độ Sửa vẫn là `<input type="date">` (giá trị ISO) để giữ validate hiện tại.
- D5 `[GD]`: nhãn "Khách hàng SOBIE" cố định. Mã tài khoản hiển thị đúng `account.code` trong DB (dạng `KH-YYYYMMDD-…`), không đổi format như mẫu `KH000128`.
- D6 `[GD]`: Tên trên thẻ tài khoản lấy `account.name`; trống thì dùng phần trước `@` của email; avatar lấy chữ tắt tương ứng.

## Thiết kế kỹ thuật

| File | Thay đổi |
|---|---|
| `app/modules/identity/templates/account/profile.html` (mới) | Extends `storefront.html`; nạp thêm `identity_css` `/profile.css`. Breadcrumb, tiêu đề, bố cục 2 cột, thẻ tài khoản, menu, thẻ hỗ trợ (`store.zalo_url`), thẻ nội dung chế độ Xem/Sửa theo biến `editing`. Form Sửa: `method="post"`, giữ `csrf_token` nếu template hiện tại có cơ chế CSRF (kiểm tra cách form hiện hành gửi CSRF và làm y hệt); các ô `id`/`name` = tên trường (`name`, `date_of_birth`, `phone_number`, `house_number`, `ward`, `city`), `maxlength` theo `PROFILE_FIELDS`; email là `<input id="email" type="email" value="…" readonly>` (không có `name`); lỗi trường `<p role="alert">…</p>` ngay sau ô tương ứng, trước `<label` kế tiếp; lỗi chung `role="alert"` đầu thẻ. Chế độ Xem: email hiển thị text + icon khóa, kèm `data-field="email"`. Không render trường `country` ở cả hai chế độ. Mỗi hàng dùng `<label for>` ở chế độ Sửa. |
| `app/modules/identity/css/profile.css` (mới) | Style trang hồ sơ dùng token `--store-*` của `storefront.css`. Responsive: ≥1024px như mẫu; 640–1023px cột trái chuyển lên trên (thẻ tài khoản + menu dạng lưới), thẻ nội dung full width; <640px nhãn nằm trên ô, nút "Chỉnh sửa" xuống dưới tiêu đề, tiêu đề ~40px, không tràn ngang ở 375px. |
| `app/shared/web/templates/_storefront/icons.html` | Thêm icon cần thiết nếu thiếu: `edit` (bút), `lock`, `logout`, `chevron`, `calendar`, `check`. Giữ nguyên icon cũ. |
| `app/shared/web/templates/_storefront/header.html` | Icon user có trạng thái chọn (nền lime nhạt) khi `active_nav == "account"`. Không đổi hành vi khác. |
| `app/modules/identity/router/account.py` | `customer_profile`: render `identity/account/profile.html` (qua `_protected_page`) với `account`, `values`, `fields` (PROFILE_FIELDS bỏ `country` và `email`), `editing = request.query_params.get("edit") == "1"`, `saved`, `error`, `active_nav="account"`. `save_customer_profile`: khi lỗi render cùng template với `editing=True`, status 400. Thêm helper riêng `_customer_profile_page(...)`; `_account_form` giữ nguyên cho portal. Router chỉ gọi service. Giữ comment UC-04 trên 2 hàm. |
| `app/modules/identity/service/account.py` | `update_profile`: không ghi `account_country` (bỏ khỏi `values` trước `sqlmodel_update`) để giữ quốc gia đang lưu — D1. Comment `# UC-04 … D1` ngắn. Không đổi `validate_profile` (portal vẫn dùng). |
| `tests/identity/test_uc04_profile.py` | Chỉ chỉnh vì đổi giao diện/D1, không làm yếu assert: AC-1/AC-2 — form gửi không kèm `country`; assert quốc gia đã lưu giữ nguyên; trang xem sau lưu chứa giá trị mới và email ở dạng chỉ xem (text trong phần tử `data-field="email"`, không có `name="email"`); thêm assert `GET ?edit=1` có `<input id="email" … readonly>` và không có `id="country"`. AC-3/AC-4 — giữ cơ chế assert lỗi ngay sau ô (`id="{field}"` … `<p role="alert">` trước `<label`). AC-5: trang hồ sơ khách hiển thị mã `KH-` và các giá trị đã cập nhật (địa chỉ ở dạng nối). |
| `docs/sequence/identity/get-account-profile.md` | Ghi thêm: `?edit=1` trả chế độ Sửa; không hiện quốc gia. |
| `docs/sequence/identity/post-account-profile.md` | Ghi thêm: bỏ qua quốc gia (giữ giá trị lưu); 400 trả lại chế độ Sửa. |
| `.artifact/profile_preview_app.py` (mới, không commit) | App xem trước: import `app.main.app`, thêm route `/__preview/profile/{view,edit,saved,error}` render `identity/account/profile.html` với account giả (Nguyễn Minh Anh, 1998-08-17, minhanh@example.com, 0900000123, 24 Nguyễn Thị Minh Khai / Phường Sài Gòn / TP. Hồ Chí Minh, mã `KH-20261118-0001`, has_password=True) và `request.state` giả đủ để header/menu render (phiên customer). Chạy: `poetry run python -m uvicorn profile_preview_app:app --app-dir .artifact --port 8003`. |

Kiến trúc giữ 3 tầng. Không đổi `schemas.py`, `_rules.py`, repository, DB.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. **Không dùng skill superpowers và gitnexus.**
- Không commit/push; không migration; không động DB, Docker, `infra/`, seed; không đổi `pyproject.toml`/`poetry.lock`.
- Chỉ sửa file trong bảng trên; buộc sửa file khác thì báo lý do.
- Không đổi giao diện/hành vi portal Admin (`account_form.html`, `admin/*`).
- Không sửa mục "Kết quả" của plan.

## Kiểm chứng

1. `poetry run python -c "from app.main import app"`.
2. Preview app cổng 8003: chụp `/__preview/profile/view`, `/edit`, `/error` ở 1440px và 375px; so với mẫu (Claude làm).
3. `UC01_TEST_DATABASE_URL=postgresql://sobie_admin:sobie_admin@localhost:5432/uc01test poetry run python -m pytest -q -p no:cacheprovider tests/identity/test_uc04_profile.py tests/identity/test_uc07_edit_account.py`.
4. Cùng biến môi trường: `poetry run python -m pytest -q -p no:cacheprovider tests` — baseline 28/11/2026: `108 passed, 1 skipped`; không có lỗi mới.

Đạt khi: ảnh chụp khớp mẫu (bố cục, màu, chữ, khoảng cách hợp lý; 3 hàng địa chỉ, không có quốc gia); test UC-04 và UC-07 pass; toàn bộ `tests/` không lỗi mới; portal Admin không đổi.

## Ngoài phạm vi

- Trang Đơn hàng của tôi, Sản phẩm yêu thích, đổi giao diện trang Đổi mật khẩu.
- Xóa cột quốc gia khỏi DB/data model/đơn hàng.

## Câu hỏi mở

1. `[GD]` D1: chỉ bỏ quốc gia ở trang hồ sơ storefront, hay bỏ hẳn khỏi data model (cột `account_country`, `order_customer_country`, portal Admin, spec UC-04 Main 2/AC-1)? Cần cập nhật spec UC-04 theo quyết định này.
2. `[GD]` D2: mở chế độ Sửa bằng `?edit=1`.
3. `[GD]` D3: menu "Đơn hàng của tôi", "Sản phẩm yêu thích" link tạm `#`.
4. `[GD]` D4–D6: định dạng hiển thị ngày/số điện thoại/địa chỉ, nhãn "Khách hàng SOBIE", tên dự phòng khi trống.

## Kết quả

Thực thi 28/11/2026 qua Codex, 3 vòng. Claude kiểm bằng ảnh chụp Playwright (Chrome) ở 1440px và 375px.

- Vòng 1: bố cục, màu, chữ đã khớp mẫu. Còn 2 lỗi: icon khóa ở ô Email (chế độ Sửa) bị đẩy sát mép phải; hàng "Mã tài khoản" quá chật.
- Vòng 2: đã sửa icon khóa Email. Hàng "Mã tài khoản" xuống 2 dòng ở viewport từ 640px trở lên (do `flex-wrap`).
- Vòng 3: hàng mã cùng một dòng ở 1440, 1024, 900, 640, 375px. Khoảng cách ≥ 13,6px, kiểm bằng script đo vị trí. Kết quả: đạt.
- File: `account/profile.html` (mới), `css/profile.css` (mới), `router/account.py`, `service/account.py`, `_storefront/header.html`, `_storefront/icons.html`, `tests/identity/test_uc04_profile.py`, `docs/sequence/identity/{get,post}-account-profile.md`, `docs/design/profile-*.png`. Không đổi portal Admin (`_partials/account_form.html`, `admin/*`).
- Test: `from app.main import app` OK. UC-04 `5 passed`. UC-04 + UC-07 `18 passed`. Toàn bộ `tests/`: `108 passed, 1 skipped`, khớp baseline.
- Ô Ngày sinh dùng `<input type="date">` nên định dạng theo locale trình duyệt. Locale vi-VN hiện `17/08/1998`, locale en-US hiện `08/17/1998`.
- Ô Số điện thoại ở chế độ Sửa hiện số liền `0900000123`. Mẫu hiện `090 000 0123`. Giữ số liền vì validate không nhận dấu cách.
- Công cụ kiểm tra `.artifact/profile_preview_app.py` chỉ dùng tạm, đã xóa 29/11/2026.
- Câu hỏi mở 1–4 vẫn chờ dev quyết định.


---

# Giai đoạn 2: Bỏ hẳn thuộc tính quốc gia khỏi model

> Dev yêu cầu 28/11/2026 (chat): "Bỏ hẳn khỏi model", rồi "Hãy tiếp tục thực thi plan" (29/11/2026) mà không chọn phạm vi/cách áp DB → Claude theo phương án đề xuất, gắn `[GD]`.

## Quyết định

- D7 (dev chốt 29/11/2026): bỏ cả `identity.account.account_country` **và** `ordering.order.order_customer_country` (thông tin nhận hàng chụp trong đơn), cùng khóa `country` trong snapshot hóa đơn seed. Shop chỉ giao trong nước; địa chỉ = số nhà/đường, phường/xã, tỉnh/thành phố.
- D8 (dev chốt 29/11/2026: "Sửa toàn bộ ở DB local"): sửa `init.sql`, `seed.sql` **và** áp lên 3 DB local `sobieDB`, `uc01test`, `uc01bootstrap` bằng `ALTER TABLE ... DROP COLUMN` (2 cột) + xóa khóa `country` trong `shipping_address` của `ordering.invoice.invoice_snapshot_json`, mỗi DB một transaction. Claude làm phần DB, Codex không động DB. Kiểm tra `init.sql` + `seed.sql` bằng cách nạp vào DB tạm mới `country_check` rồi xóa DB tạm đó.
- Thay D1 của giai đoạn 1: không còn "giữ quốc gia đang lưu"; service không xử lý quốc gia nữa.

## File → thay đổi

| File | Thay đổi |
|---|---|
| `app/modules/identity/schemas.py` | Bỏ `"country"` khỏi `PROFILE_FIELDS` (portal Admin UC-06/UC-07 tự mất ô Quốc gia vì form lặp theo dict này). |
| `app/modules/identity/models.py` | Bỏ `account_country`. |
| `app/modules/identity/service/account.py` | `update_profile` bỏ 2 dòng xử lý quốc gia (D1 cũ), trở về `validate_profile(fields, Role.CUSTOMER, include_email=False)`. |
| `infra/postgres/init.sql` | Bỏ cột `account_country`, `order_customer_country`; bỏ `account_country` khỏi INSERT admin bootstrap (và giá trị tương ứng). |
| `infra/postgres/seed.sql` | Bỏ `account_country` (cột + giá trị `'Việt Nam'`) ở các INSERT account; bỏ `order_customer_country` ở INSERT order; bỏ `'country', ...` trong `shipping_address` của snapshot hóa đơn. |
| `tests/identity/conftest.py`, `identity_support.py`, `test_uc04_profile.py`, `test_uc07_edit_account.py` | Bỏ mọi tham chiếu `account_country`/`country`. Test UC-04 AC-1/AC-2 không còn bước gán quốc gia và assert giữ quốc gia; giữ assert không có `id="country"`. Không làm yếu assert khác. |
| `specs/entity-model/data_model_v2.md`, `data_model_v2.dbml`, `entity_diagram_v2.md` | Bỏ `account_country`, `order_customer_country` (bảng, mermaid, ghi chú lịch sử dòng 857–859 dbml). |
| `specs/use-cases/identity/UC-04-update-customer-profile.md` | Main 2, AC-1, Quyết định đã chốt: bỏ "quốc gia"; thêm quyết định "Bỏ thuộc tính quốc gia khỏi hồ sơ và đơn hàng (đã chốt 28/11/2026)"; History v8 (2026-11-29). |
| `specs/use-cases/ordering/UC-19-place-order-cod.md` | Main 1 bỏ "quốc gia"; History thêm dòng 2026-11-29. Kiểm tra UC-20 và các UC ordering/shipping khác có nhắc quốc gia thì sửa tương tự. |
| `docs/api_contract_identity_v1.md` | Dòng 128 bỏ `country`. |
| `docs/sequence/identity/{get,post}-account-profile.md` | Bỏ ghi chú ẩn/giữ quốc gia. |

## Kiểm chứng

1. `grep -rniI "country\|quốc gia"` ngoài `.git`, `.artifact`, `poetry.lock`, `docs/plans/` → không còn kết quả (trừ lịch sử spec ghi việc bỏ quốc gia).
2. `poetry run python -c "from app.main import app"`.
3. Tạo DB tạm `country_check`, nạp `init.sql` rồi `seed.sql` (`ON_ERROR_STOP=1`) → không lỗi; xóa DB tạm.
4. `UC01_TEST_DATABASE_URL=postgresql://sobie_admin:sobie_admin@localhost:5432/uc01test poetry run python -m pytest -q -p no:cacheprovider tests` → `108 passed, 1 skipped`.
5. Chụp lại trang hồ sơ (Xem/Sửa) không đổi so với giai đoạn 1.

## Câu hỏi mở giai đoạn 2

5. D7, D8 đã chốt 29/11/2026.
6. `[GD]` Hợp đồng API trên Drive (25/11) vẫn liệt kê `country` cho hồ sơ và checkout — dev cần cập nhật bản Drive (source of truth).

## Kết quả giai đoạn 2

Thực thi 29/11/2026: Codex sửa code, SQL, spec, tài liệu và test; Claude áp lên DB và kiểm chứng.

- File (Codex): `identity/models.py`, `identity/schemas.py`, `identity/service/account.py` (trở về như trước giai đoạn 1), `infra/postgres/{init,seed}.sql`, `specs/entity-model/{data_model_v2.md,data_model_v2.dbml,entity_diagram_v2.md}`, `specs/use-cases/identity/UC-04-…md` (v8), `specs/use-cases/ordering/UC-19-…md` (v15), `docs/api_contract_identity_v1.md`, `docs/sequence/identity/{get,post}-account-profile.md`, `tests/identity/{conftest.py,identity_support.py,test_uc04_profile.py,test_uc07_edit_account.py}`.
- `grep "country\|quốc gia"` (trừ `.git`, `.artifact`, `poetry.lock`, `docs/plans/`): chỉ còn 3 dòng quyết định/History ghi việc bỏ quốc gia.
- DB local (Claude): kiểm tra trước, không có view/function phụ thuộc 2 cột. Trên `sobieDB`, `uc01test`, `uc01bootstrap`, mỗi DB một transaction: xóa khóa `country` trong `invoice_snapshot_json` (`sobieDB` 7 hóa đơn, 2 DB test 0), `DROP COLUMN account_country`, `DROP COLUMN order_customer_country`. Sau đó 0 cột và 0 hóa đơn còn chứa quốc gia.
- Nạp `init.sql` + `seed.sql` mới vào DB tạm `country_check` (`ON_ERROR_STOP=1`): không lỗi, 3 tài khoản, 9 đơn, 7 hóa đơn, 0 cột quốc gia; DB tạm đã xóa.
- Test: `from app.main import app` OK. Toàn bộ `tests/` với `UC01_TEST_DATABASE_URL` và `UC06_BOOTSTRAP_DATABASE_URL`: **109 passed** (gồm UC-06 AC-9, trước đây bị skip).
- Ảnh chụp trang hồ sơ (Xem/Sửa/Lỗi, 1440px và 375px) không đổi so với giai đoạn 1; hàng "Mã tài khoản" vẫn một dòng ở mọi viewport.
- Còn mở: câu hỏi 6 (hợp đồng API trên Drive).
