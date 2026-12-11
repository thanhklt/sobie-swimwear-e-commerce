# Header portal dùng chung (Nhân viên + Admin) và trang Tài khoản của tôi

Trạng thái: **dev đã duyệt 11/12/2026** (duyệt nguyên plan, gồm S1 và D1–D10 theo đề xuất). Lập 11/12/2026.

## Goal

1. Dựng **một header dùng chung** cho portal Nhân viên (`identity/_layouts/portal.html`) và portal Admin (`identity/_layouts/admin.html`) theo ảnh thiết kế: ô "Tìm kiếm trên Sobie..." có gợi ý phím `Ctrl K`, chuông thông báo, khối người dùng (avatar chữ viết tắt, họ tên, email, mũi tên) mở menu **Tài khoản** / **Đăng xuất**.
2. Thêm trang **Tài khoản của tôi** cho Nhân viên và Admin: xem và tự sửa thông tin của chính mình, **trừ email**.

## Quyết định dev đã chốt trong chat (11/12/2026)

| # | Câu hỏi | Dev chốt |
|---|---|---|
| Q1 | Phạm vi Global Search | **Làm header trước.** Ô tìm kiếm có giao diện nhưng chưa trả kết quả. Global Search (gợi ý Đơn hàng / Sản phẩm / Khách hàng, "Xem tất cả kết quả") làm ở plan sau, khi `specs/` đã có UC. |
| Q2 | Mục "Tài khoản" dẫn tới đâu | **Trang chi tiết tài khoản của chính mình**, do Codex thiết kế, cho phép người dùng sửa thông tin tài khoản của mình **trừ email**. |
| Q3 | Chuông thông báo | **Vẫn hiển thị, bấm vào không làm gì.** |

## Context đã đọc

- `AGENTS.md`; `specs/business-requirements/BR-GIAIDOAN1.md` (BR-001, dòng 140–162); `specs/use-cases/identity/UC-07-edit-account.md` (v15); `UC-04`, `UC-05`.
- Layout: `app/modules/identity/templates/_layouts/portal.html` (Nhân viên, topbar "PORTAL NHÂN VIÊN" + Đổi mật khẩu + Đăng xuất), `_layouts/admin.html` (Admin, topbar breadcrumb + Đăng xuất), `app/modules/reporting/templates/reporting/_layout.html` (extends portal).
- Sidebar: `app/shared/web/templates/_employee/sidebar.html`, `_admin/sidebar.html` và CSS tương ứng trong `app/shared/static/css/_employee|_admin/sidebar.css` (mẫu: CSS scope theo id, token riêng).
- CSS: `app/modules/identity/css/portal.css` (token `--paper #f6f5ef`, `--lime #d7f25a`, `--ink #0b202b`, `--muted #52646d`, `--line #dde3df`, font Be Vietnam Pro / Barlow Condensed), `admin.css`.
- Storefront header `app/shared/web/templates/_storefront/header.html`: mẫu menu tài khoản bằng `<details class="store-account">`, icon macro `_storefront/icons.html` (đã có `search`, `user`, `logout`, `chevron`; **chưa có `bell`**).
- Identity: `facade.load_account_summary` (chỉ Khách hàng, quy tắc chữ viết tắt = chữ đầu của 2 từ cuối họ tên → "Nguyễn Minh Anh" = "MA"), `service/account.py` (`update_profile` khóa cứng `Role.CUSTOMER`, `active_actor`, `check_contacts`), `service/_rules.validate_profile(fields, role, include_email=False)`, `repository/session.renew_session` (một câu `UPDATE … RETURNING` đã join account + role), `router/account.py` (`/portal/password`), `_partials/logout.html`.
- `app/security/session.py`: portal gồm `/api/v1/identity/portal/*`, `/api/v1/catalog/staff/*`, reporting staff, `/admin`, inventory.

## Lệch spec phải chốt trước khi làm

