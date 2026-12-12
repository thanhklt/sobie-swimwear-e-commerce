# Quyết định của dev

Ghi lại các quyết định dev đã chốt trong lúc sửa code, kèm các thay đổi API chưa có trên API Contract (Drive).
Khi API Contract trên Drive được cập nhật thì đánh dấu dòng tương ứng là "Đã đồng bộ".

Nguồn: plan [`docs/plans/storefront-customer-fixes.md`](plans/storefront-customer-fixes.md).

## 03/12/2026 — Sửa lỗi trang khách hàng

### Tài khoản khách hàng (lượt A)

| # | Quyết định |
|---|---|
| D1 | Sidebar tài khoản là partial dùng chung `_customer/sidebar.html`; dữ liệu nạp qua dependency `identity.facade.load_account_summary`. Dùng ở Hồ sơ, Đơn hàng, Chi tiết đơn, Sản phẩm yêu thích. |
| D2 | Trang "Sản phẩm yêu thích" tại `/account/wishlist`, 12 sản phẩm/trang, mới thêm trước. |
| — | Sản phẩm ngừng bán trong danh sách yêu thích **không có link** tới trang chi tiết (giữ UC-38 AC-7); trang chi tiết sản phẩm ngừng bán vẫn trả 404 (UC-12). Sản phẩm hết hàng vẫn có link. |

### Bộ lọc danh mục (lượt B)

| # | Quyết định |
|---|---|
| D3 | Chỉ tiêu chí **Danh mục** chọn được nhiều giá trị: OR trong danh mục, AND giữa các tiêu chí. Giới tính, size, bộ sưu tập vẫn chọn một. Đã cập nhật UC-10, UC-11. |
| D4 | Ở trang danh mục mà đổi danh mục trong bộ lọc → chuyển sang trang tìm kiếm với `category_key` trên query. |
| D5 | Bấm checkbox danh mục thì lọc ngay; các tiêu chí khác vẫn bấm "Áp dụng bộ lọc". |
| — | ~~Trang bộ sưu tập lọc danh mục trong bộ sưu tập~~ — thay bằng quyết định "Gộp vào trang tìm kiếm" bên dưới. |
| — | D4 (trang danh mục chuyển sang trang tìm kiếm) — thay bằng quyết định "Gộp vào trang tìm kiếm" bên dưới. |

### Bảng size (lượt B)

| # | Quyết định |
|---|---|
| D6 | Trang "Bảng size" tại `/api/v1/size-guide`, là trang thông tin thứ 4 của UC-13. Số đo hardcode trong `app/modules/catalog/_hard_code_value.py`. |
| — | Chỉ có **3 bảng size theo giới tính**: Nữ, Nam, Trẻ em. Mọi sản phẩm cùng giới tính dùng chung một bảng, không tách theo danh mục, bộ sưu tập hay wetsuit. Áp cho cả trang bảng size lẫn trang chi tiết sản phẩm (đã cập nhật UC-12). |
| — | Không thêm giới tính Teen; `catalog.gender` giữ Nam, Nữ, Trẻ em, Unisex. Bảng Trẻ em gộp size Baby, Kids, Teen; size 2XL là 132–140 cm. |
| — | Size XS nữ chưa có số đo: hiện "Chưa có số đo tham khảo". |
| — | Tab Phụ kiện của trang bảng size chỉ có bảng chân vịt và bảng giày đi biển; hướng dẫn nón, khăn, túi, mút chỉ hiện ở trang chi tiết từng mẫu. |
| — | Tiêu đề bảng size ở trang chi tiết thống nhất là "Bảng size" cho cả 3 giới tính. |

### Trang chủ (lượt B)

| # | Quyết định |
|---|---|
| D8 | Nút "Khám phá sản phẩm" dẫn tới trang tìm kiếm `/api/v1/catalog/search`. |

### Gộp vào trang tìm kiếm (lượt B2, plan [`storefront-search-query-params.md`](plans/storefront-search-query-params.md))

