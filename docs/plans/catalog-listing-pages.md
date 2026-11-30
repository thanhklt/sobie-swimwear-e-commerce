# Plan: Dùng lại trang tìm kiếm cho các trang danh mục, bộ sưu tập, phụ kiện

> **Dev chốt hướng 30/11/2026 (chat) và yêu cầu giao Codex ngay; D1–D5 là chi tiết agent chọn `[GD]`.** Nhánh `feature/catalog-listing-pages` (tạo từ `main` `dca1233`).
> Chốt: (1) menu Sản phẩm dẫn tới C02 `/api/v1/catalog/categories/{category_key}/products`; bỏ hẳn route `/san-pham/{kind}/{group_key}`, không redirect; (2) bộ sưu tập dùng route mới `/api/v1/catalog/collections/{collection_key}/products`, xóa route cũ; (3) phụ kiện dùng route mới `/api/v1/catalog/accessories` (query `group=<slug>`), xóa `/phu-kien`; (4) sau khi xong, tạo `api_contract_v2.1.md` trên Drive cho khớp route mới.

## Goal

Ba trang menu storefront (danh mục, bộ sưu tập, phụ kiện) dùng chung layout của trang tìm kiếm (`catalog/_partials/listing.html`): sidebar lọc giá/danh mục/giới tính/size/bộ sưu tập, sắp xếp, phân trang. Không còn trang danh sách đơn giản `product_group.html`.

## Hiện trạng

| Trang | Route | Template | Ghi chú |
|---|---|---|---|
| Tìm kiếm (tham chiếu) | `GET /api/v1/catalog/search` (C03) | `search.html` → `_partials/listing.html` | Sidebar + sort + phân trang |
| Danh mục có lọc | `GET /api/v1/catalog/categories/{category_key}/products` (C02) | `category_products.html` → `listing.html` | Đã có, menu chưa dẫn tới |
| Nhóm danh mục/bộ sưu tập | `GET /san-pham/{kind}/{group_key}` | `product_group.html` | Danh sách đơn giản; menu + breadcrumb chi tiết dẫn tới |
| Phụ kiện | `GET /phu-kien?nhom=` | `product_group.html` | Nhóm cố định trong `accessory_groups.py`, lọc theo tên |

Nơi dẫn tới route cũ: `router.storefront_navigation` (JSON menu Sản phẩm/Bộ sưu tập), `_storefront/header.html` (menu Phụ kiện), `_storefront/footer.html` (link Phụ kiện), `product_detail.html` dòng 16 (breadcrumb danh mục), `product_group.html`. Test hiện có không gọi route cũ.

## Checklist UI (tham chiếu: trang tìm kiếm — dev chỉ định)

| Vai trò | Cách viết | Căn cứ |
|---|---|---|
| Khung trang | `{% extends "catalog/_partials/listing.html" %}` + `storefront.html` | trang tham chiếu |
| Breadcrumb | `nav.product-group__breadcrumb`: `Trang chủ / [Nhóm cha /] Tên` — nhóm cha "Bộ sưu tập" hoặc "Phụ kiện" (không link) như `product_group.html` cũ | trang cũ + tham chiếu |
| Tiêu đề, số kết quả, sắp xếp | giữ của `listing.html` | tham chiếu |
| Lưới thẻ | `_partials/catalog_card.html` | tham chiếu |
| Sidebar | `_partials/filter-sidebar.html`, mở rộng cho chế độ trang (xem D2–D3) | tham chiếu |
| Trống / phân trang | giữ của `listing.html` | tham chiếu |
| `active_nav` | `products` / `collections` / `accessories` | header hiện có |
| CSS/JS | `catalog-listing.css`, `catalog-filters.js`; không thêm literal màu/khoảng cách mới — chỉ dùng class sẵn có (`filter-category`, `filter-choice`, `filter-group`) | tham chiếu |

## Quyết định chi tiết `[GD]` (agent chọn, chờ dev xem lại)

- **D1 `[GD]` Route mới** (prefix `/api/v1/catalog`, router `storefront_router`, cùng `CatalogStorefrontRoute` → lỗi query trả HTML 400, không JSON 422):
  - `GET /collections/{collection_key}/products` — tên route `storefront_collection_products`; query `gender_key`, `size_key`, `sort`, `page`, `min_price`, `max_price`. 200; 400 query sai; 404 bộ sưu tập không tồn tại.
  - `GET /accessories` — tên `storefront_accessories` (giữ tên cũ để `url_for` ở header/footer vẫn đúng); query `group` (slug trong `ACCESSORY_GROUPS`, tùy chọn) + `gender_key`, `size_key`, `collection_key`, `sort`, `page`, `min_price`, `max_price`. Lọc: danh mục tên "Phụ kiện" AND (nếu có `group`) tên sản phẩm khớp `name_patterns` của nhóm (`ILIKE`). 200; 400 `group` không hợp lệ hoặc query sai; 404 khi DB không có danh mục "Phụ kiện".
