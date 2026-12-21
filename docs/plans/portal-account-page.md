# Thiết kế lại trang Tài khoản của tôi (Nhân viên + Admin)

Dev yêu cầu 11/12/2026, kèm ảnh thiết kế "Hồ sơ tài khoản"; làm trên nhánh `feat/portal-header`, giao Codex thực thi, **chỉ chạy test liên quan**. Tiếp nối `docs/plans/portal-header.md` (UC-07 luồng 1c, AC-21…AC-25).

## Phạm vi

Chỉ đổi **giao diện** trang `GET/POST /api/v1/identity/portal/account` (`identity/account/portal_account.html`). Route, service, quy tắc kiểm tra, status code, redirect `?saved=1` giữ nguyên, nên **không đổi sơ đồ sequence** và không đổi spec.

## Bố cục theo ảnh

Trang dùng chung cho cả layout Nhân viên (`portal.html`) và Admin (`admin.html`); header portal giữ nguyên.

1. **Đầu trang**: breadcrumb `Tài khoản / Hồ sơ tài khoản` (mục cuối đậm, `aria-current="page"`, `<nav aria-label="Đường dẫn">`). Tiêu đề h1 `HỒ SƠ TÀI KHOẢN`: font display Barlow Condensed, chữ hoa, đậm. Bên dưới có vạch ngang `--line`.
2. **Lưới 2 cột** (trái ~285px, phải phần còn lại, khoảng cách ~22px). Dưới 900px thì xếp thành 1 cột.
3. **Cột trái, thẻ định danh** (nền `#0b202b`, chữ trắng, bo 10px):
   - Avatar tròn viền lime nhạt, chữ viết tắt màu lime (cùng quy tắc chữ viết tắt với header: chữ đầu của 2 từ cuối họ tên, rỗng thì lấy phần trước `@` của email).
   - Họ tên (đậm).
   - Dòng phụ: `Nhân viên SOBIE` / `Admin SOBIE` theo vai trò.
   - Vạch ngăn.
   - Hàng `Mã tài khoản` ↔ mã thật (`account.code`, ví dụ `NV-NHANVIENDEMO-19990101-0001`, cho xuống dòng hoặc `overflow-wrap:anywhere`), kèm icon khóa.
   - **`[GD]` G1**: thêm hàng `Trạng thái` ↔ `Hoạt động`. Ảnh không có hàng này, nhưng UC-07 1c yêu cầu trang hiển thị trạng thái. Giữ để khớp spec mà không phải sửa spec.
4. **Cột trái, thẻ điều hướng** (nền trắng, viền `--line`, bo 10px):
   - `Hồ sơ tài khoản`: icon user, chevron phải, **đang chọn**: nền lime nhạt `#ecf7c4`, đậm, `aria-current="page"`, link tới `portal_account`.
   - `Đổi mật khẩu`: icon khóa, chevron, link tới `portal_password_form`.
   - Vạch ngăn.
   - `Đăng xuất`: icon logout, là `<form method="post" action="portal_logout"><button>`.
5. **Cột phải, thẻ "Chỉnh sửa thông tin"** (trắng, viền, bo 10px):
   - Tiêu đề h2 `Chỉnh sửa thông tin` (font display), vạch ngăn dưới tiêu đề.
   - Mỗi trường là một hàng 2 cột: nhãn trái (~190px, đậm 600, `--muted` đậm) và ô nhập phải. Giữa các hàng có vạch `--line`. Thứ tự: Họ và tên, Ngày sinh (`type="date"`), Email, Số điện thoại, Số nhà, tên đường, Phường/xã, Tỉnh/thành phố.
   - **Nhãn hiển thị trên trang này** (ghi đè riêng trong template hoặc router, **không sửa `PROFILE_FIELDS`** vì trang khác đang dùng): `name` → "Họ và tên", `house_number` → "Số nhà, tên đường". Các nhãn khác giữ nguyên. `maxlength` vẫn lấy từ `PROFILE_FIELDS`.
   - **Email**: KHÔNG dùng `<input>` (UC-07 AC-23 "không có ô nhập email"). Dùng phần tử `id="account-email"` (ví dụ `<div class="readonly-box" id="account-email">`), nội dung đúng là email. Kiểu dáng giống ô bị khóa: nền xám `#eef1f2`, viền, icon khóa bên cạnh email. Dưới đó là dòng gợi ý in nghiêng `--muted` "Email đăng nhập không thể thay đổi." (`id="account-email-hint"`).
   - Lỗi theo trường: giữ cơ chế hiện có (`aria-invalid`, `aria-describedby`, `<p role="alert">` dưới ô nhập, trong cột phải).
   - **Chân thẻ**: vạch ngăn, căn phải: nút `Hủy` (viền, nền trắng, là link `<a>` về `portal_account` để bỏ thay đổi chưa lưu) và nút `Lưu thay đổi` (nền lime, icon check, `type="submit"`).
6. **Thông báo lưu thành công** "Đã lưu thông tin tài khoản." (`role="status"`, khung xanh như hiện tại) đặt trên lưới 2 cột, dưới vạch ngang. Lỗi chung không gắn trường (nếu có) hiện ở cùng vị trí, dạng `role="alert"`.
7. Bỏ nút "Đổi mật khẩu" cũ dưới form, vì đã có trong thẻ điều hướng.

## File

