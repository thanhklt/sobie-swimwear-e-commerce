# Plan: Bỏ chức năng "Thử tính ưu đãi" khỏi PR #36, chuyển sang giai đoạn 2

> Trạng thái: **dev đã duyệt 05/12/2026 (chat)**: Q1 → (c) giao Codex thực thi; Q2 → (a) phần spec để cùng nhánh PR;
> Q3 → có (giữ nguyên hoa/thường của mã voucher, mục D); Q4 → có (sửa facade, mục E); Q5 → dev cập nhật Drive sau.
> Codex làm trong worktree `.claude/worktrees/pr36-promotion` (nhánh `feature/promotion`), không đụng checkout `main`.
> Mọi commit, push và việc sửa mô tả PR trên GitHub (mục C) vẫn chờ dev cho phép từng bước.
> PR: https://github.com/thanhklt/sobie-swimwear-e-commerce/pull/36, nhánh `feature/promotion` (cùng repo, tác giả aka-hokunn),
> đầu nhánh `60553db`, tạo từ `d5e2e13`, đang chậm `main` 10 commit, merge thử không có conflict.
> Không dùng skill superpowers và gitnexus khi thực thi plan này (AGENTS.md §1).

## Bối cảnh

- Dev chốt ngày 05/12/2026: công cụ cho Nhân viên tính thử mức giảm đơn hàng trên portal sẽ **làm ở giai đoạn 2**. Giai đoạn 1 không có chức năng này.
- PR #36 thêm chức năng này mà không có trong spec: UC-31 chỉ có tác nhân Hệ thống và Khách hàng.
- Phần tính giảm giá dùng ở checkout (`quote_order_discount`, `confirm_order_discount`, `schemas.DiscountQuote`) **giữ nguyên**. Chỉ gỡ lớp vỏ dành cho Nhân viên.

## Goal

1. Không còn endpoint `POST /admin/promotions/quote-preview`, không còn thanh "Thử tính ưu đãi cho đơn hàng" trên `/admin/promotions`.
2. Không để lại code chết: hàm service, schema, JS, CSS, sơ đồ sequence chỉ phục vụ chức năng này đều được xoá.
3. Spec ghi rõ chức năng này thuộc giai đoạn 2.
4. Checkout và các luồng UC-28, UC-29, UC-30 không đổi hành vi. Test giữ nguyên mốc.

## Thay đổi

### A. Code trên nhánh `feature/promotion` (số dòng theo `60553db`)

| # | File | Thay đổi |
|---|---|---|
| A1 | `app/modules/promotion/router.py` | Xoá route `promotion_quote_preview` (dòng 163–184). |
| A2 | `app/modules/promotion/service.py` | Xoá hàm `quote_preview_for_employee` (dòng 568–595). **Giữ** `quote_order_discount`, `_parse_strict_int`, `_format_vnd_plain` vì các hàm khác còn dùng. |
| A3 | `app/modules/promotion/schemas.py` | Xoá lớp `QuotePreviewInput` (dòng 108–112). **Giữ** `DiscountQuote` vì `quote_order_discount` dùng cho checkout. |
| A4 | `app/modules/promotion/templates/promotions.html` | Xoá khối `<!-- TÍNH THỬ ƯU ĐÃI ĐƠN HÀNG -->` (`<section class="quote-banner">`, dòng 353–383). Xoá khối JS `// Tính thử ưu đãi đơn hàng` (từ dòng 838 đến hết listener `quoteForm`), gồm cả hàm `money` vì chỉ khối này dùng. |
| A5 | `app/static/css/promotion.css` | Xoá các rule `.quote-*` (từ comment `/* Bottom Dark Quote Simulator Banner (UC-31) */` đến hết `.quote-error`, dòng ~764–891). Trong media query (dòng ~1104–1118), chỉ bỏ selector `.quote-banner__row`, rule `.quote-grid` và selector `.quote-banner__form`; giữ nguyên các selector khác trong cùng nhóm. |
| A6 | `docs/sequence/UC31-quote-preview.md` | Xoá file, vì endpoint không còn (AGENTS.md §5: mỗi endpoint một sơ đồ). |
| A7 | `tests/promotion/test_uc28_29_30_31_promotion.py` | Bỏ 2 assertion `"Thử tính ưu đãi cho đơn hàng" in response.text` và `"/admin/promotions/quote-preview" in response.text` (dòng 384–385). Không thêm test mới, vì không có AC nào cho chức năng giai đoạn 2 (AGENTS.md §4). |

### B. Ghi chức năng vào giai đoạn 2 (sửa trên `main`, nhánh riêng hoặc cùng nhánh PR, xem Q2)