- **D2 `[GD]` Sidebar theo chế độ trang** (biến `listing_mode` = `search` | `category` | `collection` | `accessories`):
  - `category`, `search`: như hiện tại.
  - `collection`: nhóm "Bộ sưu tập" đổi thành nút điều hướng giống nhóm "Danh mục" (`formaction` tới `storefront_collection_products`, `aria-current` mục đang xem), mở sẵn; bỏ radio `collection_key`. Nhóm "Danh mục" giữ nút điều hướng sang C02 như hiện tại (không lọc kết hợp danh mục trong trang bộ sưu tập).
  - `accessories`: nhóm "Danh mục" thay bằng nhóm "Nhóm phụ kiện" mở sẵn: radio `group` ("Tất cả" + 11 nhóm từ `ACCESSORY_GROUPS`, giữ thứ tự khai báo). Các nhóm Giới tính/Size/Bộ sưu tập giữ radio.
  - "Xóa bộ lọc" về đúng path trang hiện tại (giữ `q` khi tìm kiếm).
- **D3 `[GD]` Tiêu đề**: danh mục = tên danh mục; bộ sưu tập = tên bộ sưu tập; phụ kiện = tên nhóm nếu có `group`, không thì "Phụ kiện".
- **D4 `[GD]`** Menu JSON `/api/v1/catalog/navigation`: `url` của `danh-muc` → `storefront_category_products`, `bo-suu-tap` → `storefront_collection_products`. Menu Phụ kiện ở header: link `?group=<slug>`; "Xem tất cả phụ kiện" và ảnh chân vịt (`?group=chan-vit`) theo route mới. Footer "Phụ kiện" giữ `url_for('storefront_accessories')`.
- **D5 `[GD]`** Breadcrumb danh mục ở `product_detail.html` → `storefront_category_products`.

## Thay đổi theo file

| File | Thay đổi |
|---|---|
| `app/modules/catalog/router.py` | Xóa `storefront_catalog_group`, `storefront_accessories` cũ (`/phu-kien`), các `register_validation_page` của hai route này và `_GROUP_NOT_FOUND`; thêm 2 route D1 vào `storefront_router`; sửa `storefront_navigation` (D4); bỏ import không còn dùng. |
| `app/modules/catalog/schemas.py` | Xóa `CatalogGroupParams`, `AccessoryQuery`; thêm `CollectionProductsParams(collection_key: UUID)`, `CollectionProductListQuery` (như `ProductListQuery` nhưng không có `collection_key`), `AccessoryListQuery(ProductListQuery)` thêm `group: Literal[...] | None` lấy từ khóa `ACCESSORY_GROUPS`. Giữ `CatalogGroupKind`, `CatalogGroup` (menu JSON vẫn dùng). |
| `app/modules/catalog/service.py` | `_list_storefront_products` nhận thêm `collection_key`, `accessory_group`; thêm `list_collection_products(collection_key, query)` (404 nếu không có), `list_accessories(query)` (404 nếu thiếu danh mục "Phụ kiện"); trả thêm `listing_mode`, `group_name`, `accessory_groups`, `active_group`. Xóa `get_catalog_group`, `get_accessory_index`, `get_accessories_by_group` nếu không còn ai gọi (kiểm tra `get_product_detail` vẫn dùng `list_accessories` của repository). |
| `app/modules/catalog/repository.py` | `search_products` nhận thêm filter `name_patterns` (OR các `ILIKE`); xóa `find_group_name`, `list_group_products`, `list_accessories_by_group`, `list_accessory_cards`, `_GROUP_COLUMNS` nếu không còn dùng. Giữ `list_accessories` (trang chi tiết dùng). |
| `app/modules/catalog/templates/_partials/listing.html` | Breadcrumb có nhóm cha (D3), giữ phần còn lại. |
| `app/modules/catalog/templates/_partials/filter-sidebar.html` | Chế độ trang (D2). |
| `app/modules/catalog/templates/collection_products.html`, `accessories.html` | Mới, `extends listing.html`, đặt `title`, `active_nav`, `breadcrumb_parent`. |
| `app/modules/catalog/templates/product_group.html` | Xóa. |
| `app/modules/catalog/templates/product_detail.html` | D5. |
| `app/shared/web/templates/_storefront/header.html`, `footer.html` | D4. |
| `docs/sequence/catalog/` | Xóa `get-product-group.md`; viết lại `get-accessories.md` cho `GET /api/v1/catalog/accessories`; thêm `get-collection-products.md`; sửa `get-navigation.md` (URL mới, bỏ link `get-product-group.md`), `get-product-detail.md` nếu nhắc breadcrumb. |
| `docs/catalog-demo.md` | URL mới. |