**`[GD]` S1. Quyết định Q2 mâu thuẫn với spec hiện hành:**
- BR-001 (dòng 159): Nhân viên "không sửa, khóa hoặc mở khóa tài khoản nội bộ".
- UC-07 AC-9 / AC-19 / E6: Nhân viên gửi yêu cầu sửa hồ sơ Nhân viên/Admin → từ chối.
- UC-07 bước 4: Admin sửa được cả email (kể cả của chính mình) ở trang quản lý tài khoản; Q2 không đổi điều này, trang mới chỉ là lối tự phục vụ.

→ **Đề xuất**: cập nhật spec theo nội dung ở mục "Việc cần làm — 1. Spec" trước khi Codex viết code. Không đổi AC cũ ngoài việc thêm ngoại lệ "trừ hồ sơ của chính mình qua trang Tài khoản của tôi".

## Quyết định cần dev xác nhận (đề xuất sẵn)

- **`[GD]` D1. Nơi ghi luồng tự sửa trong spec**: thêm luồng **1c** vào UC-07 (v16) và các AC-21…AC-25, thêm một gạch đầu dòng vào BR-001. *Phương án khác*: tạo UC mới. Đề xuất UC-07 vì cùng bảng, cùng quy tắc kiểm tra và cùng màn hình portal.
- **`[GD]` D2. Nguồn họ tên/email cho header**: mở rộng `renew_session` để `RETURNING` thêm `account_name`, `account_email` (cùng câu SQL, **không thêm query**); `AuthenticatedSession` thêm 2 trường `display_name: str = field(default="", compare=False)` và `email: str = field(default="", compare=False)`. Mọi trang portal có sẵn dữ liệu, không phải gắn dependency vào từng route. Header tính chữ viết tắt từ `display_name` (rỗng thì lấy phần trước `@` của email). *Phương án khác*: thêm dependency `identity_facade.load_portal_account_summary` (thêm 1 query) gắn ở `include_router` trong `main.py` cho từng router staff. Phương án này rộng hơn, dễ sót route.
- **`[GD]` D3. Bỏ nội dung topbar cũ**: bỏ nhãn "PORTAL NHÂN VIÊN", link "Đổi mật khẩu" và nút "Đăng xuất" rời trên topbar Nhân viên; bỏ breadcrumb "Quản trị / …" trên topbar Admin (ảnh thiết kế không có). Đăng xuất chuyển vào menu người dùng.
- **`[GD]` D4. Ô tìm kiếm ở giai đoạn này**: `<form role="search">` không có `action`, input `type="search"` `name="q"` `placeholder="Tìm kiếm trên Sobie..."` `aria-label="Tìm kiếm trên Sobie"`, nhãn `<kbd>Ctrl</kbd> <kbd>K</kbd>`. `Ctrl+K` / `⌘+K` focus vào ô; Enter bị chặn (`preventDefault`), không gọi server, không hiện dropdown gợi ý. Plan Global Search sau sẽ gắn endpoint.
- **`[GD]` D5. Chuông**: `<button type="button" class="portal-header__bell" aria-label="Thông báo">` có icon `bell`, không có handler, không badge, không disabled (để giống hình, theo Q3).
- **`[GD]` D6. Đổi mật khẩu**: menu theo hình chỉ có 2 mục, nên link "Đổi mật khẩu" (`portal_password_form`) chuyển thành nút phụ trên trang Tài khoản của tôi. Sidebar Admin vẫn giữ mục Đổi mật khẩu như hiện tại.
- **`[GD]` D7. Trường được sửa trên trang Tài khoản của tôi**: họ tên, ngày sinh, số điện thoại, số nhà, phường/xã, tỉnh/thành phố (đúng `PROFILE_FIELDS` trừ `email`). Chỉ xem: mã tài khoản, vai trò, trạng thái, email. Họ tên và ngày sinh **bắt buộc** với Nhân viên/Admin (BR-001: ngày sinh bắt buộc với tài khoản nội bộ), dùng `validate_profile(fields, actor.role, include_email=False)`. Đổi họ tên/ngày sinh **không** đổi mã tài khoản (BR-001: mã chỉ đổi khi đổi vai trò). Không đổi vai trò, mật khẩu, không kết thúc phiên.
- **`[GD]` D8. URL và tên route**: `GET /api/v1/identity/portal/account` (`name="portal_account"`) và `POST` cùng đường dẫn (`name="portal_account_save"`), trong `app/modules/identity/router/account.py`, cho phép `Role.EMPLOYEE` và `Role.ADMIN`. Lưu xong thì PRG redirect `303` về `?saved=1`. Lỗi trả `400` và giữ giá trị đã nhập.
- **`[GD]` D9. Sidebar khi ở trang Tài khoản của tôi**: không mục nào sáng (`active_nav = 'account'`); mục "Tài khoản" trong menu header có `aria-current="page"`.
- **`[GD]` D10. Responsive**: ≤ 900px ẩn tên/email, chỉ còn avatar + mũi tên; ≤ 635px ẩn nhãn `Ctrl K`, ô tìm kiếm co theo chiều rộng còn lại.