| # | Quyết định |
|---|---|
| — | Không có endpoint riêng cho danh mục, bộ sưu tập, phụ kiện. Mọi danh sách sản phẩm là `/api/v1/catalog/search` với query parameter. Thay quyết định route riêng trong `docs/plans/catalog-listing-pages.md`. |
| — | Trang tìm kiếm luôn có tiêu đề "Tìm kiếm nâng cao". |
| D13 | Tham số bỏ hậu tố `_key` và lọc theo **tên**: `category=<tên danh mục>`, `collection=<tên bộ sưu tập>`; `gender`, `size` cũng theo tên (Q1). So khớp không phân biệt hoa thường, gộp khoảng trắng; tên không tồn tại bị bỏ qua. |
| D15 | Trang phụ kiện gộp vào trang tìm kiếm (`?category=<Phụ kiện>&group=<slug>`). |
| D16 | Bộ sưu tập chọn nhiều giá trị (OR), như danh mục. |
| Q2 | Không xử lý riêng URL cũ. Mọi URL không khớp route đang hoạt động trả cùng một template lỗi 404 (`storefront_not_found.html`, handler `unmatched_page_not_found`). |
| Q1, Q3 | Dev đồng ý: bỏ `_key` cả `gender`, `size`; checkbox bộ sưu tập tự lọc ngay. Route cũ danh mục / bộ sưu tập / phụ kiện xóa khỏi code. |

### Trang chủ (lượt C)

| # | Quyết định |
|---|---|
| D7 | Bán chạy trong tuần lấy qua Redis theo BR-002: tác vụ 10 phút ghi top 15, cache trống / Redis lỗi thì tính từ DB. "Xem tất cả" → `?best_sellers=week` (top 10). |
| D9 | Bộ sưu tập có banner tùy chọn do nhân viên nhập; không có banner thì không hiện trên trang chủ. Lệch BR Out of scope "banner tùy chỉnh" — dev chủ động mở và cho sửa BR (Q6). |
| Q4, Q5 | Banner nhập khi nhân viên tạo bộ sưu tập (sửa được sau); mỗi bộ sưu tập chỉ có 1 banner. Nhiều bộ sưu tập có banner hiển thị trong một khung trượt, xếp theo tên `[GD]`. |
| D10 | Nhân viên chọn nhiều voucher hiển thị trên trang chủ và đổi thứ tự hiển thị; thứ tự là thuộc tính mới trên bảng `promotion.promotion` (Q5). |
| D11 | Khối "Khám phá thêm" lấy 8 sản phẩm mới nhất từ DB. |
| C-Q1 | Voucher đã tạo vẫn không sửa được điều kiện; riêng thứ tự hiển thị trang chủ đổi được bằng thao tác riêng. |
| C-Q2 | Banner bộ sưu tập không ràng buộc số sản phẩm: có ảnh banner là hiện. |
| C-Q3 | `?best_sellers=week`: lấy 10 sản phẩm hợp lệ theo hạng trước, rồi mới áp bộ lọc khác. |
| C-Q4 | Tác vụ 10 phút chạy bằng `asyncio` trong `life_span`; biến `TOP_SELLERS_JOB_ENABLED` để tắt khi test. |
| C-Q5 | Khối bán chạy tối đa 4 sản phẩm để không vỡ bố cục; sửa BR dòng 26 (đang ghi 5). |
| C-Q7 | Ảnh banner tải lên bằng ô chọn file của form HTML. |
| C-Q6 | Bộ sưu tập chỉ là nhóm sản phẩm: sửa thông tin bộ sưu tập (kể cả đổi tên) không có ràng buộc; UC-17 E5 chỉ còn áp cho danh mục, giới tính, size. |
| C-Q8 | Ảnh banner lưu local ở `app/static/images/collections/` và được commit; cột banner thêm thẳng vào `init.sql`, `seed.sql`. |
| — | Không dùng migration: khi cần đổi DB thì sửa trực tiếp `infra/postgres/init.sql` và `seed.sql`. |
| — | "Xóa bộ lọc" trên trang tìm kiếm về `/api/v1/catalog/search` không tham số (toàn bộ sản phẩm). |

### Cache danh sách sản phẩm (lượt D)

