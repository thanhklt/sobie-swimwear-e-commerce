# Catalog demo

Phạm vi đã chốt ngày 26/11/2026: catalog và UI HTML; không mở rộng inventory, ordering, promotion, reporting, shopping hoặc identity. Trang thông tin dùng `/api/v1/about`, `/api/v1/policy` và `/api/v1/faq` theo quyết định ngày 30/11/2026.

## Chạy

1. Cài dependency đã khóa: `poetry install --no-root`.
2. Chuẩn bị PostgreSQL bằng hướng dẫn hiện có trong README. Database mới chạy `infra/postgres/init.sql` rồi `seed.sql`; `init.sql` đã bật extension `unaccent` và tạo các unique index chuẩn hóa tên. Database tạo từ `init.sql` cũ (thiếu `unaccent`) cần tạo lại từ `init.sql` hiện tại. Database màu × size cũ cần chuyển dữ liệu riêng.
3. Chép `.env.example` thành `.env`, điền DATABASE_URL đúng database thực tế (Compose mặc định dùng sobieDB), SECRET_KEY và các cấu hình có sẵn.
4. Đặt `CATALOG_DEMO=true` trong `.env` để dùng vai trò Nhân viên không đăng nhập. Chỉ bật trên máy demo.
5. Chạy `poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000`.
6. Mở trang chủ tại http://127.0.0.1:8000/ hoặc portal tại http://127.0.0.1:8000/api/v1/catalog/staff/products.

`CATALOG_DEMO` mặc định là `false`. Portal dùng vai trò Nhân viên và cookie `portal_session`. GET thiếu phiên chuyển đến `/api/v1/identity/portal/login`. POST thiếu phiên trả HTML 401 kèm liên kết đăng nhập. URL gốc `/` trả trang chủ khi `Accept` chứa `text/html` và trả JSON cho request API.

## Có thể thử trực tiếp

### Thay bộ dữ liệu demo

`python infra/postgres/seed_catalog_demo.py` tạo `.artifact/catalog-demo-seed.sql` từ sản phẩm nhập, giá và gallery đã có trong `seed.sql`, không kết nối hay tự ghi database. SQL chỉ cho phép chạy trong database tên `catalog_demo`; khi chạy sẽ xóa dữ liệu ứng dụng cũ của database demo trong một transaction rồi tạo bộ catalog mới. Sao lưu trước khi nạp nếu cần giữ dữ liệu đang thử. Không chạy lại seed gốc trên database đã có dữ liệu.

Bộ mới theo seed main có 197 sản phẩm ACTIVE, 501 biến thể, 1.241 ảnh và 9 danh mục; mỗi biến thể có dòng tồn kho ban đầu bằng 0. Dùng schema size-only của main; không tự chuyển đổi database màu × size cũ. Không tạo tài khoản hoặc đơn hàng mới; truy cập qua `CATALOG_DEMO=true`.

Các ảnh của bộ nhập dùng URL bên ngoài có sẵn trong repo. Khi nạp ngày 28/11/2026, URL ảnh đại diện kiểm tra trả 403; dữ liệu sản phẩm/giá vẫn hiển thị nhưng ảnh bên ngoài có thể chưa tải được.