| # | File | Thay đổi |
|---|---|---|
| B1 | `specs/business-requirements/BR-GIAIDOAN1.md` | Mục **Out of Scope**, thêm dòng: "Công cụ tính thử ưu đãi đơn hàng cho Nhân viên trên portal quản lý khuyến mãi — làm ở giai đoạn 2 (đã chốt 05/12/2026)". Thêm lịch sử `v48 (2026-12-05)`. |
| B2 | `specs/use-cases/promotion/UC-31-calculate-order-discount.md` | Mục **Quyết định đã chốt**, thêm dòng: "Giai đoạn 1 chỉ tính mức giảm cho Khách hàng ở ngăn giỏ và checkout. Công cụ tính thử cho Nhân viên làm ở giai đoạn 2 (đã chốt 05/12/2026)". Thêm lịch sử `v8 (2026-12-05)`. |
| B3 | `specs/use-cases/README.md` | Bảng quyết định, thêm dòng: `| Tính thử ưu đãi | Công cụ cho Nhân viên tính thử mức giảm trên portal làm ở giai đoạn 2; giai đoạn 1 không có (05/12/2026) | UC-31 |`, đặt cạnh dòng "Quên mật khẩu". |

### D. Mã voucher giữ nguyên hoa/thường như Nhân viên nhập (Q3)

Chống trùng và tra cứu vẫn không phân biệt hoa thường: giữ unique index `lower(code_promotion_code)` và các phép so sánh `lower()` trong repository.

| # | File | Thay đổi |
|---|---|---|
| D1 | `app/modules/promotion/service.py` | Dòng 321 (`_normalise_promotion_form`): `code = (form.get("code") or "").strip()`, bỏ `.upper()`. Dòng 393 (`validate_promotion`) cũng bỏ `.upper()` cho thống nhất. Không đổi `.upper()` của `promotion_type`, `product_id`, `promotion_id`. |
| D2 | `app/modules/promotion/templates/promotions.html` | Dòng 430: bỏ `text-transform:uppercase` trong style ô nhập `code` (giữ `font-weight:700`). Dòng 786: popup xác nhận hiện `String(fields.get('code') \|\| '').trim()`, bỏ `.toUpperCase()`. |
| D3 | `tests/promotion/test_uc28_29_30_31_promotion.py` | Đổi test `test_uc30_ac1_ac4_voucher_uppercase_and_case_insensitive_duplicate` thành `test_uc30_ac1_ac4_voucher_code_keeps_case_and_rejects_case_insensitive_duplicate`: mã nhập `Summer10` được lưu đúng `Summer10`; tạo `SUMMER10` khi đã có `Summer10` vẫn bị chặn với lỗi trùng mã. Giữ comment `UC-30 AC-1`, `UC-30 AC-4`. |
| D4 | `specs/use-cases/promotion/UC-30-manage-vouchers.md` | Mục **Quyết định đã chốt**, thêm: "Mã voucher lưu đúng như Nhân viên nhập (giữ nguyên hoa/thường); chỉ kiểm tra trùng và tra cứu là không phân biệt hoa thường (đã chốt 05/12/2026)". Thêm lịch sử `v11 (2026-12-05)`. |
| D5 | `specs/use-cases/README.md` | Dòng `Voucher (ERD)` (dòng 142): bổ sung "mã lưu đúng như Nhân viên nhập, kiểm tra trùng không phân biệt hoa thường (05/12/2026)". |

### E. Đi qua facade của catalog (Q4, AGENTS.md §2)

| # | File | Thay đổi |
|---|---|---|
| E1 | `app/modules/promotion/service.py` | Dòng 139, 365, 477: đổi `catalog_service.active_products_for_promotion(...)` và `catalog_service.active_product_key(...)` sang `catalog.active_products_for_promotion(...)` và `catalog.active_product_key(...)` (`catalog` là `app.modules.catalog.facade`, đã import). Xoá dòng `from app.modules.catalog import service as catalog_service`. |
| E2 | `tests/promotion/test_uc28_29_30_31_promotion.py` | Dòng 38 và 473 đang patch `promotion_service.catalog_service` (sẽ mất sau E1): đổi sang patch thẳng module `app.modules.catalog.service` (ví dụ `from app.modules.catalog import service as catalog_service` rồi `monkeypatch.setattr(catalog_service, "active_product_key", ...)`), giống cách dòng 360–452 đang làm. Facade gọi `service.<hàm>` qua tham chiếu module nên patch này có tác dụng. Không đổi assertion. |
| E3 | `AGENTS.md` | Mục §6 (việc tồn đọng): bỏ dòng `promotion/router.py`, `promotion/service.py` → `catalog.service` vì đã xử lý xong. |

### C. GitHub (chỉ làm khi dev cho phép)

- C1. Sửa mô tả PR #36: bỏ các ý "thanh **Thử tính ưu đãi cho đơn hàng**" và "bổ sung `UC31-quote-preview.md`"; ghi chú chức năng chuyển sang giai đoạn 2.

## Kiểm chứng