| # | Quyết định |
|---|---|
| D-Q1 | Redis lưu **danh sách sản phẩm** (dữ liệu để lọc và hiện thẻ), không lưu kết quả từng lượt tìm kiếm. Trang tìm kiếm và trang chủ lấy danh sách từ Redis rồi tự lọc, sắp xếp, phân trang thay vì truy vấn DB. Thay cách "số phiên bản catalog, TTL 5 phút" của BR dòng 67–70. |
| D-Q2 | Không lưu chi tiết sản phẩm: trang chi tiết vẫn đọc DB. Khối Bán chạy và `?best_sellers=week` vẫn đọc trạng thái sản phẩm từ DB (UC-09 AC-25). Trang nhân viên không cache. |
| D-Q7 | **Mọi sản phẩm trong danh sách có TTL 1 giờ**: cả danh sách nằm trong key `catalog:products`, `SET … EX 3600`. Key `catalog:taxa` (danh mục, bộ sưu tập kèm banner, giới tính, size) cũng 1 giờ. Key `catalog:home_vouchers` hết hạn ở mốc bắt đầu / kết thúc gần nhất của voucher, tối đa 1 giờ. |
| — | Lệch BR dòng 73, 114, 193 và UC-11 AC-14 "kết quả tìm kiếm không cache" — dev chủ động đổi vì mọi danh sách đã gộp vào trang tìm kiếm (lượt B2). |

**Luồng cache (cache-aside, xóa key khi ghi):**

```text
Ghi:  cập nhật DB → commit thành công → DEL key liên quan trong Redis
      (DB rollback → không DEL; DEL lỗi → ghi log, vẫn báo thành công, không rollback; dữ liệu cũ tối đa tới hết TTL 1 giờ)

Đọc:  GET key trong Redis
        ├─ có  → dùng dữ liệu trong Redis
        └─ không có (cache miss) → query DB → SET key kèm TTL → trả cho user chính dữ liệu vừa query (không GET lại Redis)
      Redis lỗi khi GET hoặc SET → dùng dữ liệu query thẳng từ DB, không trả 500
```

- Không dùng "cập nhật Redis" (write-through) vì hai thao tác ghi gần nhau có thể ghi đè bản mới bằng bản cũ; `DEL` không phụ thuộc thứ tự,
  và chỗ ghi không cần biết cách dựng cache.
- Khe hở đã biết `[GD]`: một request đọc DB ngay trước commit rồi `SET` sau `DEL` → bản cũ nằm tới hết TTL. Hiếm, chấp nhận.
- Nhiều request cùng cache miss (cache stampede): không khóa ở quy mô demo `[GD]`.
- Đề xuất Claude, dev cho chạy Codex 03/12/2026: chỉ `DEL` khi đặt hàng / giao thất bại làm một biến thể chuyển giữa còn và hết hàng,
  hoặc voucher hết lượt (D-Q3); module khác gọi `DEL` qua `catalog.facade` (D-Q4); `Cache-Control` file tĩnh để lượt riêng (D-Q5);
  không đặt giới hạn bộ nhớ Redis (D-Q6).

**Đối chiếu khi thực thi Lượt D (03/12/2026):**

- [GD] Menu điều hướng giữ điều kiện nhóm có sản phẩm `ACTIVE`, kể cả sản phẩm chưa có biến thể hợp lệ. `catalog:taxa` lưu tập nhóm này. Khi thay đổi danh mục/bộ sưu tập của sản phẩm `ACTIVE`, thay đổi trạng thái hoặc xóa sản phẩm, xóa thêm `catalog:taxa` sau commit để nhóm điều hướng được nạp lại.
- **D-Q9 (dev chốt 03/12/2026):** trang tìm kiếm sắp xếp "Giá tăng/giảm dần", lọc khoảng giá và miền thanh giá theo giá thấp nhất sau khuyến mãi theo sản phẩm (`ROUND_HALF_UP`), khóa phụ `product_id ASC`, đúng UC-10 AC-4/AC-6, UC-11 AC-6. Thẻ trang tìm kiếm dùng chung thẻ trang chủ: giá gốc gạch ngang, giá sau giảm, nhãn `-x%`, nhãn "Hết hàng".
- **D-Q8 (dev chốt 03/12/2026):** Redis tắt hoặc lỗi → coi như không có dữ liệu trong Redis (cache miss), đọc DB. Không thêm cơ chế ngắt mạch / thử lại sau một khoảng thời gian; chấp nhận request chậm hơn trong lúc Redis sập.
- Route tìm kiếm hiện có `Cache-Control: private, no-cache` và không có `ETag` hay `Vary: HX-Request`. AC-14 của UC-11 phản ánh header hiện hành, theo yêu cầu giữ nguyên HTTP header.
- [GD] UC-22/24 dự kiến xóa `catalog:home_vouchers` sau commit khi hủy đơn làm voucher từ hết lượt thành còn lượt. Chờ xác nhận khi triển khai hủy đơn.
- API Contract v2.2 trên Drive vẫn mô tả C03 truy vấn bằng từ khóa theo từng request. Mô tả luồng cache ở trên áp dụng cho bản triển khai Lượt D.