## Đặc tả giao diện header (từ ảnh)

Partial mới `app/shared/web/templates/_portal/header.html`, include ở cả hai layout, nằm trong cột nội dung bên phải sidebar (giống vị trí `.portal-topbar` hiện tại):

```
<header class="portal-header" id="portal-header">
  <form class="portal-search" role="search">  [icon search] [input] [kbd Ctrl K]  </form>
  <button class="portal-header__bell">[icon bell]</button>
  <span class="portal-header__divider" aria-hidden="true"></span>
  <details class="portal-user">
    <summary> [avatar "MA"] [họ tên / email] [icon chevron] </summary>
    <div class="portal-user__menu">   (link/nút thường, không dùng role="menu")
      <a href="portal_account">[icon user] Tài khoản</a>
      <form method="post" action="portal_logout"><button>[icon logout] Đăng xuất</button></form>
    </div>
  </details>
</header>
```

- Nền trắng, viền dưới `1px solid #dde3df`, cao ~84px, padding ngang 30px (khớp `.content`).
- Ô tìm kiếm: chiếm phần lớn chiều rộng (`flex: 1`, `max-width` ~1040px), cao 48px, bo tròn 24px, viền `#c9d3d6`, icon kính lúp trái, nhãn `Ctrl K` phải trong khung viền mảnh bo 6px, chữ `--muted`. Focus: viền `--ink`, outline theo `:focus-visible` hiện có.
- Chuông: nút 44×44, icon nét 1.7 như bộ icon storefront.
- Vạch ngăn dọc 1px `--line` cao 40px.
- Avatar: tròn 52px, nền `--ink #0b202b`, chữ `--lime` đậm, font display (Barlow Condensed). Họ tên đậm 15px, email 13px `--muted`. Chevron xoay 180° khi mở.
- Menu: hộp trắng, bo 10px, đổ bóng nhẹ, viền `--line`, rộng ~360px, neo phải dưới khối người dùng. Mục cao ~64px, icon trái; giữa 2 mục có vạch `--line`; "Đăng xuất" màu đỏ `#9b2535` (đúng màu `status-locked` đang dùng).
- JS `app/static/js/portal-header.js`: `Ctrl/⌘+K` focus ô tìm kiếm; chặn submit; đóng `<details>` khi bấm ra ngoài hoặc nhấn `Esc` (trả focus về `summary`). Theo mẫu `storefront-menu.js`.
- CSS mới `app/shared/static/css/_portal/header.css`, scope dưới `#portal-header`, khai báo token riêng như `_employee/sidebar.css` (vì `admin.html` không nạp `portal.css`). Nạp ở cả hai layout. Xóa các rule `.portal-topbar` chỉ còn phục vụ topbar cũ trong `portal.css`/`admin.css` **chỉ khi** không còn template nào dùng class đó (Codex grep trước khi xóa).
- Layout Admin hiện không nạp font Be Vietnam Pro / Barlow Condensed: thêm cùng 3 thẻ `<link>` font như `portal.html` vào `admin.html` để header nhìn giống nhau `[GD]`.

