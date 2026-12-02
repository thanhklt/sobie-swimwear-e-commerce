# Plan: Sửa PR #29 theo review (ưu tiên chạy đúng)

> Dev yêu cầu 30/11/2026 (chat): "Tạm thời không sửa cấu trúc theo rule AGENTS.md, ưu tiên nó hoạt động trước" và "lập plan sửa rồi gọi Codex thực thi". Plan chỉ giao Codex các lỗi chức năng đã rõ theo spec; các mục D (cần dev chốt) **không làm** trong lượt này.
> Nhánh thực hiện: `feature/duong-ordering-shopping` (PR #29), worktree riêng `D:/Workspace/sobie-pr29`.

## Goal

Sửa các lỗi khiến checkout, khuyến mãi và vận chuyển chạy sai so với UC-18, UC-19/20, UC-31, UC-36, UC-28/29/30 mà review PR #29 đã kiểm chứng. Không đổi kiến trúc: giữ nguyên kiểu code đang có trong từng file (kể cả `sqlalchemy.text`), không tách `models/`, không chuyển sang facade, không đổi `schemas.py` theo mẫu AGENTS.md.

## Context đã đọc

- Review PR #29 (3 agent: ordering/shopping, promotion, shipping) và kiểm chứng tay các lỗi F1, F2, F5.
- `specs/use-cases/ordering/UC-19-place-order-cod.md` (Main 4, 6; E2, E4, E5; AC-2, 4, 8, 9, 11), `UC-20` (tương tự cho QR), `specs/use-cases/promotion/UC-31-calculate-order-discount.md` (Main 1, 6; E5; AC-1, 5, 10; Notes dòng 136: dòng đơn lưu đơn giá gốc + khuyến mãi sản phẩm đã áp).
- Code: `ordering/{service,router,repository}.py`, `templates/checkout.html`, `promotion/{service,repository}.py`, `inventory/{service,repository}.py`, `shopping/service.py`, `static/js/cart-drawer.js`, `shipping/service.py`, `promotion/templates/promotions.html`, `promotion/router.py`.

## Baseline (30/11/2026, trước khi sửa)

Lệnh: `<venv>/Scripts/python.exe -m pytest -q -p no:cacheprovider tests` với `.env` chép từ `.env.example`, không có PostgreSQL test.
Kết quả: **32 passed, 3 skipped, 132 errors**. 132 errors đều do fixture PostgreSQL (`UC01_TEST_DATABASE_URL` chưa đặt) ở `tests/catalog`, `tests/identity`, `tests/shopping`… — không phải lỗi mới, không sửa.

## Bảng lỗi → việc cần làm

| # | Lỗi (file:dòng hiện tại) | Spec | Việc cần làm |
|---|---|---|---|
| F1 | `ordering/service.py:228-229` bỏ qua kết quả `consume_promotion()`; voucher/khuyến mãi hóa đơn hết lượt vẫn được giảm khi 2 khách đặt cùng lúc. | UC-31 AC-10, UC-19 E5 | Nếu `consume_promotion` trả `False` → raise `DiscountChangedError("Khuyến mãi vừa hết lượt hoặc không còn hiệu lực. Vui lòng xác nhận lại tổng thanh toán.")` để rollback toàn bộ (tồn kho đã trừ cũng hoàn lại). Gọi consume **trước** khi trừ tồn kho để giảm việc thừa. |
| F2 | `inventory/repository.py:22` khóa `FOR SHARE` rồi `deduct_variant_stock` `UPDATE` cùng dòng → 2 checkout cùng size bị deadlock, khách thấy 500. | UC-19 AC-8, UC-20 | Thêm `lock_stock_for_update(db, variant_keys)` ở inventory repository (`ORDER BY stock_variant_key FOR UPDATE`) và `lock_stock_for_order` ở inventory service; `ordering._place_order` dùng hàm mới. Giữ nguyên `get_stock_for_cart_merge` (FOR SHARE) cho shopping. |
| F3 | `ordering/service.py:192` gọi `confirm_order_discount` không có `previous_quote` → không bao giờ yêu cầu xác nhận lại; `checkout.html:188` điền voucher từ localStorage rồi gửi đi dù tổng đang hiển thị không tính voucher đó. | UC-19 E4, AC-9, AC-11; UC-20 E4; UC-31 E5 | (a) `checkout.html`: form đặt hàng gửi thêm hidden `quoted_subtotal`, `quoted_discount`, `quoted_source` lấy từ quote đang hiển thị (thêm `selected_source` vào dict của `build_checkout_quote`). (b) Router COD/QR đọc 3 trường này (thiếu hoặc không phải số → coi như đã thay đổi) và truyền `previous_quote` vào `place_cod_order`/`place_qr_order` → `_place_order`. (c) `_place_order` truyền `previous_quote` vào `confirm_order_discount`; thêm so sánh `subtotal` mới với `quoted_subtotal` (giá thay đổi, E4). Khác nhau → raise `DiscountChangedError` trước khi trừ tồn kho/tăng lượt. (d) Redirect lỗi giữ `voucher` để trang checkout hiển thị quote mới cho khách xác nhận lại. Chỉ thay đổi lượt còn lại (AC-11) thì không yêu cầu xác nhận lại. |
| F4 | Voucher không hợp lệ lúc xác nhận chỉ thành `notice`, đơn vẫn tạo không có voucher. | UC-19 E2, UC-31 | `quote_order_discount` thêm khóa `voucher_error: bool` = True khi voucher không tồn tại/DISABLED/chưa hiệu lực/hết hạn/hết lượt/chưa đạt ngưỡng; = False ở nhánh "khuyến mãi hóa đơn giảm nhiều hơn" (voucher hợp lệ nhưng không được chọn). `_place_order`: có voucher mà `voucher_error` → raise `DiscountChangedError(notice)` (không tạo đơn). |
| F5 | Khuyến mãi theo sản phẩm không có tác dụng: tạm tính dùng `variant_sell_price` gốc, `order_detail_product_promotion_key` không bao giờ được ghi; trang chi tiết đơn khách (`ordering/service.py:353`) tính theo giá gốc. | UC-31 Main 1, AC-1, AC-5; UC-19 Main 4, AC-2; UC-18 Main 4 | (a) promotion repository: `product_promotions_for_products(db, product_keys)` — 1 truy vấn, điều kiện như `product_promotion_for_product` (ENABLED). (b) promotion service công khai `product_promotions_for_products(db, product_keys) -> dict[product_key, {"promotion_key","promotion_id","discount_percentage"}]`. (c) `shopping.get_checkout_items`: mỗi dòng thêm `product_key`, `original_unit_price` (giá gốc), `unit_price` = `discounted_price(gốc, %)` nếu có khuyến mãi, `line_total` = `unit_price × quantity`, `product_promotion_key`, `product_promotion_id`, `discount_percentage`. (d) `ordering._place_order`: tạm tính = Σ giá sau khuyến mãi sản phẩm; truyền `product_lines` vào `confirm_order_discount`; `add_order_detail` nhận thêm `product_promotion_key` và ghi `order_detail_unit_price` = **giá gốc** (Notes UC-31 dòng 136). (e) Chi tiết đơn của khách: đơn giá hiển thị và `line_total` = giá sau khuyến mãi nếu dòng có `order_detail_product_promotion_key` (dùng `promotion_service.product_promotion_discount` như đoạn hóa đơn ở dòng ~487). (f) Template checkout và cart drawer: hiện giá gốc gạch ngang khi có khuyến mãi (theo class/CSS đang có; không thêm hệ CSS mới). |
| F6 | `get_checkout_items` cộng cả dòng ngừng bán vào tạm tính/tổng. | UC-18 E2, UC-19 | Tạm tính, `item_count`, `cart_count` chỉ tính dòng `sellable`. Dòng không bán được vẫn hiện trong giỏ/checkout với nhãn "Ngừng bán" (checkout, cart drawer). |
| F7 | `cart-drawer.js:234-246` bỏ qua body 409 của set-qty, khách không thấy "Chỉ còn N sản phẩm". | UC-18 E1 | Khi response không OK, đọc `message` (hoặc khóa lỗi router đang trả) và hiện trong drawer (dùng `textContent`, không `innerHTML`); cập nhật lại số lượng theo giỏ hiện tại. |
| F8 | `shipping/service.py:19-23` dò chữ "Giao thành công"/"Giao không thành công" nhưng nhãn thật là "Đã giao"/"Giao thất bại" → đơn đã kết thúc vẫn còn nút, bấm ra 409. | UC-36 | Lấy chuỗi dò từ `ordering.service.ORDER_STATUS_LABELS` (DELIVERED, DELIVERY_FAILED, CANCELLED) thay vì viết cứng. Không đổi nhãn (xem D6). |
| F9 | `promotion/templates/promotions.html:400` chèn `{{ error_field }}` vào chuỗi JS chỉ với autoescape HTML. | — | Dùng `{{ error_field | tojson }}`. |
| F10 | `promotion/router.py:87` decode body ngoài `try` → body không phải UTF-8 trả 500. | — | Bắt `UnicodeDecodeError` → redirect `_error_url("Dữ liệu gửi lên không hợp lệ.")` như các lỗi form khác. |

## Quyết định cần dev chốt (không làm trong lượt này)

- **D1 `[GD]` Xung đột với `main`.** PR đang conflict ở `app/main.py`, `app/modules/catalog/repository.py`, `app/modules/catalog/service.py`, `app/security/session.py`. Đề xuất: sau khi dev duyệt kết quả lượt này, merge `main` vào nhánh PR (cần commit merge → chờ dev cho phép), hoặc để tác giả PR tự làm.
- **D2 `[GD]` Trang giả lập vận chuyển không xác thực** (`app/shipping_main.py`, `shipping/public_router.py`). Ai gọi tới cổng này cũng đổi được trạng thái đơn thật. Đề xuất: bắt buộc token qua biến môi trường `SHIPPING_SIMULATOR_TOKEN` (rỗng thì từ chối mọi POST), hoặc chỉ bind localhost.
- **D3 `[GD]` Biểu mẫu thông tin nhận hàng** (UC-19 Main 1–2, AC-7, AC-15→19). Hiện chỉ lấy từ hồ sơ. Đề xuất: làm thành task riêng vì là tính năng mới, không phải sửa lỗi.
- **D4 `[GD]` Khóa sản phẩm cha `FOR UPDATE` khi đặt hàng** (UC-19 Main 6, AC-13; UC-20 AC-12) và báo rõ tên dòng ngừng bán (E7). Chạm `catalog/repository.py` đang conflict với `main` → đề xuất làm sau D1.
- **D5 `[GD]` Hoàn lượt khuyến mãi khi hủy đơn** (UC-31 AC-11). PR chưa có luồng hủy (UC-22/UC-24) để gọi `refund_promotion`. Đề xuất: làm cùng UC-22/UC-24.
- **D6 `[GD]` Nhãn trạng thái đơn lệch spec**: code "Chờ xác nhận / Đã giao / Giao thất bại", spec/BR "Chưa xử lý / Giao thành công / Giao không thành công" (ảnh hưởng UC-40 AC-2). Đề xuất: theo spec.
- **D7 `[GD]` Cổng PostgreSQL 5432 → 5433** trong `infra/docker-compose.yml` và `.env.example`. Đề xuất: bỏ khỏi PR (cấu hình máy cá nhân), mỗi người tự đặt trong `.env`.
- **D8 `[GD]` "Nguồn mức giảm" trong UC-31 E5** là loại nguồn (ORDER/CODE/NONE) hay khuyến mãi cụ thể? F3 làm theo nghĩa đen (loại nguồn + số tiền + tạm tính). Nếu dev chọn "khuyến mãi cụ thể" thì thêm `quoted_promotion_id`.
- **D9 Vi phạm cấu trúc AGENTS.md** (raw SQL, facade catalog, `schemas.py`, `models/`, sơ đồ sequence thiếu) — dev đã hoãn.

## Bảng file → thay đổi

| File | Thay đổi |
|---|---|
| `app/modules/ordering/service.py` | F1, F2, F3(c), F4, F5(d)(e), F6 (`build_checkout_quote` chỉ cộng dòng sellable, thêm `selected_source`) |
| `app/modules/ordering/router.py` | F3(b)(d) |
| `app/modules/ordering/repository.py` | F5(d): `add_order_detail(..., product_promotion_key=None)` ghi `order_detail_product_promotion_key` |
| `app/modules/ordering/templates/checkout.html` | F3(a), F5(f), F6 nhãn "Ngừng bán" |
| `app/modules/ordering/templates/order_detail.html` | F5(e) nếu cần hiện giá gốc gạch ngang |
| `app/modules/inventory/{repository,service}.py` | F2 |
| `app/modules/promotion/{repository,service}.py` | F4 (`voucher_error`), F5(a)(b) |
| `app/modules/promotion/router.py` | F10 |
| `app/modules/promotion/templates/promotions.html` | F9 |
| `app/modules/shopping/service.py` | F5(c), F6 |
| `app/static/js/cart-drawer.js` | F5(f), F6, F7 |
| `app/modules/shipping/service.py` | F8 |
| `docs/sequence/ordering/customer-orders.md` | Cập nhật luồng COD/QR: khóa tồn `FOR UPDATE`, so sánh quote trước, consume thất bại → rollback, khuyến mãi sản phẩm theo dòng |
| `docs/sequence/shopping/cart-drawer.md` | Thêm bước lấy khuyến mãi sản phẩm qua promotion service |
| Test (bảng dưới) | Mới/sửa |

## Bảng test ↔ AC

Test dùng giả lập (monkeypatch các hàm service/repository mà `ordering.service` gọi, session factory giả có `transaction`), không cần PostgreSQL — giống cách `tests/promotion` và `tests/shipping` đang làm.

| Test | File | Assert |
|---|---|---|
| `test_uc19_ac9_reconfirm_when_discount_changed` | `tests/ordering/test_uc19_place_order_cod.py` (mới) | `previous_quote` khác mức giảm hoặc nguồn hoặc tạm tính → `DiscountChangedError`; không gọi trừ tồn, `consume_promotion`, `create_customer_order`. |
| `test_uc19_ac11_no_reconfirm_when_only_usage_drops` | như trên | Quote mới cùng mức giảm/nguồn/tạm tính (chỉ lượt còn lại đổi) → đơn được tạo, `consume_promotion` gọi đúng 1 lần. |
| `test_uc19_ac4_order_links_only_selected_promotion` | như trên | Voucher thắng → `code_promotion_key` có giá trị, `order_promotion_key` None, chỉ consume voucher. |
| `test_uc19_ac2_total_uses_product_promotion_subtotal` | như trên | Dòng có khuyến mãi sản phẩm: tạm tính = Σ giá sau giảm; tổng = tạm tính − giảm + phí ship; `add_order_detail` nhận đơn giá gốc + `product_promotion_key`. |
| `test_uc31_ac10_out_of_uses_at_confirm_does_not_create_order` | `tests/promotion/test_uc28_29_30_31_promotion.py` (thêm) | `consume_promotion` trả False → `DiscountChangedError`, không gọi `create_customer_order`. |
| `test_uc31_ac1_product_promotion_in_line_price` | như trên | `get_checkout_items` với khuyến mãi 10% giá 300.000đ → `unit_price` 270.000, `line_total` đúng, `original_unit_price` 300.000. |
| `test_uc31_ac5_product_promotion_with_order_discount` | như trên | Mức giảm hóa đơn tính trên tạm tính đã trừ khuyến mãi sản phẩm. |

UC-19 AC-8 (deadlock F2) cần PostgreSQL thật với 2 transaction song song → **không bắt buộc** test tự động trong lượt này; Claude kiểm bằng đọc code (thứ tự khóa `FOR UPDATE` theo `stock_variant_key`). Nếu Codex viết được test dùng fixture PostgreSQL có sẵn trong `tests/conftest.py` thì đặt tên `test_uc19_ac8_two_customers_last_item`.

Quy ước: comment `# UC-XX AC-n: <tên AC>` ngay trên mỗi test.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. **Không dùng skill superpowers và gitnexus.**
- Không commit, không push, không tạo nhánh, không migration, không động DB/Docker/`infra/`/seed, không đổi `pyproject.toml`/`poetry.lock`, không chạy `poetry install`/`poetry lock`.
- Không refactor cấu trúc (dev hoãn D9): giữ kiểu code đang dùng trong từng file, không chuyển `text()` sang ORM, không tách `models/`, không thêm facade.
- Chỉ sửa file trong bảng trên; buộc phải sửa file khác thì báo lý do.
- Tiền: int VND / `Decimal`, `ROUND_HALF_UP` qua `app/utils.py` (`discounted_price`, `percent_of`); không `float`.
- Mọi bước tạo đơn (khóa tồn, tính lại quote, consume khuyến mãi, trừ tồn, tạo đơn, xóa giỏ) giữ trong **một** transaction như hiện tại.
- JS: không dùng `innerHTML` với dữ liệu mới thêm; dùng `textContent`.
- Không làm các mục D1–D9.
- Không sửa test fail/errors sẵn có (132 errors do thiếu PostgreSQL).

## Lệnh kiểm chứng

```bash
cd D:/Workspace/sobie-pr29
PY="C:/Users/marcn/AppData/Local/pypoetry/Cache/virtualenvs/sobie-swimwear-e-commerce-KTq8S-DU-py3.11/Scripts/python.exe"
"$PY" -m pytest -q -p no:cacheprovider tests/ordering tests/promotion tests/shipping
"$PY" -m pytest -q -p no:cacheprovider tests
"$PY" -c "import app.main, app.shipping_main"
```

## Điều kiện đạt

- Test mới trong bảng pass 100%; `tests/promotion`, `tests/shipping` không có fail mới.
- Toàn bộ `tests/`: passed ≥ 32 + số test mới, errors không tăng so với baseline (132).
- Import `app.main` và `app.shipping_main` không lỗi.

## Message commit đề xuất

`fix(ordering,promotion): chặn voucher vượt lượt, tránh deadlock tồn kho, xác nhận lại khi mức giảm đổi, áp khuyến mãi sản phẩm`

## Ngoài phạm vi

D1–D9; CSS ngoài phần cần cho giá gạch ngang/nhãn "Ngừng bán"; UC-22/24/25/26.

## Kết quả

Codex thực thi 30/11/2026; Claude kiểm chứng lại diff và tự chạy lại test.

- File sửa (17): `inventory/{repository,service}.py`, `ordering/{repository,router,service}.py`, `ordering/templates/{checkout,order_detail}.html`, `promotion/{repository,router,service}.py`, `promotion/templates/promotions.html`, `shipping/service.py`, `shopping/service.py`, `static/js/cart-drawer.js`, `docs/sequence/ordering/customer-orders.md`, `docs/sequence/shopping/cart-drawer.md`, `tests/promotion/test_uc28_29_30_31_promotion.py`. File mới: `tests/ordering/test_uc19_place_order_cod.py`, plan này.
- `tests/ordering tests/promotion tests/shipping`: **43 passed, 2 skipped**, 0 failed.
- Toàn bộ `tests/`: **43 passed, 3 skipped, 132 errors** (baseline 32 passed; errors giữ nguyên, đều do thiếu PostgreSQL test).
- `import app.main, app.shipping_main` và nạp template `ordering/checkout.html`, `ordering/order_detail.html` (filter `vnd`) thành công.

| AC | Test | Kết quả |
|---|---|---|
| UC-19 AC-2 | `test_uc19_ac2_total_uses_product_promotion_subtotal` | pass |
| UC-19 AC-4 | `test_uc19_ac4_order_links_only_selected_promotion` | pass |
| UC-19 AC-9 | `test_uc19_ac9_reconfirm_when_discount_changed` (5 ca) | pass |
| UC-19 AC-11 | `test_uc19_ac11_no_reconfirm_when_only_usage_drops` | pass |
| UC-31 AC-1 | `test_uc31_ac1_product_promotion_in_line_price` | pass |
| UC-31 AC-5 | `test_uc31_ac5_product_promotion_with_order_discount` | pass |
| UC-31 AC-10 | `test_uc31_ac10_out_of_uses_at_confirm_does_not_create_order` | pass |
| UC-19 AC-8 | — (cần 2 transaction PostgreSQL song song) | chỉ kiểm bằng đọc code |

Điểm Codex tự quyết `[GD]`:
- F2: `_place_order` khóa giỏ (`lock_cart`) trước khi khóa tồn `FOR UPDATE`, cùng thứ tự với thêm/sửa giỏ.
- F3: khách sửa ô voucher rồi bấm "Đặt hàng" → trang gửi form voucher để tính lại quote, khách bấm đặt lần nữa. Bỏ việc tự điền voucher từ localStorage ở checkout (drawer vẫn truyền `?voucher=` qua link).
- F6: badge số lượng giỏ (`cart_count`) chỉ đếm dòng còn bán.

Lệch source of truth mới phát hiện: **D10 `[GD]`** API Contract v2.2 trên Drive mô tả `quote_token` và một endpoint đặt hàng chung; PR (và F3) dùng 2 route COD/QR với 3 trường `quoted_*`.

Chưa làm: D1–D10.

## Câu hỏi mở

D1–D8 ở trên; D10 (API Contract v2.2 dùng `quote_token` và endpoint đặt hàng chung) ở mục Kết quả.