### Thêm nhanh vào giỏ từ thẻ sản phẩm (Lượt E, dev chốt 03/12/2026)

| # | Quyết định |
|---|---|
| E-Q1 | Đưa tính năng vào phạm vi BR-GIAIDOAN1 và các UC liên quan. Luồng thêm nhanh dùng UC-18 1a. |
| E-Q2 | Một biến thể ACTIVE có giá > 0 hiện một nút "Thêm vào giỏ hàng", kể cả khi tên size khác OSFA. Từ hai biến thể hợp lệ, hiện các nút theo thứ tự size của trang chi tiết và khóa, gạch chéo nút hết hàng. |
| E-Q3 | Thiết bị có hover mở khung khi rê chuột hoặc đưa tiêu điểm bàn phím vào thẻ. Thiết bị không có hover dùng nút "+" ở góc dưới phải ảnh để mở hoặc đóng khung. Chạm ra ngoài đóng khung. |
| E-Q4 | Thêm 1 sản phẩm thành công thì cập nhật số giỏ, phát `sobie:open-cart` và hiện "Đã thêm size …" hoặc "Đã thêm vào giỏ hàng". |
| E-Q5 | Thẻ hết hàng mọi size hoặc không có mã sản phẩm trong danh sách cache sẽ ẩn khung. |
| E-Q6 | Danh sách biến thể hợp lệ, tên size và trạng thái còn hàng nằm trong `catalog:products`. Payload cũ thiếu `variants` được dựng lại khi đọc. Giữ TTL và các điểm `DEL` sau commit của Lượt D. Giao diện dùng dữ liệu có sẵn trong HTML khi mở khung. |

- [GD] Giữ mã giỏ vãng lai và cập nhật badge của khung thêm nhanh riêng để bảo toàn xử lý lựa chọn size, số lượng và trạng thái của trang chi tiết.

### Dữ liệu test

- Tài khoản test `admin123@gmail.com`, `nhanvien123@gmail.com`, `khachhang123@gmail.com` (mật khẩu ghi trong `README.md` gốc), tạo bởi `infra/postgres/seed.sql`.

## 04/12/2026 — Quyết định sau merge PR #35

| # | Quyết định |
|---|---|
| — | Bán chạy trang chủ dùng `get_top_sellers`, `refresh_top_sellers_cache` và `compute_top_sellers`. Top 15 chỉ tính các đơn chuyển sang Giao thành công trong 168 giờ UTC theo UC-09 AC-8–AC-13. Khi đồng hạng về số lượng, ưu tiên lần giao thành công gần nhất rồi `product_id` tăng dần. |
| — | Sau khi commit xác nhận phiếu nhập kho, inventory gọi `catalog.facade.bump_catalog_version()`. Facade gửi `INCR catalog:version`, rồi `DEL catalog:products` khi `INCR` thành công. Lỗi Redis được ghi log và kết quả xác nhận vẫn thành công. |

## 04/12/2026 — Ngăn giỏ cho khách vãng lai (Lượt F, dev chốt)

| # | Quyết định |
|---|---|
| GD-1 | Ngăn giỏ của Khách hàng và khách vãng lai đều hiện nhãn "Hết hàng" theo UC-18 AC-7. Số lượng và tạm tính trong phản hồi xem giỏ chỉ tính dòng còn bán và còn hàng. |
| GD-2 | Mỗi request xem giỏ hoặc xem trước giảm giá cho giỏ vãng lai nhận tối đa 100 dòng đầu vào. |
| GD-3 | Cộng dồn số lượng của các `variant_key` trùng, với tổng tối đa 2.147.483.647 cho mỗi khóa. |
| GD-4 | `POST /api/v1/storefront/shopping/cart/guest-view` dùng được với mọi loại phiên và chỉ đọc dữ liệu công khai. Giá và trạng thái lấy từ server. |
| GD-5 | Ngăn giỏ vãng lai dùng chung giao diện với Khách hàng, gồm ô voucher và dòng giảm giá. Khi bấm "Thanh toán", khách đăng nhập hoặc tạo tài khoản rồi quay lại checkout. |
| GD-6 | Báo giá ngăn giỏ và checkout chỉ cộng dòng `sellable and in_stock` vào tạm tính và tính giảm giá trên số đó. |