## Việc cần làm

### 1. Spec (Claude viết sau khi dev duyệt, trước khi gọi Codex)

- `specs/business-requirements/BR-GIAIDOAN1.md` BR-001: thêm gạch đầu dòng "Nhân viên và Admin tự xem và sửa họ tên, ngày sinh, số điện thoại và địa chỉ của chính mình ở trang Tài khoản của tôi trong portal. Email chỉ xem; không đổi vai trò, mã tài khoản, mật khẩu hay trạng thái; không kết thúc phiên (đã chốt 11/12/2026)." Sửa dòng 159 thành "… không sửa, khóa hoặc mở khóa tài khoản nội bộ **khác**…".
- `specs/use-cases/identity/UC-07-edit-account.md` v16:
  - Actor/Trigger: thêm Nhân viên/Admin tự sửa hồ sơ của mình qua menu người dùng trên header.
  - **1c. Nhân viên hoặc Admin tự sửa hồ sơ của mình:** mở "Tài khoản" ở menu header → trang hiển thị mã, vai trò, trạng thái, email (chỉ xem) và biểu mẫu họ tên, ngày sinh, số điện thoại, địa chỉ. Kiểm tra dữ liệu (họ tên, ngày sinh bắt buộc) và số điện thoại trùng, lưu trong một transaction. Không đổi email, vai trò, mã, mật khẩu, trạng thái; không kết thúc phiên.
  - E6 / AC-9 / AC-19: thêm "trừ hồ sơ của chính mình qua luồng 1c".
  - AC mới:
    - **AC-21** Nhân viên tự sửa hồ sơ: sửa họ tên, số điện thoại hợp lệ → lưu, báo "Đã lưu thông tin tài khoản."; email, mã, vai trò, mật khẩu, phiên giữ nguyên.
    - **AC-22** Admin tự sửa hồ sơ: như AC-21 với Admin.
    - **AC-23** Email không sửa được: trang hiển thị email chỉ xem; nếu request gửi kèm `email` thì email trong DB giữ nguyên.
    - **AC-24** Dữ liệu không hợp lệ hoặc số điện thoại trùng: báo lỗi tại trường, giữ nội dung đã nhập, không lưu, status 400.
    - **AC-25** Chỉ sửa được tài khoản của chính mình: khóa tài khoản lấy từ phiên, không từ request; gửi `account_key`/`role` trong form bị bỏ qua; Khách hàng hoặc chưa đăng nhập không vào được trang (401/403 theo cơ chế portal hiện có).
  - History: `v16 (2026-12-11)`.

### 2. Code (Codex)