- Menu Sản phẩm dẫn đến `/api/v1/catalog/categories/{category_key}/products`. Menu Bộ sưu tập dẫn đến `/api/v1/catalog/collections/{collection_key}/products`. Xem tất cả phụ kiện tại `/api/v1/catalog/accessories` hoặc chọn một nhóm, ví dụ `/api/v1/catalog/accessories?group=kinh-boi`.
- Tìm theo tên hoặc mô tả không phân biệt dấu tại `/api/v1/catalog/search?q=...`. `q` là tùy chọn. Hệ thống cắt khoảng trắng hai đầu rồi tự lấy tối đa 100 ký tự đầu để tìm kiếm. Ô tìm kiếm trống và hai liên kết "Xem tất cả sản phẩm" ở trang chủ mở danh sách toàn bộ sản phẩm hợp lệ với sắp xếp mặc định "Mới nhất".
- Các ô Đồ bơi nữ, nam và trẻ em mở `/api/v1/catalog/search?gender_key=<key>&exclude_accessories=true`. `exclude_accessories` mặc định là `false`. Giá trị `true` loại sản phẩm thuộc danh mục "Phụ kiện" và được giữ khi đổi bộ lọc, sắp xếp, chuyển trang hoặc bấm "Xóa bộ lọc" trên trang tìm kiếm.
- Chi tiết dùng `/products/{product_id}`, ví dụ `/products/SP-0001`.
- Lọc khoảng giá bằng hai ô nhập hoặc thanh kéo: `min_price`/`max_price` là VND nguyên, bao gồm biên; lọc theo giá thấp nhất trên thẻ trước khi đếm và phân trang. Một cận trống không giới hạn phía đó. Sắp xếp ở góc phải dùng chung form với sidebar để giữ các tiêu chí lọc.
- Giá và Danh mục mở sẵn trên trang danh mục và tìm kiếm. Trang bộ sưu tập mở thêm mục Bộ sưu tập để đổi trang. Trang phụ kiện mở sẵn Giá và Nhóm phụ kiện. Sắp xếp hỗ trợ thêm Tên A–Z/Z–A (không phân biệt dấu và hoa/thường, khóa phụ mã sản phẩm tăng dần). Bán chạy nhất hiển thị nhưng bị khóa với nhãn chưa tích hợp theo quyết định developer, không dùng xếp hạng giả.
- Xem gallery, mô tả, khoảng giá từ biến thể ACTIVE có giá; chọn/bỏ chọn size.
- Quản lý bốn loại taxonomy; chặn tên trống/trùng và xóa mục đang dùng.
- Tạo sản phẩm INACTIVE cùng ảnh URL và bộ sưu tập; sửa thông tin và gallery khi sản phẩm chưa có biến thể.
- Sản phẩm có biến thể vẫn được sửa mô tả; các trường còn lại giữ nguyên.
- Xem danh sách biến thể, giá theo size, trạng thái sản phẩm và biểu mẫu cho từng endpoint.
- POST thành công trả 303 với đích có `?saved=1`. HTMX nhận 200 và `HX-Redirect` tới cùng đích. Lỗi kiểm tra trường trả HTML 400, hiển thị thông báo tại trường và giữ dữ liệu nhập.
- Xem Giới thiệu tại `/api/v1/about`, Chính sách tại `/api/v1/policy` và Câu hỏi thường gặp tại `/api/v1/faq`. Liên kết ở chân trang nạp nội dung qua HTMX.

## Giới hạn do loại các module ngoài phạm vi

Đây là demo catalog có giới hạn, chưa đáp ứng toàn bộ AC UC-09–17. Các kiểm tra an toàn cần service ngoài catalog không được thay bằng dữ liệu giả hoặc đọc trực tiếp bảng module khác:

| Thao tác | Hành vi hiện tại |
|---|---|
| Tạo biến thể | 503: inventory chưa thể tạo dòng tồn kho trong cùng transaction |
| Đổi giá theo size hoặc sửa cấu trúc, gallery, trạng thái sản phẩm đã có biến thể | 503: chưa xác minh được lịch sử nhập CONFIRMED |
| Xóa sản phẩm/biến thể | 503: chưa kiểm tra lịch sử đơn, nhập kho, khuyến mãi và dọn tồn |
| Đổi tên taxonomy liên quan sản phẩm có biến thể | 503: chưa xác minh được khóa sau nhập kho |
| Mở bán sản phẩm mới chưa có biến thể | 409: thiếu điều kiện mở bán |
| Tồn kho, giảm giá, bán chạy trong danh sách lọc và tìm kiếm | Chưa tích hợp trong các trang danh sách mới |
| Redis catalog_version | Chưa tích hợp; request đọc DB trực tiếp, không cache HTML hoặc dữ liệu catalog |

Gallery nhận URL ảnh `http`, `https` hoặc `/static/`. Dòng ảnh đã lưu mang `gallery_key` thuộc sản phẩm. Bỏ dòng cần xóa và đánh lại thứ tự liên tiếp từ 1. Middleware dùng chung kiểm tra Origin trước khi xử lý POST. Mỗi thao tác ghi chạy trong một transaction.

Tên sản phẩm và taxonomy có unique index không phân biệt hoa/thường, khai báo trong `init.sql` cạnh từng bảng.

## Tài liệu

Sơ đồ C02, C03 và C05–C20 nằm tại [docs/sequence/catalog](sequence/catalog/). Các sơ đồ mô tả cả phản hồi 503 cho thao tác chưa tích hợp.

Không có giả định nghiệp vụ mới cần chốt. Các giới hạn tích hợp ở trên xuất phát từ quyết định bỏ phần ngoài catalog. Không thêm test tự động theo yêu cầu; kiểm tra import/template và gọi thử HTTP với PostgreSQL tách biệt.

Trang chủ dùng dữ liệu mẫu và đọc khóa giới tính từ PostgreSQL qua `CatalogService` và `CatalogRepository`. Trang danh mục, bộ sưu tập, phụ kiện và tìm kiếm cũng dùng hai lớp này để đọc PostgreSQL.