## 04/12/2026 — Trang đặt hàng thành công sau checkout COD (Lượt G, dev chốt)

| # | Quyết định |
|---|---|
| GD-2 | Đặt hàng QR thành công chuyển 303 tới chi tiết đơn có VietQR theo UC-20 Main 4. |
| GD-3 | Liên kết "Chi tiết đơn hàng" trên trang đặt hàng thành công mở trong tab hiện tại. |
| GD-5 | Khi đơn đã rời trạng thái "Chưa xử lý" (PENDING), trang đặt hàng thành công chuyển 303 sang chi tiết đơn. |

## 07/12/2026 — Sidebar dùng chung và file tĩnh

| # | Quyết định |
|---|---|
| D17 | Template sidebar theo vai trò đặt tại `app/shared/web/templates/_{admin,employee,customer}/sidebar.html` và dùng id `side-bar`. CSS đặt tại `app/shared/static/css/_{admin,employee,customer}/sidebar.css`, phục vụ qua `/static/shared`. Module không chép lại hay ghi đè rule sidebar. |
| D18 | Nạp CSS bằng `<link>` và JS bằng `<script src>` tới file tĩnh qua `request.url_for(<mount>, path=…)`. Không nhúng CSS/JS bằng Jinja include, không viết `<style>` trong template và không đặt file `.css`, `.js` trong `templates/`. Không đánh phiên bản `?v=` theo quyết định ngày 07/12/2026. |

## 07/12/2026 — Trang hóa đơn nhân viên UC-27 (dev chốt giữ như hiện tại)

| # | Quyết định |
|---|---|
| H-1 | Khung danh sách hóa đơn bên trái cao `clamp(320px, calc(100vh - 240px), 680px)`, tự cuộn, tiêu đề bảng dính trên cùng. |
| H-2 | Mở hóa đơn bằng `?selected=` mà bộ lọc hiện tại ẩn hóa đơn đó (và không có `page`) thì bỏ bộ lọc, hiện hóa đơn kèm thông báo "Đã bỏ bộ lọc để hiển thị hóa đơn …". Không tìm thấy thì báo "Không tìm thấy hóa đơn …" và không hiện hóa đơn khác. |
| H-3 | URL vẫn giữ các tham số bộ lọc cũ sau khi server bỏ bộ lọc ở H-2. |
| H-4 | Nút "Đặt lại" trên mobile giữ bố cục hiện tại. |
| H-5 | Bản in hóa đơn giữ phần đầu hiển thị mã hóa đơn; ẩn sidebar, thanh portal, bộ lọc và danh sách. |

## 07/12/2026 — Màn hình Quản lý đơn hàng dạng main–sub (UC-23 v15)

| # | Quyết định |
|---|---|
| O-1 | Danh sách đơn bên trái (~40%), chi tiết đơn đang chọn bên phải (~60%) trên cùng trang `/admin/orders`; hẹp hơn 960px thì xếp dọc. Danh sách 5 cột: Mã đơn / Ngày đặt, Khách hàng, Tổng tiền, Trạng thái, PTTT; 10 đơn/trang. Thay layout 8 cột của UC-23 v13, bỏ bản sửa review "8 cột". |
| O-2 | Đơn đang chọn nằm trong query `selected`. Không có `selected` thì chọn đơn đầu trang. Có `selected` mà không có `page` thì mở trang chứa đơn đó trong danh sách đã lọc (cùng thứ tự `order_created_date desc, order_code desc`). Link phân trang không mang `selected` nên đổi trang sẽ chọn đơn đầu trang mới. |
| O-3 | Bỏ trang chi tiết riêng `detail.html` và popup chi tiết. `GET /admin/orders/{mã}` trả 303 sang `/admin/orders?selected={mã}` (giữ `notice`/`error`/`cancel_error`), mã không tồn tại thì trang 404. |
| O-4 | Xác nhận / Hủy / Bàn giao nhận `next` (URL danh sách đang xem) và quay về đúng danh sách đó với `selected` là đơn vừa thao tác. Lý do hủy không hợp lệ trả 422 với trang danh sách đang xem, mở lại hộp thoại hủy kèm lỗi. |
| O-5 | Empty state giữ "Không tìm thấy đơn hàng phù hợp" theo spec; khung chi tiết hiện "Chưa có đơn hàng được chọn". |
| O-6 | Nhãn bộ lọc: "Ngày đặt", "PTTT", "Tổng thanh toán"; thứ tự Tìm kiếm → Ngày đặt → Trạng thái → PTTT → Tổng thanh toán → Đặt lại. |