| File | Thay đổi |
|---|---|
| `app/modules/identity/templates/account/portal_account.html` | Viết lại theo bố cục trên. Giữ `extends` theo vai trò, `active_nav='account'`, form POST tới `portal_account_save`, các input `id`/`name` theo khóa của `PROFILE_FIELDS`. |
| `app/modules/identity/css/portal-account.css` (mới) | CSS riêng cho trang, scope dưới `.account-profile` (class bọc ngoài cùng của trang). Khai báo token riêng (như `_portal/header.css`) để chạy được cả với `portal.css` lẫn `admin.css`. Nạp qua `{% block head %}{{ super() }}…{% endblock %}` trong template. |
| `app/modules/identity/router/account.py` | Chỉ khi cần: truyền nhãn ghi đè hoặc nhãn vai trò sang template. Không đổi logic. |
| `app/shared/web/templates/_storefront/icons.html` | Thêm icon `check` nếu chưa đủ (đã có `user`, `lock`, `logout`, `chevron`, `calendar`, `check`; chỉ thêm khi thiếu). |
| `app/modules/identity/css/portal.css`, `admin.css` | Gỡ rule chỉ còn phục vụ trang cũ (`.identity-form .actions`, `.admin-shell .profile-details…`, `.admin-shell .identity-form .actions`) **nếu** grep cho thấy không còn template nào dùng. |
| `tests/identity/test_uc07_edit_account.py` | AC-23: đổi assert chuỗi `<dd id="account-email">…</dd>` thành assert phần tử có `id="account-email"` chứa đúng email, vẫn không có input `name="email"`/`type="email"`. Các AC khác chỉ sửa nếu chúng bám vào markup cũ; giữ đúng ý AC, không làm yếu assert. |
| `.artifact/portal-header/test_header.py` | Cập nhật nếu bám markup cũ; thêm kiểm chứng: breadcrumb, h1, thẻ định danh có mã và vai trò, nav có `aria-current` ở Hồ sơ tài khoản, form Đăng xuất POST `portal_logout`, nút Hủy và Lưu thay đổi. |

## Test liên quan (chỉ chạy các lệnh này)

```
poetry run pytest -q -p no:cacheprovider tests/identity/test_uc07_edit_account.py tests/identity/test_uc05_password.py
poetry run pytest -q -p no:cacheprovider .artifact/portal-header
```

Cần `UC01_TEST_DATABASE_URL` (lấy từ `DATABASE_URL` trong `.env`, đổi `postgresql+asyncpg://` thành `postgresql://` và `/sobieDB` thành `/uc01test`). Không chạy toàn bộ `tests/`.

Claude kiểm chứng thêm trên app dev: chụp trang ở 1440px (Nhân viên, Admin), trạng thái lỗi trùng số điện thoại, lưu thành công và màn hình 375px.

## Ràng buộc cho Codex

Như `docs/plans/portal-header.md`: không dùng skill superpowers/gitnexus; không commit/push; không đụng DB/infra/dependency/spec; 3 tầng; chỉ sửa file trong bảng trên (sửa file khác thì báo lý do). Không thêm comment UC mới (các comment UC sẵn có trong router/service giữ nguyên).

## Câu hỏi mở `[GD]`

- G1: giữ hàng Trạng thái trong thẻ định danh (ảnh không có, spec có).
- G2: trang Đổi mật khẩu (`/portal/password`) **chưa** chuyển sang bố cục 2 cột này. Trong ảnh, "Đổi mật khẩu" là một mục của thẻ điều hướng, nên để thống nhất có thể làm tiếp ở bước sau nếu dev muốn.
- G3: "Hủy" là link tải lại trang (bỏ thay đổi chưa lưu), không hỏi xác nhận.

## Kết quả

Thực thi 11/12/2026: Codex viết theo plan (giữ G1–G3), Claude kiểm chứng và chỉnh CSS.

- File: `identity/templates/account/portal_account.html` (viết lại), `identity/css/portal-account.css` (mới), `identity/css/portal.css`, `identity/css/admin.css` (gỡ rule `.actions` không còn dùng), `tests/identity/test_uc07_edit_account.py` (AC-23 kiểm phần tử `id="account-email"` không phải input, chứa đúng email). Router/service/spec/sequence không đổi.
- Claude chỉnh sau kiểm chứng:
  - Thẻ định danh chuyển sang dạng ngang như ảnh (avatar trái; họ tên và vai trò phải). Trước đó Codex dựng thẻ xếp dọc, căn giữa.
  - Mã tài khoản đặt trên dòng riêng, chữ 12px, để mã dài vẫn vừa 1 dòng.
  - `.artifact/portal-header/verify-header.cjs` sửa cho khớp hành vi đã chốt trước đó: bấm ra ngoài menu chỉ đóng menu, không kéo focus.
- Test (chỉ phạm vi liên quan, DB `uc01test`):
  - `tests/identity/test_uc07_edit_account.py tests/identity/test_uc05_password.py`: 39 pass (Codex chạy).
  - `.artifact/portal-header`: 8 pass (Claude chạy lại).
  - Sau đó chỉ đổi CSS.
- App dev (cổng 8002, tài khoản seed): đã chụp trang Nhân viên và Admin ở 1440px, lỗi trùng số điện thoại (400, báo tại trường), Hủy (trả về giá trị đã lưu), Lưu thay đổi (thông báo thành công, gửi lại dữ liệu cũ nên DB không đổi), 375px (1 cột, không tràn ngang). Nút Đăng xuất trong thẻ điều hướng chuyển về trang đăng nhập portal. Ảnh ở `.artifact/portal-header/screenshots/account-page/`.
- Còn mở: G2 (trang Đổi mật khẩu chưa theo bố cục 2 cột).