1. `git grep -n -i "quote-preview\|quote_preview\|QuotePreviewInput\|quote-banner\|quote-form\|Thử tính"` trên `app/`, `docs/`, `tests/` không còn kết quả. Chỉ còn ghi chú giai đoạn 2 trong `specs/`.
2. `git grep -n "catalog_service" -- app/modules/promotion` không còn kết quả. `git grep -n "upper()" -- app/modules/promotion/service.py` không còn dòng nào áp lên `code`.
3. `POST /admin/promotions/quote-preview` trả 404.
4. Pytest (`-p no:cacheprovider`, dùng `D:/Workspace/soobin-swimwear-e-commerce/.venv/Scripts/python.exe -m pytest`): `tests/promotion`, `tests/ordering`, `tests/catalog` không có lỗi mới; toàn bộ `tests` không có test fail mới. Lỗi thiết lập do thiếu `UC01_TEST_DATABASE_URL` là có sẵn, không tính. Claude chạy thêm trên bản gộp `main` + nhánh đã sửa và so với mốc `main` (141 passed, 210 errors).
5. Mở `/admin/promotions` trên trình duyệt (Claude làm, bản đã sửa, DB dev): không còn thanh tính thử. Bố cục Master–Detail, modal tạo chương trình, popup kết thúc vẫn chạy. Ô nhập mã voucher hiện đúng chữ đã gõ, popup xác nhận hiện đúng mã đó. Ở độ rộng ≤ 1080px và ≤ 820px bố cục không vỡ. Console không có lỗi JS.
6. Checkout (UC-31) vẫn báo mức giảm và voucher như trước; khách gõ mã khác hoa/thường vẫn dùng được voucher.

## Ràng buộc cho Codex

- Không dùng skill superpowers và gitnexus.
- Làm trong worktree `.claude/worktrees/pr36-promotion`, nhánh `feature/promotion`. Không commit, không push, không đổi nhánh.
- Chỉ sửa file trong các bảng A, B, D, E. Buộc phải sửa file khác thì dừng và báo lý do.
- Không động DB, Docker, `infra/`, seed; không đổi `pyproject.toml`, `poetry.lock`.
- Không thêm test mới ngoài D3; không làm yếu assertion cũ.
- Không sửa mục "Kết quả" của plan.

## Quyết định đã chốt (05/12/2026)

- Q1 → (c) giao Codex thực thi theo plan này.
- Q2 → (a) phần spec (B, D4, D5) để cùng nhánh PR #36.
- Q3 → có, làm mục D.
- Q4 → có, làm mục E.
- Q5 → dev tự cập nhật bản spec trên Google Drive sau. Claude không sửa file trên Drive.

## Kết quả lượt Codex 05/12/2026 (Claude đã kiểm)

- Codex làm đủ A, B, D, E trong worktree, không commit, không đổi nhánh. 11 file sửa, 1 file xoá (`docs/sequence/UC31-quote-preview.md`), +50/−377.
- Lệch plan (Claude chấp nhận): E2 có 3 chỗ patch `promotion_service.catalog_service` chứ không phải 2, Codex đổi cả 3, assertion giữ nguyên; docstring đầu `router.py` bỏ `UC-31`.
- Codex nêu "API contract trên Drive ghi báo giá cho khách vãng lai, còn UC-31 ghi khách đã đăng nhập". Claude đối chiếu: Notes của UC-31 đã ghi khách vãng lai xem trước mức giảm ở ngăn giỏ, nên không có xung đột.

| Kiểm chứng | Kết quả (Claude chạy lại) |
|---|---|
| 1. Tìm `quote-preview`, `QuotePreviewInput`, `quote-banner`, `Thử tính` | Không còn trong `app/`, `docs/`, `tests/`; chỉ còn ghi chú giai đoạn 2 trong `specs/` và plan này |
| 2. `catalog_service` trong `app/modules/promotion`; `.upper()` áp lên `code` | Không còn |
| 3. `POST /admin/promotions/quote-preview` | 404 (Codex chạy bằng TestClient) |
| 4. Pytest nhánh | `tests`: 117 passed, 40 skipped, 208 errors (bằng mốc trước khi sửa); `tests/promotion` + `tests/ordering`: 45 passed, 1 skipped, 16 errors; 0 failed |
| 4. Pytest bản gộp `main` + nhánh | 148 passed, 31 skipped, 210 errors, không có lỗi mới so với `main` (141 passed, 210 errors). Mọi error là lỗi thiết lập do thiếu `UC01_TEST_DATABASE_URL` |
| DB dev (chỉ đọc) | `Summer10` giữ nguyên khi chuẩn hoá và validate; `he2026` bị chặn trùng với `HE2026`; checkout với `sObIe10` vẫn áp voucher `SOBIE10` giảm 100.000đ |
| 5. Trình duyệt (server chạy từ worktree, DB dev) | Không còn thanh tính thử; ô nhập mã không còn `text-transform`; popup xác nhận hiện "Mã voucher: Summer10"; bấm Hủy thì form giữ dữ liệu, không có voucher nào được lưu; ở 800px bố cục về một cột, không tràn ngang; console không có lỗi JS của trang |
| 6. Checkout | Kiểm ở mức service trên DB dev (dòng DB dev ở trên); chưa đi luồng checkout trên trình duyệt |

Còn lại: chưa commit, chưa push, chưa sửa mô tả PR (mục C); bản spec trên Drive dev cập nhật sau (Q5). Nhánh vẫn chậm `main` 10 commit (merge không xung đột).

Message commit đề xuất: `refactor(promotion): bỏ công cụ tính thử ưu đãi (chuyển giai đoạn 2), giữ nguyên hoa/thường mã voucher, gọi catalog qua facade`