Giả định chờ dev duyệt:

- [GD] Bảng tổng tiền chỉ hiện dòng "Giảm giá sản phẩm" khi lớn hơn 0 (= tổng giảm giá − giảm giá đơn); dòng "Giảm giá đơn" luôn hiện ("—" khi bằng 0). Cột "Giảm giá" từng dòng sản phẩm lấy từ `net_line_amounts`, đã gồm phần giảm giá đơn được phân bổ, giống trang chi tiết cũ.
- [GD] Khi đơn được chọn không còn nằm trong danh sách đã lọc (ví dụ vừa hủy một đơn trong khi đang lọc "Chưa xử lý"), khung chi tiết vẫn hiện đơn đó nhưng không có dòng nào được tô.
- [GD] "Khách hàng" trong khối D lấy tên tài khoản (`account_name`, rỗng thì email), "Người nhận" lấy `order_customer_name`; người thực hiện trên timeline lấy tên tài khoản của `changed_by`.

## 07/12/2026 — Ảnh dòng hàng trong panel Chi tiết hóa đơn (UC-27 v8)

| # | Quyết định |
|---|---|
| I-1 | Panel chi tiết hóa đơn chỉ đọc ảnh từ snapshot (UC-27 Notes), không tra ảnh hiện tại của catalog; bỏ `_enrich_invoice_images`. Chi tiết đơn hàng vẫn lấy ảnh hiện tại từ catalog vì đơn không phải snapshot. |
| I-2 | Dòng có ảnh trong snapshot hiện ảnh 40×40 bên trái tên; không có ảnh hoặc ảnh tải lỗi hiện placeholder 40×40. |
| I-3 | Ảnh và placeholder ẩn khi in hóa đơn. |
| I-4 | `seed.sql` lưu `image_url` (ảnh gallery đầu tiên của sản phẩm) vào snapshot hóa đơn mẫu cho khớp UC-26 v8 và `ordering.service`. |

## Thay đổi API chưa có trên API Contract (Drive)

| Endpoint | Thay đổi | Đồng bộ Drive |
|---|---|---|
| `POST /api/v1/storefront/shopping/cart/items` | Lượt E thêm nguồn gọi từ thẻ sản phẩm với `quantity: 1`, dùng hợp đồng JSON hiện hành. API Contract v2.2 trên Drive vẫn mô tả S2 cho Khách với mảnh giỏ và chưa ghi `guest_quantity` hay phản hồi JSON cho khách vãng lai. | Chưa |
| `GET /account/wishlist` (name `customer_wishlist`) | Mới. Trang HTML "Sản phẩm yêu thích", query `page` (sai hoặc < 1 → 1, vượt số trang → trang cuối). Khách vãng lai → 303 tới đăng nhập kèm `return_url`; phiên không phải khách hàng → 403. | Chưa |
| `GET /api/v1/catalog/search` (name `storefront_search`) | Trang danh sách sản phẩm duy nhất. Query: `q`, `category` và `collection` lặp theo tên, `group` theo slug nhóm phụ kiện, `gender` và `size` theo tên, `min_price`, `max_price`, `sort`, `page`, `exclude_accessories`, `best_sellers=week`. Với bán chạy, giới hạn 10 sản phẩm hợp lệ theo hạng trước khi áp dụng các tiêu chí khác. "Xóa bộ lọc" trở về đường dẫn không tham số. Bỏ qua từng tên lạ hoặc slug lạ. Thay C02, C21 và C22. | Chưa |
| `GET /api/v1/size-guide` (name `storefront_size_guide`) | Mới. Trang thông tin "Bảng size"; có header `HX-Request` → trả fragment, không có → trang đầy đủ (như các trang thông tin UC-13). | Chưa |
| `GET /products/{product_id}` | Bảng size chọn theo giới tính sản phẩm (3 bảng), phụ kiện giữ hướng dẫn riêng. | Chưa |
| `GET /api/v1/catalog/staff/taxonomy/collections` và `POST /api/v1/catalog/staff/taxonomy/collections`, `POST /api/v1/catalog/staff/taxonomy/collections/{key}/edit` | Tab Bộ sưu tập có ảnh xem trước. Form tạo và sửa dùng `multipart/form-data` với `name`, tệp `banner_image`, `banner_description`, `remove_banner`. Sửa bộ sưu tập không kiểm tra sản phẩm đang dùng. | Chưa |
| `GET /admin/promotions` | Danh sách có cột "Trang chủ" và form đặt hoặc gỡ thứ tự trên dòng voucher. | Chưa |
| `POST /admin/promotions/create` và `POST /admin/promotions/validate` | Voucher nhận thêm trường tùy chọn `home_order_no` (số nguyên dương). Popup xác nhận hiển thị thứ tự trang chủ. | Chưa |
| `POST /admin/promotions/{promotion_id}/home-order` (name `promotion_home_order`) | Chỉ Nhân viên, chỉ voucher CODE. Form `home_order_no` nhận số nguyên dương hoặc trống để gỡ, chỉ ghi cột thứ tự trang chủ. | Chưa |