| File | Thay đổi |
|---|---|
| `app/modules/identity/schemas.py` | `AuthenticatedSession` thêm `display_name`, `email` (D2, `compare=False`, mặc định `""`). |
| `app/modules/identity/repository/session.py` | `renew_session`: thêm scalar subquery tên + email của account vào `RETURNING`, dựng `AuthenticatedSession` đủ 5 trường. |
| `app/modules/identity/service/account.py` | Thêm `update_own_portal_profile(actor, fields)`: `validate_profile(fields, actor.role, include_email=False)`, `active_actor(..., (Role.EMPLOYEE, Role.ADMIN))`, `check_contacts`, `sqlmodel_update`, `save_account` trong một `transaction`; map `IntegrityError` như `update_profile`. Không sửa `update_profile` (UC-04). |
| `app/modules/identity/router/account.py` | `GET`/`POST /portal/account` (D8), dependency cho phép EMPLOYEE + ADMIN (`require_roles(Role.EMPLOYEE, Role.ADMIN, login_route="portal_login")`, theo cách `/portal/password` đang khai báo). Router chỉ gọi service. |
| `app/modules/identity/templates/account/portal_account.html` (mới) | Extends layout theo vai trò (mẫu `account/password.html`). Tiêu đề trang theo mẫu `.page-heading` (eyebrow "TÀI KHOẢN", h1 "Tài khoản của tôi"), panel chỉ đọc (`.profile-details`: Mã, Vai trò, Trạng thái, Email), form `.identity-form` với các trường D7, nút "Lưu" (`.button-primary`), nút phụ "Đổi mật khẩu" (D6), thông báo `role="status"` khi `saved`, lỗi `role="alert"` tại trường. |
| `app/shared/web/templates/_portal/header.html` (mới) | Header theo mục đặc tả. Lấy `request.state.auth_session.display_name/email`. |
| `app/shared/web/templates/_storefront/icons.html` | Thêm icon `bell`. |
| `app/shared/static/css/_portal/header.css` (mới) | CSS header. |
| `app/static/js/portal-header.js` (mới) | Ctrl/⌘K, chặn submit, đóng menu. |
| `app/modules/identity/templates/_layouts/portal.html` | Thay `<header class="portal-topbar">…</header>` bằng include partial; nạp CSS + JS mới. |
| `app/modules/identity/templates/_layouts/admin.html` | Như trên; thêm link font (mục đặc tả). |
| `app/modules/identity/css/portal.css`, `admin.css` | Gỡ rule topbar không còn dùng (sau khi grep). |
| `docs/sequence/identity/get-portal-account.md`, `post-portal-account.md` (mới) | Sơ đồ sequence cho 2 endpoint (AGENTS.md §5), theo mẫu `post-account-profile.md`. |
| `specs/...` | Đã làm ở bước 1, Codex không sửa. |

Không đổi DB schema, `init.sql`, `seed.sql`, dependency.

### Quy ước comment UC — hàm được comment (đích danh)

- `router/account.py::portal_account` — `# UC-07 Sửa tài khoản — 1c (specs/use-cases/identity/UC-07-edit-account.md)`
- `router/account.py::save_portal_account` — `# UC-07 Sửa tài khoản — 1c, E1, E2 (…)`
- `service/account.py::AccountService.update_own_portal_profile` — `# UC-07 Sửa tài khoản — 1c, E1, E2, E5 (…)`

Không comment UC vào header partial, JS, CSS hay `renew_session`.

### 3. Test ↔ AC

File: `tests/identity/test_uc07_edit_account.py` (thêm vào file sẵn có).

| AC | Test | Assert |
|---|---|---|
| AC-21 | `test_uc07_ac21_employee_updates_own_profile` | POST hợp lệ → 303 `?saved=1`; DB có họ tên/SĐT mới; email, `account_id`, vai trò, hash mật khẩu không đổi; phiên cũ vẫn dùng được (GET trang trả 200). |
| AC-22 | `test_uc07_ac22_admin_updates_own_profile` | Như AC-21 với Admin. |
| AC-23 | `test_uc07_ac23_own_profile_email_readonly` | GET: input email có `readonly`, không có `name="email"`; POST kèm `email=khac@…` → email trong DB giữ nguyên. |
| AC-24 | `test_uc07_ac24_own_profile_validation_and_duplicate_phone` | Thiếu ngày sinh → 400, lỗi tại trường, giá trị đã nhập còn trong HTML, DB không đổi; SĐT trùng tài khoản khác → 400, DB không đổi. |
| AC-25 | `test_uc07_ac25_own_profile_only_self` | POST kèm `account_key` của người khác → chỉ tài khoản của phiên bị sửa; phiên Khách hàng / không phiên vào `/portal/account` bị từ chối. |

