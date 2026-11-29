# Catalog demo

Phạm vi đã chốt ngày 26/11/2026: catalog và UI HTML; không mở rộng inventory, ordering, promotion, reporting, shopping hoặc identity. Không thêm redirect /about, /policy, /faq. Trang thông tin dùng /api/v1/catalog/pages/{slug}.

## Chạy

1. Cài dependency đã khóa: `poetry install --no-root`.
2. Chuẩn bị PostgreSQL bằng hướng dẫn hiện có trong README. Database mới chạy `infra/postgres/init.sql` rồi `seed.sql`. Database size-only hiện có chạy các file trong `infra/postgres/migrations/` theo thứ tự; không reset volume. Database màu × size cũ cần chuyển dữ liệu riêng, chưa có migration tự động sang size-only.
3. Chép `.env.example` thành `.env`, điền DATABASE_URL đúng database thực tế (Compose mặc định dùng sobieDB), SECRET_KEY và các cấu hình có sẵn.
4. Đặt `CATALOG_DEMO=true` trong `.env` để dùng vai trò Nhân viên không đăng nhập. Chỉ bật trên máy demo.
5. Chạy `poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000`.
6. Mở http://127.0.0.1:8000/api/v1/catalog/home hoặc http://127.0.0.1:8000/api/v1/catalog/staff/products.

CATALOG_DEMO mặc định false: staff dùng require_roles(employee) và portal_session. Không triển khai đăng nhập mới. URL gốc / trả catalog khi Accept chứa text/html, còn request JSON giữ response API hiện có.

## Có thể thử trực tiếp

### Thay bộ dữ liệu demo

`python infra/postgres/seed_catalog_demo.py` tạo `.artifact/catalog-demo-seed.sql` từ sản phẩm nhập, giá và gallery đã có trong `seed.sql`, không kết nối hay tự ghi database. SQL chỉ cho phép chạy trong database tên `catalog_demo`; khi chạy sẽ xóa dữ liệu ứng dụng cũ của database demo trong một transaction rồi tạo bộ catalog mới. Sao lưu trước khi nạp nếu cần giữ dữ liệu đang thử. Không chạy lại seed gốc trên database đã có dữ liệu.

Bộ mới theo seed main có 197 sản phẩm ACTIVE, 501 biến thể, 1.241 ảnh và 9 danh mục; mỗi biến thể có dòng tồn kho ban đầu bằng 0. Dùng schema size-only của main; không tự chuyển đổi database màu × size cũ. Không tạo tài khoản hoặc đơn hàng mới; truy cập qua `CATALOG_DEMO=true`.

Các ảnh của bộ nhập dùng URL bên ngoài có sẵn trong repo. Khi nạp ngày 28/11/2026, URL ảnh đại diện kiểm tra trả 403; dữ liệu sản phẩm/giá vẫn hiển thị nhưng ảnh bên ngoài có thể chưa tải được.

- Đọc sản phẩm seed trên trang chủ, theo danh mục, tìm tên/mô tả không phân biệt dấu; lọc, sắp xếp giá gốc, phân trang.
- Lọc khoảng giá bằng hai ô nhập hoặc thanh kéo: `min_price`/`max_price` là VND nguyên, bao gồm biên; lọc theo giá thấp nhất trên thẻ trước khi đếm và phân trang. Một cận trống không giới hạn phía đó. Sắp xếp ở góc phải dùng chung form với sidebar để giữ các tiêu chí lọc.
- Khi mở trang, chỉ Giá và Danh mục mở sẵn; Giới tính, Size, Bộ sưu tập đóng. Sắp xếp hỗ trợ thêm Tên A–Z/Z–A (không phân biệt dấu và hoa/thường, khóa phụ mã sản phẩm tăng dần). Bán chạy nhất hiển thị nhưng bị khóa với nhãn chưa tích hợp theo quyết định developer, không dùng xếp hạng giả.
- Xem gallery, mô tả, khoảng giá từ biến thể ACTIVE có giá; chọn/bỏ chọn size.
- Quản lý bốn loại taxonomy; chặn tên trống/trùng và xóa mục đang dùng.
- Tạo sản phẩm INACTIVE cùng ảnh URL và bộ sưu tập; sửa thông tin và gallery khi sản phẩm chưa có biến thể.
- Sản phẩm có biến thể vẫn được sửa mô tả; các trường còn lại giữ nguyên.
- Xem danh sách biến thể, giá theo size, trạng thái sản phẩm và biểu mẫu cho từng endpoint.
- POST thành công redirect 303; lỗi trả HTML có thông báo và giữ dữ liệu nhập (form sản phẩm hoặc bảng dữ liệu vừa gửi).
- Trang thông tin: about, policies, faq. Nội dung chính sách và bảng size chính thức chưa được cung cấp, không tạo nội dung kinh doanh giả.