Comment UC: `storefront_collection_products`, `storefront_accessories` (router) và `list_collection_products`, `list_accessories` (service): `# UC-10 Xem sản phẩm theo danh mục — <luồng> (specs/use-cases/catalog/UC-10-browse-category.md)`.

## Kiểm chứng

```bash
python -c "import app.main"
git grep -n "storefront_catalog_group\|/phu-kien\|/san-pham/\|product_group\|nhom=" -- app docs/sequence   # rỗng
python -m pytest -q -p no:cacheprovider tests   # cần UC01_TEST_DATABASE_URL (uc01test) — Claude chạy
```
Claude gọi HTTP: C02, collections (đúng/sai key → 200/404, query sai → 400), accessories (không group, `group=kinh-boi`, `group=xx` → 400), lọc giá/sort/phân trang trên cả 3; menu JSON trả URL mới; `/san-pham/...`, `/phu-kien` → 404; xem giao diện desktop + 375px.

## Ràng buộc cho Codex

- Đọc `AGENTS.md`. **Không dùng skill superpowers và gitnexus.**
- Không chạy lệnh git ghi (`add`, `rm`, `commit`, `checkout`, `switch`, `reset`, `stash`, `push`); chỉ sửa/xóa file. Không sửa `infra/docker-compose.yml`.
- Không động DB/Docker/seed, không đổi `pyproject.toml`/`poetry.lock`.
- Kiến trúc 3 tầng; repository dùng ORM sqlmodel, không `sqlalchemy.text`; tiền `int` VND.
- Không đổi hành vi C02, C03, trang chủ, chi tiết sản phẩm (ngoài link breadcrumb), giỏ hàng, portal nhân viên.
- Chỉ sửa file trong bảng; buộc sửa file khác thì ghi lý do.

## Ngoài phạm vi

- Test AC mới. Liên kết `#` ở trang chủ/footer (Đồ bơi nữ/nam/trẻ em…). Nhóm phụ kiện trong DB.

## Câu hỏi mở

- D1–D5 `[GD]` (chi tiết giao diện agent tự chọn).
- Contract: tạo `api_contract_v2.1.md` trên Drive — thêm 2 route mới, bỏ `/san-pham/{kind}/{group_key}` và `/phu-kien`, sửa mô tả `/api/v1/catalog/navigation`.

## Kết quả

Thực thi 30/11/2026: Codex làm theo plan; Claude kiểm chứng. Chưa commit.

- **Route:** C21 `GET /api/v1/catalog/collections/{collection_key}/products`, C22 `GET /api/v1/catalog/accessories?group=`; `/san-pham/...` và `/phu-kien` trả 404, không chuyển hướng. Menu JSON, menu Phụ kiện (`?group=`), breadcrumb chi tiết sản phẩm và ô Phụ kiện trang chủ (`home_sample.py`, ngoài bảng plan) trỏ URL mới.
- **pytest** trên `uc01test`: `132 passed, 1 skipped`.
- **HTTP trên `sobieDB`:** danh mục 200; bộ sưu tập 200, lọc/sắp xếp 200, khóa không tồn tại 404, `gender_key` sai 400; phụ kiện 200 (97 sản phẩm, sidebar 12 lựa chọn nhóm), `group=kinh-boi` 200 (17), `group=xx` 400, `page` vượt số trang về trang cuối; trang chủ, chi tiết 200.
- **Giao diện:** ba trang dùng `listing.html` + sidebar; breadcrumb `Trang chủ / Bộ sưu tập|Phụ kiện / <tên>`.
- **Lệch nhỏ:** `collection_key` sai định dạng trả 404 (C02 trả 400 với `category_key` sai định dạng).
- **Contract:** `api_contract_v2.1.md` đã tạo trên Drive (C21, C22; bỏ hai route cũ).
