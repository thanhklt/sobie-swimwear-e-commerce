# Plan: Ô "Đồ bơi nữ / nam / trẻ em" và "Xem tất cả sản phẩm" ở trang chủ dẫn tới trang tìm kiếm

> **Dev chốt 30/11/2026 (chat), giao Codex ngay.** Nhánh `feature/catalog-listing-pages` (PR #28 đang mở).
> Chốt: (1) trang tìm kiếm `GET /api/v1/catalog/search` cho phép `q` trống — ô tìm kiếm để trống bấm tìm thì hiện toàn bộ sản phẩm (lệch UC-11 E1/AC-10 cũ → sửa spec theo quyết định này); (2) ô Đồ bơi nữ/nam/trẻ em lọc theo giới tính Nữ/Nam/Trẻ em và **loại danh mục Phụ kiện**; (3) hai link "Xem tất cả sản phẩm" dẫn tới trang tìm kiếm không có `q`.

## Hiện trạng

- `home_sample.py`: 3 ô Đồ bơi có `url="#"`; ô Phụ kiện → `/api/v1/catalog/accessories`.
- `templates/home.html` dòng 45, 60: "Xem tất cả sản phẩm" → `#danh-muc`.
- `app/main.py` `root` và `router.storefront_home` là hàm **sync**, đọc `HOME_PAGE` tĩnh → không đọc được khóa giới tính (UUID khác nhau giữa các DB).
- `schemas.SearchQuery.q` bắt buộc 1–100 ký tự → `q` trống trả 400 "Vui lòng nhập từ khóa".
- Dữ liệu `sobieDB`: giới tính Nữ 45, Nam 30, Trẻ em 50 (20 là phụ kiện), Unisex 74 (toàn phụ kiện).

## Quyết định chi tiết `[GD]` (agent chọn)

- **D1 `[GD]`** Tham số mới của C03: `exclude_accessories` (bool, mặc định `false`; `true` loại sản phẩm thuộc danh mục tên "Phụ kiện"). Giữ khi đổi bộ lọc/sắp xếp/trang (input ẩn trong form sidebar như `q`); "Xóa bộ lọc" giữ `q` và `exclude_accessories`.
- **D2 (dev chốt lại 30/11/2026)** `q`: tùy chọn, cắt khoảng trắng hai đầu; rỗng hoặc chỉ khoảng trắng = không lọc từ khóa. **Dài hơn 100 ký tự sau khi cắt thì tự lấy 100 ký tự đầu để tìm (giữ Q4 của UC-11, không trả 400).**
- **D3 `[GD]`** Tiêu đề trang tìm kiếm: có `q` → "Kết quả tìm kiếm" (như cũ); không `q` và `exclude_accessories=true` → "Đồ bơi" + " " + tên giới tính viết thường nếu có `gender_key` hợp lệ (ví dụ "Đồ bơi nữ"), không có giới tính thì "Đồ bơi"; còn lại → "Tất cả sản phẩm". Breadcrumb `Trang chủ / <tiêu đề>`.
- **D4 `[GD]`** URL ô Đồ bơi tính lúc render: `root` và `storefront_home` chuyển sang `async`; `CatalogService.get_home_page()` thành `async`, tra khóa giới tính theo tên ("Nữ", "Nam", "Trẻ em") và trả `HomePage` với URL `…/search?gender_key=<key>&exclude_accessories=true`. Không tìm thấy giới tính → URL không có `gender_key` (vẫn `exclude_accessories=true`). `HomeCategoryTile` thêm trường tùy chọn `gender_name: str | None = None`; `home_sample.py` khai báo `gender_name` cho 3 ô, `url` giữ `"#"` làm giá trị mặc định thay thế lúc render.
- **D5 `[GD]`** Hai link "Xem tất cả sản phẩm" → `url_for('storefront_search')` không tham số (sắp xếp mặc định "Mới nhất", kể cả link dưới khối Bán chạy).
- Ô tìm kiếm ở header **không** có `required` (giữ như hiện tại) để bấm tìm với ô trống ra toàn bộ sản phẩm.

## Thay đổi theo file

| File | Thay đổi |
|---|---|
| `app/modules/catalog/schemas.py` | `SearchQuery.q` tùy chọn (D2); thêm `exclude_accessories: bool = False`; `HomeCategoryTile.gender_name`; bỏ thông điệp "Vui lòng nhập từ khóa" trong `field_errors` nếu không còn dùng. |
| `app/modules/catalog/repository.py` | `search_products` nhận filter `exclude_category_key`; thêm truy vấn khóa giới tính theo tên nếu chưa có (`list_taxonomy("genders")` đủ dùng thì không thêm). |
| `app/modules/catalog/service.py` | `search_products`: bỏ lọc từ khóa khi `q` trống; `exclude_accessories` → tra khóa danh mục "Phụ kiện" từ taxa rồi lọc loại trừ; trả `page_title` theo D3. `get_home_page` async theo D4. |
| `app/modules/catalog/router.py` | `storefront_home` async, `await catalog.get_home_page()`. |
| `app/main.py` | `root` async, `await storefront_home(...)` (giữ header `Vary: Accept` và JSON cho request không nhận HTML). |
| `app/modules/catalog/home_sample.py` | `gender_name` cho 3 ô Đồ bơi. |
| `app/modules/catalog/templates/search.html`, `_partials/listing.html`, `_partials/filter-sidebar.html` | Tiêu đề D3; input ẩn `exclude_accessories`; link "Xóa bộ lọc" D1. |
| `app/modules/catalog/templates/home.html` | Dòng 45, 60 → `request.url_for('storefront_search').path`. |
| `specs/use-cases/catalog/UC-11-search-products.md` | Bước 1 (ô tìm kiếm không bắt buộc nhập), E1, AC-10 ("Then: hiển thị toàn bộ sản phẩm hợp lệ theo bộ lọc, tiêu đề Tất cả sản phẩm"), Notes dòng về từ khóa rỗng, thêm `exclude_accessories`; changelog `v13 (2026-11-30): q trống hiển thị toàn bộ sản phẩm; thêm exclude_accessories cho ô Đồ bơi trang chủ (dev chốt)`. |
| `specs/use-cases/catalog/UC-09-view-home-page.md` | Ghi điều hướng ô Đồ bơi nữ/nam/trẻ em và "Xem tất cả sản phẩm" (chỉ nếu UC-09 có mục điều hướng; thêm dòng changelog). |
| `docs/sequence/catalog/get-search.md`, `get-home.md` | Cập nhật theo D2–D4. |
| `docs/catalog-demo.md` | Ghi `q` tùy chọn, `exclude_accessories`. |

Comment UC: giữ comment hiện có ở `storefront_search`, `search_products`; `get_home_page`/`storefront_home` thêm `# UC-09 Xem trang chủ — <luồng> (specs/use-cases/catalog/UC-09-view-home-page.md)` nếu chưa có.

## Kiểm chứng

```bash
python -c "import app.main"
git grep -n "text(" -- app/modules/catalog   # rỗng
python -m pytest -q -p no:cacheprovider tests   # Claude chạy với UC01_TEST_DATABASE_URL
```
Claude gọi HTTP trên `sobieDB`: `/api/v1/catalog/search` (không q, q rỗng, q="   ") → 200 "Tất cả sản phẩm"; `?gender_key=<Nữ>&exclude_accessories=true` → "Đồ bơi nữ", không có sản phẩm Phụ kiện; `q="áo"` như cũ; q 101 ký tự → 400; trang chủ có 3 link ô Đồ bơi đúng khóa và 2 link Xem tất cả; JSON `/` (Accept khác HTML) vẫn đúng.

## Ràng buộc cho Codex

- Đọc `AGENTS.md`. **Không dùng skill superpowers và gitnexus.**
- Không chạy lệnh git ghi; chỉ sửa/xóa file. Không sửa `infra/docker-compose.yml`. Không tải gì lên Drive hay dịch vụ ngoài.
- Không động DB/Docker/seed; không đổi `pyproject.toml`/`poetry.lock`.
- Kiến trúc 3 tầng; ORM sqlmodel, không `sqlalchemy.text`.
- Chỉ sửa file trong bảng; buộc sửa file khác thì ghi lý do.

## Câu hỏi mở

- D1–D5 `[GD]`.
- Contract: tạo `api_contract_v2.2.md` trên Drive (C03 `q` tùy chọn, thêm `exclude_accessories`) — Claude làm sau khi kiểm chứng.

## Kết quả

Thực thi 30/11/2026: Codex làm theo plan; Claude kiểm chứng. Chưa commit.

- **pytest** trên `uc01test`: `132 passed, 1 skipped`.
- **HTTP trên `sobieDB`:** trang chủ 200, 3 ô Đồ bơi trỏ `/api/v1/catalog/search?gender_key=<key>&exclude_accessories=true`, 2 link "Xem tất cả sản phẩm" trỏ `/api/v1/catalog/search`; `/` với Accept JSON vẫn trả JSON. Đồ bơi nữ 42 (45 − 3 phụ kiện), nam 30, trẻ em 30 (50 − 20 phụ kiện); search không `q` / `q=` / `q="   "` → "Tất cả sản phẩm" 199; `q=áo` → "Kết quả tìm kiếm" 80.
- **Từ khóa dài (dev chốt lại D2):** Codex lượt 2 đổi `q` thành tự cắt còn 100 ký tự; `q` 101/123 ký tự → 200, từ khóa hiển thị đúng 100 ký tự.
- **Spec:** UC-09 v9; UC-11 v8 (q trống hiển thị toàn bộ, E1 bỏ, giữ Q4 tự cắt 100 ký tự).
- **pytest** sau lượt 2: `132 passed, 1 skipped` (hai lần chạy; một lần trước đó có 1 lỗi lẻ không lặp lại).
- **Contract:** `api_contract_v2.2.md` đã tạo trên Drive.
