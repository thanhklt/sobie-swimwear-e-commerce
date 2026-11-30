# Plan: Sửa PR #25 theo review và phản hồi của dev

> Dev đã duyệt 29/11/2026 (chat): D1a, D1b theo đề xuất; giao Codex thực thi (D3 = a). D2, D4–D7 chưa có ý kiến riêng, làm theo đề xuất trong plan vì dev yêu cầu gửi Codex thực thi.
> Bước 0 (PR nhánh `feature/profile-page`) chưa được xác nhận nên chưa làm; không ảnh hưởng các bước dưới.
> Nhánh thực hiện: `feature/product_detail` (PR #25), trong worktree riêng `D:/Workspace/sobie-pr25`.

## Goal

1. Đồng bộ spec với các quyết định dev vừa chốt (29/11/2026): nhãn "Tạm hết hàng"; không chọn sẵn size; bỏ thuộc tính màu khỏi UC-12 và UC-18; bảng size theo dòng sản phẩm; UC-37 giữ Top 10; khối Bán chạy trang chủ còn 4 sản phẩm, chỉ tính đơn giao thành công trong 7 ngày gần nhất.
2. Thêm nút thả tim trên trang chi tiết (UC-12 Main 2, 2a, 2b; UC-38).
3. Sửa 7 điểm nhỏ trong review và điểm về `referrerpolicy` (review điểm 2–9).

## Bước 0. Nhánh feature/profile-page (chờ dev xác nhận)

Dev nói: "Tạo PR và accept trên nhánh feature/profile-page". `[GD]` Tôi hiểu là cần: commit toàn bộ thay đổi đang có trên `feature/profile-page` (20 file sửa và 5 file mới, gồm 2 ảnh mockup trong `docs/design/`), push, tạo PR vào `main` rồi merge. Đây là thao tác commit/push/merge nên **chỉ làm khi dev xác nhận rõ**, kèm message commit. Sau đó chuyển sang `feature/product_detail` để làm các bước dưới (dùng worktree hoặc checkout tùy dev).

## Quyết định đã chốt (dev, 29/11/2026)

- Nhãn hết hàng trên trang chi tiết là "Tạm hết hàng". UC-12 sửa theo code.
- Không chọn sẵn size, kể cả khi sản phẩm chỉ có một size. Người dùng phải bấm vào size đó.
- Câu nhắc "Vui lòng chọn size" là đúng vì đã bỏ thuộc tính màu.
- Thêm nút thả tim.
- Bảng size theo dòng sản phẩm như PR, không hiện bảng với kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô, balo. UC-12 sửa theo code.
- Bỏ màu khỏi UC-12 và UC-18. BR-GIAIDOAN1 và data model để PR khác.
- UC-37 giữ nguyên Top 10 (hoàn tác thay đổi Top 3 của PR). Top 10 này tính theo kỳ báo cáo nên không dùng chung với trang chủ khách. Trang chủ nhân viên lấy 3 sản phẩm đầu của danh sách này.
- Khối Bán chạy trang chủ khách: tính trong 7 ngày gần nhất, hiển thị tối đa 4 sản phẩm (trước đây 5), chỉ tính đơn "Giao thành công" (trước đây tính mọi đơn trừ "Đã hủy" và "Giao không thành công"). Sản phẩm trong top 4 bị ẩn thì đẩy sản phẩm kế tiếp lên.

## Quyết định (đã duyệt)

- **D1a (dev duyệt) Mốc 7 ngày tính theo thời điểm nào?** Khi chỉ tính đơn "Giao thành công", có hai cách: theo lúc đặt đơn (BR hiện tại) hoặc theo lúc đơn chuyển sang "Giao thành công" (giống UC-37). Đề xuất: theo lúc giao thành công, để đơn đặt trên 7 ngày nhưng vừa giao vẫn được tính. Tiêu chí phụ khi bằng số lượng đổi tương ứng: ưu tiên sản phẩm có đơn giao thành công gần nhất, rồi đến `product_id` tăng dần.
- **D1b (dev duyệt) Danh sách dự phòng.** Reporting đang tính sẵn top 15 để bù khi có sản phẩm bị ẩn. Đề xuất: giữ top 15, trang chủ lấy tối đa 4 sản phẩm hợp lệ đầu tiên, không lấy ngoài top 15; còn 1–3 sản phẩm thì hiện số còn lại, còn 0 thì ẩn khối.
- **D2 `[GD]` Sửa BR-GIAIDOAN1 phần khối bán chạy.** BR dòng 210–216 (5 sản phẩm, trạng thái đơn được tính, mốc thời gian) sẽ mâu thuẫn với UC-09 sau khi sửa. Đề xuất: sửa đúng các dòng này trong PR này. Dòng 458 ("bán chạy trên dashboard khác khối bán chạy ở trang chủ") vẫn đúng, giữ nguyên. Phần màu của BR vẫn để PR khác.
- **D3 (dev duyệt) Ai viết code?** Codex thực thi toàn bộ plan (spec và code) theo skill `thuc-thi-uc`; Claude kiểm chứng.
- **D4 `[GD]` Nhãn hết hàng ở chỗ khác.** UC-09 (nhãn "Hết hàng" trên thẻ trang chủ) và UC-18 E2 ("Hết hàng/Ngừng bán" trong giỏ) có đổi thành "Tạm hết hàng" không? Đề xuất: chỉ đổi UC-12 như dev nói; hai chỗ kia giữ nguyên.
- **D5 `[GD]` API thả tim.** Đề xuất `PUT /api/v1/shopping/wishlist/items/{product_id}` (thích) và `DELETE` cùng đường dẫn (bỏ thích). Cả hai idempotent, nên bấm hai lần không tạo bản ghi trùng (UC-38 E1, AC-4). Chỉ vai trò Khách hàng. Khách vãng lai không gọi API mà được chuyển tới đăng nhập kèm `return_url`. Phạm vi chỉ trang chi tiết, chưa làm trang "Danh sách yêu thích" và tim trên thẻ sản phẩm.
- **D6 `[GD]` Thích sản phẩm Ngừng bán.** UC-38 E2 chỉ nói sản phẩm không tồn tại. Đề xuất: thích chỉ áp dụng sản phẩm tồn kho và ACTIVE (trả 404 nếu không), bỏ thích luôn cho phép (UC-38 4b, AC-7).
- **D7 `[GD]` Test cho AC chỉ có ở JavaScript.** Các AC chọn size, giới hạn số lượng, toggle (UC-12 AC-5, 11–16, 21) chạy ở trình duyệt. Đề xuất: test server cho phần backend (page_data, API, 404, redirect), còn phần JS ghi vào mục "Chưa kiểm bằng test tự động". Không thêm Playwright.

## A. Thay đổi spec

| File | Thay đổi |
|---|---|
| `specs/use-cases/catalog/UC-12-view-product-detail.md` | Bỏ mọi chỗ nói màu (Main 2–5, 3a, 6a, AC-1, 4, 6, 9, 10, 13, 21, Notes Q1, Q2, Q5, Q6b). AC-4 và AC-6 ghi "(bỏ: không còn thuộc tính màu)", giữ số AC để tên test ổn định `[GD]`. AC-9, AC-10 viết lại thành "size INACTIVE hoặc chưa có giá bị vô hiệu hóa". AC-21 chỉ còn toggle size. 5a, AC-12, AC-14, Notes Q3: "Hết hàng" thành "Tạm hết hàng". Main 2 thêm "kể cả khi chỉ có một size". 6a, AC-13, Notes Q5: "Vui lòng chọn size". Main 2, AC-2, Notes: bảng size theo dòng sản phẩm, liệt kê nhóm không hiện bảng. Ghi AC-7, AC-8 (khuyến mãi) chưa làm vì module promotion chưa có. Thêm History v12. |
| `specs/use-cases/shopping/UC-18-manage-cart.md` | "màu × size" thành "size"; ví dụ AC "Đỏ / M" thành "size M". Thêm History. |
| `specs/use-cases/reporting/UC-37-view-dashboard.md` | Hoàn tác Top 3 về Top 10 (dòng 122–123). Giữ dòng 116 (dashboard khác khối bán chạy trang chủ). Thêm ghi chú: trang chủ nhân viên hiện 3 sản phẩm đầu của Top 10. Không thêm History vì chỉ trả về nội dung trước PR. |
| `specs/use-cases/catalog/UC-09-view-home-page.md` | Main 3 khối Bán chạy: tối đa 4 sản phẩm hợp lệ, tổng số lượng bán lớn nhất trong 7 ngày (168 giờ) gần nhất, chỉ tính đơn "Giao thành công", mốc thời gian theo D1a, lấy từ top 15 của reporting theo D1b. 3b sửa "còn từ 1 đến 3 sản phẩm". Rà các AC có số 5 sản phẩm hoặc trạng thái đơn. Thêm History. |
| `specs/business-requirements/BR-GIAIDOAN1.md` | Theo D2: dòng 210–216 (5 thành 4; chỉ đơn "Giao thành công"; mốc thời gian và tiêu chí phụ theo D1a; "Còn từ 1 đến 3 sản phẩm"). Thêm History. |

## B. Thay đổi code

### B1. Nút thả tim (UC-12 Main 2, 2a, 2b, AC-17, 18, 19; UC-38 Main 1–2, 1a, 1b, E1, E2)

| File | Thay đổi |
|---|---|
| `app/modules/catalog/service.py` | Thêm `get_product_key(db, product_id)` công khai cho shopping (chỉ sản phẩm ACTIVE theo D6). |
| `app/modules/catalog/repository.py` | Truy vấn `product_key` theo `product_id`. |
| `app/modules/shopping/repository.py` | `find_wishlist_key`, `wishlist_has_product`, `insert_wishlist_item` (`ON CONFLICT DO NOTHING`), `delete_wishlist_item`. |
| `app/modules/shopping/service.py` | `is_product_liked(session_factory, account_key, product_key)`; `like_product` / `unlike_product` chạy trong transaction; lỗi `WishlistProductNotFound` cho E2. |
| `app/modules/shopping/router.py` | `PUT` và `DELETE /api/v1/shopping/wishlist/items/{product_id}` theo D5, dependency `Customer`; trả `{"liked": bool}`; 404 "Không tìm thấy sản phẩm". |
| `app/modules/catalog/router.py` | `storefront_product_detail`: đọc trạng thái tim qua shopping service khi là Khách hàng; thêm `liked`, `wishlistUrl`, `loginUrl` (kèm `return_url` là trang hiện tại) vào `page_data`. |
| `app/modules/catalog/templates/product_detail.html` | Nút tim cạnh tên sản phẩm, `aria-pressed`, nhãn truy cập "Thêm vào yêu thích" / "Bỏ khỏi yêu thích", dùng icon `heart` có sẵn trong `_storefront/icons.html` (kiểm tra khi làm). |
| `app/static/js/product-detail.js` | Bấm tim: khách vãng lai chuyển tới `loginUrl`; Khách hàng gọi `PUT`/`DELETE`, khóa nút khi đang gửi, cập nhật `aria-pressed` theo phản hồi; lỗi 401 thì chuyển tới đăng nhập. |
| `app/static/css/product-detail.css` | Kiểu nút tim (chưa chọn / đã chọn). |
| `docs/sequence/shopping/put-wishlist-item.md`, `docs/sequence/shopping/delete-wishlist-item.md` | Sơ đồ mới. |
| `docs/sequence/catalog/get-product-detail.md` | Thêm bước đọc trạng thái tim. |

### B2. Không chọn sẵn size (UC-12 Main 2, 3a)

- `app/static/js/product-detail.js:532`: bỏ dòng tự chọn khi chỉ có một biến thể.
- `renderSizes`: cho bỏ chọn cả khi chỉ có một size (bỏ điều kiện `product.variants.length > 1`).

### B3. Các điểm nhỏ trong review

| # | File | Thay đổi |
|---|---|---|
| 2 | `app/modules/catalog/templates/product_group.html:26`, `app/shared/web/templates/_storefront/header.html:76` | Thêm `referrerpolicy="no-referrer"`. |
| 3 | `app/modules/catalog/repository.py:99` | `CASE` dùng `split_part(s.size_name, ' ', 1)` để "S (2Y)" xếp như "S". |
| 4 | `product_detail.html`, `product-detail.js`, `accessory_groups.py` | Bỏ `hidden` mặc định của `#product-story` để phần câu chuyện và đặc điểm do server sinh luôn hiện; JS chỉ bổ sung lead, chất liệu, bảo quản khi khớp profile. Thêm nhóm "Áo choàng tắm" (`Poncho%`) và "Mút ngực" (`Mút%`) vào `ACCESSORY_GROUPS` theo tên trong seed. |
| 5 | `app/modules/shopping/service.py`, `router.py`, `product-detail.js` | Phản hồi 409 thêm `in_cart` (số trong giỏ tài khoản hoặc `guest_quantity`). JS giới hạn số lượng chọn được là `available - in_cart`. Câu "Chỉ còn N sản phẩm" giữ nguyên theo UC-12 AC-16. Cập nhật `docs/sequence/shopping/post-cart-items.md`. |
| 6 | `app/modules/catalog/router.py`, `service.py`, `repository.py` | `/phu-kien` không có `nhom` thì render danh sách mọi phụ kiện đang bán bằng `product_group.html`, bỏ redirect 307. Cập nhật `docs/sequence/catalog/get-accessories.md`. |
| 7 | `app/modules/catalog/router.py:84` | Nhận `kind`, `group_key` dạng `str`; sai giá trị hoặc UUID sai thì trả trang 404 HTML. Cập nhật `docs/sequence/catalog/get-product-group.md`. |
| 8 | `UC-37` | Gộp vào mục A. |
| 9 | `tests/` | Mục C. |

## C. Test ↔ AC

Dùng PostgreSQL test riêng như `tests/identity/conftest.py`. Tên test `test_ucXX_acN_<slug>`, comment `# UC-XX AC-n: <tên AC>`.

| File | AC | Assert |
|---|---|---|
| `tests/catalog/test_uc12_product_detail.py` | AC-1 | 200; tên, mô tả, ảnh; `page_data.variants` đủ size; không size nào được chọn sẵn (HTML không có `aria-pressed="true"` trong nhóm size). |
| | AC-3 | Thứ tự ảnh theo `gallery_order_no`, ảnh 1 là ảnh chính. |
| | AC-17 | Khách hàng đã thích: `page_data.liked = true`. |
| | AC-19 | Khách vãng lai: `loginUrl` chứa `return_url=/products/{id}`. |
| | AC-20 | Sản phẩm INACTIVE và mã không tồn tại: 404 "Không tìm thấy sản phẩm". |
| | AC-22 | `minimumPrice`/`maximumPrice` chỉ từ biến thể ACTIVE có giá, kể cả biến thể hết hàng. |
| | AC-23 | Mọi biến thể INACTIVE: 200, không có giá, mọi biến thể `price = null`. |
| `tests/shopping/test_uc18_cart.py` | AC-1, AC-2 | Thêm 2 rồi thêm 1: giỏ một dòng số lượng 3. |
| | AC-3 / UC-12 AC-16 | Vượt tồn: 409 "Chỉ còn N sản phẩm", `in_cart` đúng, giỏ không đổi. |
| | E7 | Biến thể INACTIVE: 409, giỏ không đổi. |
| `tests/shopping/test_uc38_wishlist.py` | AC-1 / UC-12 AC-18 | `PUT` thì có bản ghi, `liked = true`. |
| | AC-2 | `DELETE` thì xóa bản ghi. |
| | AC-4 | `PUT` hai lần chỉ một bản ghi. |
| | AC-5, AC-9 | Khách vãng lai gọi API bị 401; đăng nhập không tạo hay xóa `wishlist_item`. |
| | AC-8 | Tim của tài khoản X không thấy ở tài khoản Y. |
| | E2 | Mã sản phẩm không tồn tại: 404, không lưu. |

Chưa kiểm bằng test tự động (theo D7): UC-12 AC-5, 11–16, 21, UC-18 AC-5 (localStorage). Kiểm thủ công trên trình duyệt sau khi làm.

## D. Quy ước comment UC

Comment trên đúng các hàm: `storefront_product_detail`, `get_product_detail` (UC-12); `cart_add`, `add_cart_item` (UC-18); router và service thả tim mới (UC-38). Không comment hàm phụ trợ.

## E. Ràng buộc cho bên thực thi

- Đọc `AGENTS.md` trước. Không dùng skill superpowers và gitnexus.
- Không commit, không push, không động DB/Docker/`infra/`/seed, không đổi `pyproject.toml`/`poetry.lock`.
- Giữ 3 tầng `router → service → repository`; shopping lấy `product_key` qua catalog service, không đọc bảng catalog.
- Mỗi endpoint thêm hoặc đổi phải có sơ đồ sequence.

## F. Kiểm chứng

```bash
poetry run pytest -q -p no:cacheprovider tests/catalog tests/shopping
poetry run pytest -q -p no:cacheprovider tests
```

Đạt khi: test mới pass hết, `tests/identity` không có lỗi mới. Kiểm thủ công: trang chi tiết (một size, nhiều size, hết hàng, tạm ngừng kinh doanh), nút tim (Khách hàng, khách vãng lai), `/phu-kien`, URL nhóm sai.

## Ngoài phạm vi

- Trang "Danh sách yêu thích" và tim trên thẻ sản phẩm.
- Khuyến mãi trên trang chi tiết (UC-12 AC-7, AC-8).
- Bỏ màu khỏi BR-GIAIDOAN1 và data model.
- Code khối bán chạy thật (trang chủ đang dùng dữ liệu mẫu); chỉ sửa spec.

## Câu hỏi mở

- `[GD]` D2, D4–D7 làm theo đề xuất, dev chưa xác nhận riêng từng điểm.
- `[GD]` Bước 0: cách hiểu "Tạo PR và accept trên nhánh feature/profile-page" chưa được xác nhận.

## Kết quả

Codex thực thi ngày 29/11/2026; Claude kiểm chứng lại diff, đối chiếu UC và tự chạy lại test.

- File: 32 file sửa, 6 file mới (2 sơ đồ wishlist, `tests/conftest.py`, 3 file test). Không đổi `pyproject.toml`, `poetry.lock`, `infra/`, seed.
- `tests/catalog tests/shopping`: 22 passed, 2 failed. Cả 2 ca fail (`test_uc38_ac5_password_login_does_not_like_product`, `test_uc38_ac9_password_login_preserves_existing_like`) dừng ở bước đăng nhập vì DB `uc01test` thiếu cột `identity.account.account_country`, cùng lỗi môi trường với baseline.
- `tests` toàn bộ: 31 passed, 101 failed, 1 skipped (baseline 9 passed, 99 failed, 1 skipped). Phần tăng thêm đúng bằng 22 pass và 2 fail ở trên; identity không có lỗi mới.
- `node --check app/static/js/product-detail.js` và `git diff --check`: pass.
- Lệch plan: sửa thêm identity (6 file code, 4 sơ đồ đăng nhập) để `return_url` chấp nhận trang chi tiết `/products/SP-xxxx`, đúng UC-02 1e/1f đã có sẵn trong spec. Danh sách đích vẫn là danh sách trắng (checkout và trang chi tiết dựng lại bằng `url_for`), không mở chuyển hướng tùy ý. Thêm `ProductDetail.key` để đọc trạng thái tim không phải truy vấn lại.
- `[GD]` API Contract v1 trên Drive mô tả wishlist bằng `POST` và phản hồi HTML; code dùng `PUT`/`DELETE` và JSON theo D5. Cần dev chốt và cập nhật contract.
- Chưa kiểm bằng test tự động: UC-12 AC-5, 11–16, 21; UC-18 AC-5 (chạy ở trình duyệt). Chưa kiểm thủ công trên trình duyệt.

### Cập nhật sau khi dựng lại DB test (29/11/2026)

- Dev cho dựng lại `uc01test` từ `infra/postgres/init.sql`, `seed.sql`, `uc02-cart-merge.sql` của nhánh PR.
- Claude sửa fixture `tests/conftest.py`: tạo mật khẩu bằng `crypt(..., gen_salt('bf', 4))` như `tests/identity/conftest.py`, vì hash `$2b$` của thư viện `bcrypt` không khớp `verify_password` (pgcrypto). Không đổi assertion nào.
- `tests/catalog tests/shopping`: **24 passed**.
- `tests` toàn bộ: **123 passed, 9 failed, 1 skipped**. 9 ca fail đều fail y hệt trên bản PR gốc `97b9d52`, không do thay đổi lần này:
  - `test_uc02_ac7_checkout_merges_cart_once` (3 ca): test còn kiểm tra dòng checkout dạng `(SKU) × N`, nhưng commit gốc của PR #25 đã đổi checkout sang hiển thị size. UC-02 AC-7 không quy định định dạng dòng, nên cần cập nhật assertion `[GD]`.
  - `test_uc03_*` (6 ca): đăng nhập qua DB ứng dụng `sobieDB` (theo `.env`), DB này thiếu cột `account_country`. Cần dev quyết định có cập nhật schema `sobieDB` không `[GD]`.
- Dev duyệt sửa test UC-02 AC-7; Codex cập nhật assertion trong `tests/identity/test_uc02_login.py` để so khớp nguyên dòng checkout `tên · size × số lượng` (tên và size lấy từ DB test, OSFA hiển thị "Một cỡ (OSFA)"). Claude kiểm chứng lại: `tests` toàn bộ **126 passed, 6 failed, 1 skipped**; 6 ca còn lại là `test_uc03_*` do `sobieDB` thiếu cột `account_country`.
