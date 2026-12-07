# Bỏ chế độ CATALOG_DEMO và sửa test promotion sau khi gộp main

Dev đã duyệt 07/12/2026 ("Duyệt, gọi Codex").

## Bối cảnh

Nhánh `feature/uc17-taxonomy-two-pane` (UC-17 Danh mục/Bộ sưu tập hai khung + HTMX) đã gộp `origin/main` (merge commit `0835c9a`, không xung đột). Codex chạy toàn bộ `tests/` trên mã đã gộp: 346 passed, 28 failed, 69 errors, 31 skipped. Nguyên nhân đều có sẵn trên `main`, không do nhánh UC-17:

1. Commit `41c041d chore: update env variable` trên `main` xóa `CATALOG_DEMO` khỏi `Settings` và `.env.example`, nhưng `main` vẫn đọc `Config.CATALOG_DEMO` ở `app/modules/catalog/staff_router.py` (dòng 51 trong `_render`, dòng 92 trong dependency `employee`) và 18 chỗ `monkeypatch.setattr(Config, "CATALOG_DEMO", True)` trong 4 file test. Hệ quả: **mọi trang catalog nhân viên trên `main` hiện trả 500** (`AttributeError`) và 85 test catalog + 1 test inventory (`test_uc34_ac16`) fail/error.
2. Commit `358f709` trên `main` chuyển CSS inline của trang khuyến mãi sang `app/static/css/promotion-admin.css`, nhưng `test_uc28_29_30_ac2_admin_template_has_confirmation_and_no_edit` vẫn tìm chuỗi CSS trong HTML.
3. 5 test trình duyệt UC-13 fail vì Edge không tải được HTMX từ CDN khi chạy test — lỗi môi trường đã biết, **ngoài phạm vi**.

## Quyết định đã chốt (dev, 07/12/2026)

- F1. **Bỏ hẳn chế độ demo** theo ý commit `41c041d`: trang catalog nhân viên luôn bắt đăng nhập vai trò Nhân viên. Không khôi phục `CATALOG_DEMO`.
- F2. Sửa test promotion trong lượt này, theo plan được duyệt.

## Việc cần làm

### 1. Code catalog

| File | Thay đổi |
|---|---|
| `app/modules/catalog/staff_router.py` | `employee()` luôn `await _require_employee(request)`; bỏ khóa `"demo"` khỏi context trong `_render`. Bỏ import `Config` nếu không còn dùng. |
| `app/modules/catalog/templates/staff/_feedback.html` | Xóa dòng nhãn "Bản demo · Không cần đăng nhập" (`{% if demo %}…`). |
| `app/static/css/catalog-staff.css` | Xóa các quy tắc không còn dùng `.demo-label`, `.demo-details`, `.demo-details summary`, `.demo-details p` (đã kiểm: không template nào dùng). |

### 2. Test catalog dùng phiên Nhân viên thật thay cho demo

- `tests/conftest.py`: thêm vào fixture `pr25` helper `staff_client()` theo mẫu `tests/inventory/conftest.py::staff_client` — tạo một tài khoản vai trò `employee` (băm mật khẩu bằng pgcrypto như `customer()`), tạo `identity.session` và đặt cookie `portal_session`; dọn tài khoản/phiên qua `cleanup`. Chỉ thêm, không đổi helper sẵn có.
- 4 file: `tests/catalog/test_uc11_product_list_cache.py`, `tests/catalog/test_uc14_create_product.py`, `tests/catalog/test_uc17_collection_banner.py`, `tests/catalog/test_uc17_taxonomy.py` — xóa mọi `monkeypatch.setattr(Config, "CATALOG_DEMO", True)` (và import `Config` nếu thừa); chỗ đang dùng `pr25.client()` để gọi `/api/v1/catalog/staff/...` đổi sang `pr25.staff_client()`. Ca nào cố ý gọi khi chưa đăng nhập (kiểm tra 401/redirect) giữ client không phiên. Không làm yếu assert; tên và comment AC giữ nguyên.
- Không sửa `tests/inventory/` (ca `test_uc34_ac16` tự hết lỗi khi router không còn đọc `CATALOG_DEMO`).

### 3. Test promotion

- `tests/promotion/test_uc28_29_30_31_promotion.py::test_uc28_29_30_ac2_admin_template_has_confirmation_and_no_edit`: thay `assert "label[hidden],[hidden]{display:none!important}" in response.text` bằng hai assert — HTML có `<link>` tới `promotion-admin.css`, và nội dung `app/static/css/promotion-admin.css` chứa `label[hidden],[hidden]{display:none!important}`. Giữ nguyên các assert còn lại.

### 4. Tài liệu

- `docs/catalog-demo.md`: bỏ hướng dẫn `CATALOG_DEMO=true`; ghi truy cập bằng tài khoản Nhân viên seed (README đã liệt kê).
- 16 sơ đồ trong `docs/sequence/catalog/` có nhánh "khi CATALOG_DEMO tắt": bỏ cụm điều kiện, giữ nhánh thiếu phiên/sai vai trò vô điều kiện (AGENTS.md §5: logic endpoint đổi thì cập nhật sequence).

## Ràng buộc cho Codex

- Không commit, push, đổi nhánh; không động DB/Docker, `infra/`, `.env`, dependency. Không dùng skill superpowers/gitnexus.
- Chỉ sửa file liệt kê ở trên; buộc sửa file khác thì báo lý do.
- Không sửa test UC-13 trình duyệt và 6 ca UC-03 môi trường.

## Kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog tests/inventory tests/promotion
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: không còn lỗi `CATALOG_DEMO`; test promotion ac2 pass; toàn bộ `tests/` chỉ còn 6 lỗi UC-03 môi trường và (nếu Edge vẫn chặn CDN) 5 ca UC-13 trình duyệt. Claude mở lại trang Danh mục/Bộ sưu tập trên app dev để chắc chắn không còn 500 và vẫn bắt đăng nhập.

Commit đề xuất: `fix(catalog): bỏ chế độ CATALOG_DEMO, test dùng phiên Nhân viên; sửa test CSS khuyến mãi`

Sau khi đạt: push `feature/uc17-taxonomy-two-pane`, tạo PR vào `main` và merge (dev đã yêu cầu).

## Kết quả

Codex thực thi 07/12/2026, Claude kiểm chứng cùng ngày.

- 26 file: `staff_router.py`, `_feedback.html`, `catalog-staff.css`, `tests/conftest.py` (thêm `pr25.staff_client()`), 4 file test catalog, test promotion, `docs/catalog-demo.md`, 16 sơ đồ `docs/sequence/catalog/`. `git grep CATALOG_DEMO -- app tests docs/sequence docs/catalog-demo.md` rỗng. Không assert nào bị xóa.
- `pytest tests` (Claude chạy lại): **437 passed, 31 skipped, 6 errors** — chỉ còn 6 ca UC-03 môi trường. UC-13 trình duyệt pass ở lượt này (lượt Codex chạy có 5 ca fail do CDN).
- Trang thật (app dev, port tạm): chưa đăng nhập → chuyển `/api/v1/identity/portal/login`; đăng nhập Nhân viên seed → Sản phẩm, Danh mục, Bộ sưu tập đều 200, không còn nhãn "Bản demo".
- Phát hiện thêm: commit `41c041d` cũng bỏ giá trị mặc định của `TOP_SELLERS_JOB_ENABLED`, nên `.env` cục bộ thiếu biến này thì app không khởi động (test không bị vì conftest đặt sẵn). Dev cần thêm `TOP_SELLERS_JOB_ENABLED=true` vào `.env` (đã có trong `.env.example`).
