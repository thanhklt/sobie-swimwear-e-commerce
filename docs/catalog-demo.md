# Catalog demo

Phạm vi đã chốt ngày 26/11/2026: catalog và UI HTML; không mở rộng inventory, ordering, promotion, reporting, shopping hoặc identity. Trang thông tin dùng `/api/v1/about`, `/api/v1/policy` và `/api/v1/faq` theo quyết định ngày 30/11/2026.

## Chạy

1. Cài dependency đã khóa: `poetry install --no-root`.
2. Chuẩn bị PostgreSQL bằng hướng dẫn hiện có trong README. Database mới chạy `infra/postgres/init.sql` rồi `seed.sql`; `init.sql` đã bật extension `unaccent` và tạo các unique index chuẩn hóa tên. Database tạo từ `init.sql` cũ (thiếu `unaccent`) cần tạo lại từ `init.sql` hiện tại. Database màu × size cũ cần chuyển dữ liệu riêng.
3. Chép `.env.example` thành `.env`, điền DATABASE_URL đúng database thực tế (Compose mặc định dùng sobieDB), SECRET_KEY và các cấu hình có sẵn.
4. Chạy `poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000`.
5. Mở trang chủ tại http://127.0.0.1:8000/ hoặc portal tại http://127.0.0.1:8000/api/v1/catalog/staff/products. Đăng nhập portal bằng tài khoản Nhân viên từ `seed.sql` được liệt kê trong [README](../README.md#tài-khoản-test-dev--demo).

Portal yêu cầu vai trò Nhân viên và cookie `portal_session`. GET thiếu phiên chuyển đến `/api/v1/identity/portal/login`. POST thiếu phiên trả HTML 401 kèm liên kết đăng nhập. URL gốc `/` trả trang chủ khi `Accept` chứa `text/html` và trả JSON cho request API.

## Có thể thử trực tiếp

### Thay bộ dữ liệu demo

`python infra/postgres/seed_catalog_demo.py` tạo `.artifact/catalog-demo-seed.sql` từ sản phẩm nhập, giá và gallery đã có trong `seed.sql`, không kết nối hay tự ghi database. SQL chỉ cho phép chạy trong database tên `catalog_demo`; khi chạy sẽ xóa dữ liệu ứng dụng cũ của database demo trong một transaction rồi tạo bộ catalog mới. Sao lưu trước khi nạp nếu cần giữ dữ liệu đang thử. Không chạy lại seed gốc trên database đã có dữ liệu.

Bộ mới theo seed main có 197 sản phẩm ACTIVE, 501 biến thể, 1.241 ảnh và 9 danh mục; mỗi biến thể có dòng tồn kho ban đầu bằng 0. Dùng schema size-only của main; không tự chuyển đổi database màu × size cũ. SQL thay bộ dữ liệu demo xóa cả tài khoản hiện có. Để thử portal Nhân viên, dùng database đã chuẩn bị bằng `init.sql` và `seed.sql` theo mục Chạy.

Các ảnh của bộ nhập dùng URL bên ngoài có sẵn trong repo. Khi nạp ngày 28/11/2026, URL ảnh đại diện kiểm tra trả 403; dữ liệu sản phẩm/giá vẫn hiển thị nhưng ảnh bên ngoài có thể chưa tải được.

- Menu Sản phẩm và Bộ sưu tập mở `/api/v1/catalog/search` với `category=<tên>` hoặc `collection=<tên>` đã mã hóa. Phụ kiện mở cùng trang với `category=Phụ kiện`, hoặc thêm `group=kinh-boi` để xem nhóm Kính bơi.
- Tìm theo tên hoặc mô tả không phân biệt dấu tại `/api/v1/catalog/search?q=...`. `q` là tùy chọn. Hệ thống cắt khoảng trắng hai đầu rồi tự lấy tối đa 100 ký tự đầu để tìm kiếm. Ô tìm kiếm trống và hai liên kết "Xem tất cả sản phẩm" ở trang chủ mở danh sách toàn bộ sản phẩm hợp lệ với sắp xếp mặc định "Mới nhất".
- Các ô Đồ bơi nữ, nam và trẻ em mở `/api/v1/catalog/search?gender=<tên đã mã hóa>&exclude_accessories=true`. `exclude_accessories` mặc định là `false`. Giá trị `true` loại sản phẩm thuộc danh mục "Phụ kiện" và được giữ khi đổi bộ lọc, sắp xếp, chuyển trang hoặc bấm "Xóa bộ lọc" trên trang tìm kiếm.
- Chi tiết dùng `/products/{product_id}`, ví dụ `/products/SP-0001`.
- Lọc khoảng giá bằng hai ô nhập hoặc thanh kéo: `min_price`/`max_price` là VND nguyên, bao gồm biên; lọc theo giá thấp nhất trên thẻ trước khi đếm và phân trang. Một cận trống không giới hạn phía đó. Sắp xếp ở góc phải dùng chung form với sidebar để giữ các tiêu chí lọc.
- Trang "Tìm kiếm nâng cao" mở sẵn các mục Giá, Danh mục và Bộ sưu tập. Checkbox Danh mục và Bộ sưu tập tự gửi form, mỗi mục ứng với một tham số theo tên. Giới tính (`gender`) và Size (`size`) chọn một tên rồi bấm "Áp dụng bộ lọc". Khi chỉ chọn danh mục "Phụ kiện", có thêm radio Nhóm phụ kiện. Sắp xếp hỗ trợ Tên A–Z/Z–A (không phân biệt dấu và hoa/thường, khóa phụ mã sản phẩm tăng dần). Tùy chọn sắp xếp "Bán chạy nhất" vẫn bị khóa. Liên kết từ khối Bán chạy trên trang chủ mở `?best_sellers=week`, lấy tối đa 10 sản phẩm hợp lệ theo hạng trước khi áp dụng bộ lọc khác. "Xóa bộ lọc" mở trang tìm kiếm không tham số.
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

Sơ đồ C03 và C05–C20 nằm tại [docs/sequence/catalog](sequence/catalog/). Các sơ đồ mô tả cả phản hồi 503 cho thao tác chưa tích hợp.

Không có giả định nghiệp vụ mới cần chốt. Các giới hạn tích hợp ở trên xuất phát từ quyết định bỏ phần ngoài catalog. Không thêm test tự động theo yêu cầu; kiểm tra import/template và gọi thử HTTP với PostgreSQL tách biệt.

Trang chủ dùng dữ liệu mẫu và tạo liên kết lọc theo tên giới tính. Trang tìm kiếm dùng `CatalogService` và `CatalogRepository` để đọc PostgreSQL.