## Giới hạn do loại các module ngoài phạm vi

Đây là demo catalog có giới hạn, chưa đáp ứng toàn bộ AC UC-09–17. Các kiểm tra an toàn cần service ngoài catalog không được thay bằng dữ liệu giả hoặc đọc trực tiếp bảng module khác:

| Thao tác | Hành vi hiện tại |
|---|---|
| Tạo biến thể | 503: inventory chưa thể tạo dòng tồn kho trong cùng transaction |
| Đổi giá, trạng thái biến thể; sửa cấu trúc/gallery/trạng thái sản phẩm có biến thể | 503: chưa xác minh được lịch sử nhập CONFIRMED |
| Xóa sản phẩm/biến thể | 503: chưa kiểm tra lịch sử đơn, nhập kho, khuyến mãi và dọn tồn |
| Đổi tên taxonomy liên quan sản phẩm có biến thể | 503: chưa xác minh được khóa sau nhập kho |
| Mở bán sản phẩm mới chưa có biến thể | 409: thiếu điều kiện mở bán |
| Tồn kho, giảm giá, bán chạy, giỏ hàng/yêu thích | Hiển thị chưa tích hợp; không giả báo còn/hết hàng hoặc thành công |
| Redis catalog_version | Chưa tích hợp; request đọc DB trực tiếp, không cache HTML hoặc dữ liệu catalog |

Gallery nhận URL ảnh http/https hoặc /static/, không upload file. Xóa ảnh bằng cách bỏ URL và đánh lại thứ tự liên tiếp từ 1. Mọi POST yêu cầu Origin hợp lệ theo middleware dùng chung của main. Mọi thao tác ghi có transaction; dữ liệu người dùng được bind parameter; tên bảng và cột động lấy từ allowlist.

Tên sản phẩm và taxonomy có unique index không phân biệt hoa/thường. Migration từ chối nếu dữ liệu cũ vi phạm; cần xử lý dữ liệu trùng trước khi chạy lại, không tự xóa hoặc đổi tên dữ liệu.

## Tài liệu

Mỗi endpoint có một sequence tại docs/sequence/C01–C21. C21 là POST /api/v1/catalog/staff/products/{product_key}/variants/{variant_key}/status được developer đồng ý bổ sung. Những nhánh chưa hỗ trợ được mô tả rõ bằng phản hồi 503.

Không có giả định nghiệp vụ mới cần chốt. Các giới hạn tích hợp ở trên xuất phát từ quyết định bỏ phần ngoài catalog. Không thêm test tự động theo yêu cầu; kiểm tra import/template và gọi thử HTTP với PostgreSQL tách biệt.

Sau đồng bộ main 29/11/2026: giữ router và service Identity, Shopping/Ordering hiện có, Origin guard và template loader theo module. Trang gốc HTML dùng catalog đọc DB; request JSON giữ thông báo API. Catalog size-only và cookie portal dùng chung với Identity.