## Chờ dev quyết định

- File tĩnh `/static/...` chưa có `Cache-Control`: trình duyệt giữ bản JS/CSS cũ sau khi đổi code.

## 09/12/2026 — Thanh toán, trạng thái sản phẩm và giá bán

| Quyết định | Nội dung |
|---|---|
| Thanh toán | Giai đoạn 1 dùng COD. Lựa chọn QR hiện mờ với nhãn “Sắp ra mắt”. Thanh toán QR, đối soát SePay và tự hủy đơn QR quá hạn thuộc giai đoạn 2. |
| Trạng thái bán | Chỉ sản phẩm có trạng thái Đang bán hoặc Ngừng bán. Nhân viên đổi trạng thái bất cứ lúc nào. Ngừng bán chặn mua tất cả size. |
| Bảo toàn sản phẩm | Nhân viên giữ lại sản phẩm và biến thể đã tạo. Portal sử dụng Ngừng bán để dừng bán và bảo toàn bản ghi, SKU, tồn kho, liên kết giao dịch. |
| Giá bán theo size | Giá bán độc lập với giá nhập và giá vốn. Nhân viên có thể đặt hoặc sửa giá ở cả hai trạng thái sản phẩm, kể cả sau xác nhận nhập. Đơn đã đặt giữ đơn giá tại thời điểm đặt. |

## 09/12/2026 — Tải ảnh sản phẩm lên Cloudflare R2 (UC-14)

| Quyết định | Nội dung |
|---|---|
| Lưu ảnh | Nhân viên chọn một hoặc nhiều tệp khi tạo sản phẩm hoặc chỉnh bộ ảnh. Backend tải tệp lên bucket Cloudflare R2 đang dùng cho ảnh sản phẩm. PostgreSQL lưu URL công khai tại `catalog.gallery.gallery_url`. |
| Đường dẫn | `/product-image/{product_id}/{uuid.uuid4().hex}.{định_dạng}`. `product_id` là mã sản phẩm như `SP-0123`. Tên tệp có 32 ký tự hex viết thường. Phần mở rộng lấy theo định dạng thực tế của tệp. |
| Thứ tự | `gallery_order_no` quyết định thứ tự hiển thị. Ảnh ở vị trí 1 là ảnh đại diện. Đổi thứ tự giữ nguyên URL R2. Ảnh đã lưu tiếp tục hiển thị theo URL hiện có. |
| Lưu trọn lô | Nếu lần lưu thất bại, dữ liệu Gallery trước đó được bảo toàn. Chỉ dọn object do luồng này tạo khi cơ sở dữ liệu xác nhận URL đã hết tham chiếu. |
| Giới hạn tải | JPEG, PNG hoặc WebP, tối đa 5 MB mỗi ảnh, theo cùng giới hạn với banner UC-17. |
| Cấu hình | Backend dùng `R2_BUCKET`, `R2_ENDPOINT`, `R2_ACCESS_KEY_ID` và `R2_SECRET_ACCESS_KEY` để ghi ảnh. Storefront dùng URL tạo từ `R2_PUBLIC_BASE_URL`. |

Hai endpoint `POST /api/v1/catalog/staff/products/new` và `POST /api/v1/catalog/staff/products/{product_key}/gallery` nhận tệp qua `multipart/form-data`. Quy tắc khóa Gallery sau xác nhận nhập và bảo vệ ảnh cuối của sản phẩm đang bán tiếp tục áp dụng.