Rà test cũ bị ảnh hưởng và sửa theo AC (không theo code): UC-05 (link Đổi mật khẩu đã rời topbar), UC-03 (nút Đăng xuất portal nằm trong menu), UC-07 AC-20, test layout reporting nếu assert topbar cũ. Test bằng `AuthenticatedSession(...)` 3 tham số vẫn phải chạy (D2 có mặc định).

Kiểm chứng header (không có AC) đặt ở `.artifact/portal-header/`: render một trang Nhân viên và một trang Admin, assert có `#portal-header`, ô tìm kiếm, nút chuông, chữ viết tắt "MA" cho tên "Nguyễn Minh Anh", link Tài khoản tới `portal_account`, form Đăng xuất POST `portal_logout`.

### 4. Kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests/identity/test_uc07_edit_account.py
poetry run pytest -q -p no:cacheprovider tests
```

Cần `UC01_TEST_DATABASE_URL` trỏ DB `uc01test`. Baseline 07/12/2026: 413 pass, 31 skip, 10 lỗi môi trường (6 ca UC-03 logout, 4 ca UC-17). Đạt khi: AC-21…AC-25 pass; không có lỗi mới so với baseline.

Claude kiểm thêm trên app dev (`sobie-web`, cổng 8000) bằng browser pane: đăng nhập Nhân viên và Admin, chụp header so với ảnh, thử `Ctrl+K`, mở/đóng menu (click ngoài, Esc), Đăng xuất, trang Tài khoản của tôi (lưu thành công, lỗi SĐT trùng), viewport 375px.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. **Không dùng skill superpowers và gitnexus.**
- Không commit, không push, không migration, không động DB/Docker/`infra/`/seed, không đổi `pyproject.toml`/`poetry.lock`.
- Chỉ sửa file trong bảng ở mục 2 và test ở mục 3. Buộc phải sửa file khác thì báo lý do.
- Giữ 3 tầng Route → Service → Repository; module khác không import `service`/`repository` của identity (header chỉ đọc `request.state`).
- Không sửa test đang fail sẵn ngoài phạm vi (theo baseline).
- Báo: file đã sửa, kết quả thực tế từng lệnh kiểm chứng, điểm lệch plan. Không sửa mục "Kết quả" của plan.

## Ngoài phạm vi

- Global Search: endpoint gợi ý, phân nhóm kết quả, quyền theo vai trò, trang "Xem tất cả kết quả". Làm plan riêng khi có UC.
- Thông báo trong ứng dụng (chuông chỉ là nút trống).
- Tiêu đề trang "QUẢN LÝ CỬA HÀNG / Tổng quan" và các thẻ dashboard trong ảnh: đã thuộc UC-37, không đổi.

## Message commit đề xuất

`feat(UC-07): header portal dùng chung và trang Tài khoản của tôi cho Nhân viên/Admin`

## Câu hỏi mở `[GD]`

S1, D1–D10 ở trên; thêm font cho `admin.html`.

## Kết quả

Thực thi 11/12/2026: Codex viết code (phiên 1). Phiên này bị dừng khi đang chạy toàn bộ `tests/`, vì dev chỉ yêu cầu chạy test liên quan. Codex phiên 2 chỉ chạy các test liên quan. Sau đó Claude kiểm chứng và sửa nhỏ.

### File

- Spec: `specs/use-cases/identity/UC-07-edit-account.md` (v16: 1c, AC-21…AC-25, E6/AC-9/AC-19), `specs/business-requirements/BR-GIAIDOAN1.md` (BR-001, v58).
- Code: `identity/schemas.py`, `identity/repository/session.py`, `identity/service/account.py`, `identity/router/account.py`, `identity/templates/account/portal_account.html` (mới), `identity/templates/_layouts/portal.html`, `_layouts/admin.html`, `identity/css/portal.css`, `identity/css/admin.css`, `shared/web/templates/_portal/header.html` (mới), `shared/static/css/_portal/header.css` (mới), `shared/web/templates/_storefront/icons.html` (thêm `bell`), `static/js/portal-header.js` (mới).
- Sequence: `docs/sequence/identity/get-portal-account.md`, `post-portal-account.md` (mới). `docs/.gitignore` chặn `*`, nên khi commit phải `git add -f`, giống các sơ đồ đang được theo dõi.
- Test: `tests/identity/test_uc07_edit_account.py` (AC-21…AC-25). Kiểm chứng header: `.artifact/portal-header/` (8 test, ảnh chụp trong `screenshots/`).

### Claude sửa sau khi kiểm chứng

- AC-23: trang hiện email bằng ô `input readonly`, trái với AC "không có ô nhập email". Test do Codex viết lại assert đúng ô input đó, tức là assert theo code. Claude sửa template thành `<dd id="account-email">` và sửa test để assert không có input email (theo `name`/`type`) và email hiện dạng chữ. Gỡ 3 rule CSS chỉ phục vụ ô email đó.
- `portal-header.js`: bấm ra ngoài menu không còn kéo focus về `summary` (trước đây con trỏ bị kéo khỏi ô mà người dùng vừa bấm).

### Kết quả test (DB `uc01test`, chỉ phạm vi liên quan)

| Lệnh | Pass | Fail | Skip | Error |
|---|---:|---:|---:|---:|
| `tests/identity/test_uc07_edit_account.py` + `.artifact/portal-header` (Claude chạy lại sau khi sửa) | 38 | 0 | 0 | 0 |
| `tests/identity` (Codex phiên 2) | 135 | 0 | 1 | 6 |
| `tests/reporting`, `shopping/test_uc18_header_count.py`, `catalog/test_uc14_create_product.py`, `ordering/test_uc23_confirm_order.py`, `promotion/test_uc28_29_30_31_promotion.py`, `inventory/test_uc39_size_only.py` (Codex phiên 2) | 104 | 0 | 34 | 0 |

6 error đều là `test_uc03_logout.py`, lỗi môi trường đã có trong baseline (DB của app phải trỏ `uc01test`). 34 skip: các ca reporting cần DB riêng nên chưa được kiểm chứng. Không chạy lại toàn bộ `tests/` theo yêu cầu dev.

| AC | Test | Kết quả |
|---|---|---|
| AC-21 | `test_uc07_ac21_employee_updates_own_profile` | pass |
| AC-22 | `test_uc07_ac22_admin_updates_own_profile` | pass |
| AC-23 | `test_uc07_ac23_own_profile_email_readonly` (employee, admin) | pass |
| AC-24 | `test_uc07_ac24_own_profile_validation_and_duplicate_phone` (employee, admin) | pass |
| AC-25 | `test_uc07_ac25_own_profile_only_self` | pass |

### Kiểm chứng trên app dev (cổng 8002, tài khoản seed)

Header hiển thị ở cả hai portal. Menu mở/đóng được (Esc trả focus về nút mở menu). `Ctrl+K` đưa con trỏ vào ô tìm kiếm. Đăng xuất qua menu chạy được. Trang Tài khoản của tôi: lưu báo "Đã lưu thông tin tài khoản.", số điện thoại trùng trả 400 và báo lỗi tại trường. Ở 375px header chỉ còn avatar. Lần thử lưu thành công gửi lại đúng dữ liệu cũ nên DB dev không đổi.

### Giới hạn còn lại

- Rule `.portal-topbar` trong `app/static/css/catalog-staff.css` và `ordering-staff.css` không còn template nào dùng, nhưng nằm ngoài danh sách file của plan nên chưa gỡ.
- Portal Admin vẫn dùng font tiêu đề riêng của `admin.css` (khác portal Nhân viên); trước đây cũng vậy.
- Header không cố định khi cuộn trang (plan không yêu cầu).
