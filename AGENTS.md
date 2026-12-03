# Agent Rules

## 1. Nguyên tắc cốt lõi (Core Rules)
- **Không tự ý git commit hoặc git push**: Tuyệt đối không tự ý push hay commit code trừ khi có yêu cầu rõ ràng từ developer.
- **Source of Truth**: Luôn đọc từ `source_of_true` mỗi khi bắt đầu phiên mới: là specs/ và drive: https://drive.google.com/drive/folders/1BuL3ev8ow3pxkLeJFljE3wbwOz4VO-Aa?usp=sharing. Nếu có xung đột về nội dung cần báo ngay cho dev.
- **Xử lý lệch thông tin**: Khi quyết định hiện tại lệch với thông tin từ `source_of_true`, hãy báo cho developer biết để quyết định.
- **Xử lý vấn đề mơ hồ**: Khi gặp vấn đề mơ hồ, không tự ý giả định mà hãy báo cho developer biết để chờ developer quyết định.
- **Quy định gắn tag giả định [GD]**: Mọi thông tin, luồng xử lý hoặc quyết định mà agent giả định bắt buộc phải được gắn tag `[GD]` và tổng hợp đưa vào danh sách **câu hỏi mở** để chờ developer quyết định.
- **Không xài skill superpower và gitnexus**

## 2. Kiến trúc & Phân tầng (Architecture & Boundaries)
- **Tuân thủ nghiêm ngặt 3 tầng (3-Layer Pattern)**: Luôn đi theo luồng `Route` → `Service` → `Repository` → `Database`. Tuyệt đối không gọi tắt (Route không gọi trực tiếp Repository hoặc DB).
- **Ranh giới Modular Monolith**: mọi module chỉ expose hàm cho module khác qua `app/modules/<module>/facade.py`. Module khác chỉ được import `app.modules.<module>.facade`, không import trực tiếp `service`, `repository`, `router`, `models` hay `schemas` của module đó. Hàm trong facade gọi service qua tham chiếu module (`service.ham(...)`), không `from .service import ham`, để monkeypatch trong test vẫn có tác dụng. Repository và bảng chỉ được truy cập trong module sở hữu. Chỉ `app/main.py` được import `router` của module để đăng ký route.

## 3. Quy ước Dữ liệu
- **Cơ sở dữ liệu dev**: Đơn hàng hiện có chỉ là dữ liệu seed dùng để kiểm thử. Khi thay đổi schema hoặc cách lưu đơn hàng, có thể cập nhật trực tiếp `infra/postgres/init.sql` và `infra/postgres/seed.sql` để khởi tạo lại dữ liệu mẫu. Không cần viết migration hay duy trì tương thích với đơn hàng lịch sử trong môi trường này.
- **Tiền tệ & Số học tài chính**: Tiền tệ luôn biểu diễn bằng số nguyên VND hoặc kiểu `Decimal` trong Python, làm tròn theo `ROUND_HALF_UP`. Tuyệt đối không dùng `float` để tránh sai số tính toán đơn hàng / khuyến mãi.
- **Thời gian & Múi giờ**: Lưu trữ và xử lý thời gian trong DB luôn ở dạng UTC (`timestamptz`). Chỉ định dạng sang múi giờ `Asia/Ho_Chi_Minh` khi xuất báo cáo hoặc hiển thị lên giao diện.
- **Lớp ORM — thư mục `models/` của module** (mẫu: `app/modules/catalog/models/`):
  - Truy vấn DB bằng ORM của `sqlmodel` (`select`, `db.exec`), không dùng SQL thuần `sqlalchemy.text`.
  - Mỗi bảng một lớp `SQLModel, table=True`. Tên lớp là tên bảng viết PascalCase (bảng `catalog.product_collection` → `ProductCollection`), `__tablename__` đúng tên bảng, `__table_args__ = {"schema": "<module>"}`.
  - Khai báo đủ mọi cột của bảng, khớp `infra/postgres/init.sql` (kiểu, độ dài, khóa ngoại, `server_default`, `CHECK`, `timestamptz` dùng `DateTime(timezone=True)`, tiền `numeric` dùng `Decimal`).
  - Lớp ORM không kế thừa lớp nào trong `schemas.py`. Chia file theo nhóm bảng, `models/__init__.py` export tất cả lớp.
  - Import theo module: `from app.modules.<module> import models` rồi viết `models.Product`, vì tên lớp ORM có thể trùng tên lớp trong `schemas.py`.
- **Lớp kiểm tra dữ liệu — `schemas.py` của module**: mọi lớp kế thừa `pydantic.BaseModel` thuần, theo mẫu:
  - `ObjectBase(BaseModel)`: chỉ các cột người dùng nhập được. Không có khóa `*_key` và cột hệ thống sinh (mã do hệ thống cấp, điểm tổng hợp, `*_created_at`, `*_updated_at`). Ràng buộc `CHECK` của DB khai báo tại đây (`Literal[...]`, `gt=0`, `max_length`, `max_digits`) để chặn trước khi tới DB.
  - `ObjectCreate(ObjectBase): pass`: body của request thêm mới.
  - `Object(ObjectBase)`: thêm khóa `*_key` và cột hệ thống sinh; `model_config = ConfigDict(from_attributes=True)`; dùng khi đọc theo khóa và xóa theo khóa. Đổi từ ORM sang schema bằng `schemas.Object.model_validate(orm_object)`.
  - Sửa một phần cột: lớp sửa có mọi cột tùy chọn (mặc định `None`); khóa lấy từ path; service gọi `body.model_dump(exclude_unset=True)` rồi `orm_object.sqlmodel_update(...)`.
  - Tham số path/query của route dùng model riêng trong `schemas.py`, truyền thẳng vào router: `Annotated[Params, Path()]`, `Annotated[Query, Query()]`.
  - Không nhận lớp ORM làm body hay tham số request: lớp `table=True` không chạy kiểm tra Pydantic khi khởi tạo.
  - Route trả trang HTML mà muốn báo lỗi tham số bằng trang 404 thay vì JSON 422 thì đăng ký bằng `register_validation_page(route_name, title, message)` trong `app/error/handlers.py`.

## 4. Kiểm thử & Toàn vẹn dữ liệu (Testing & Data Integrity)
- Chỉ sinh test ứng với AC trong UC. Đối với những test để valid code thì tạo trong .artifact/
- **Toàn vẹn Transaction**: Các thao tác nhạy cảm như trừ tồn kho, kiểm tra/áp mã giảm giá và tạo đơn hàng phải luôn chạy trong cùng một Database Transaction để chống race condition.

## 5. Bảo mật & Quản lý Source Code
- **Bảo vệ Secret & Cấu hình**: Không bao giờ hardcode credentials, tokens, secrets vào mã nguồn. Luôn nạp qua biến môi trường (`.env`, `pydantic-settings`).
- **Phạm vi tác động tối thiểu**: Chỉ chỉnh sửa đúng phạm vi task được yêu cầu; bảo toàn comments, docstrings và cấu trúc code có sẵn không liên quan.
- Mỗi 1 endpoint phải gắn liền với 1 sơ đồ sequence. Vị trí của lược đồ sequence tại /docs/sequence/..... .md, nếu logic của endpoint bị thay đổi, phải cập nhật lại lược đồ sequence.

## 6. Việc tồn đọng (thực hiện sau)
- **Refactor theo luật facade (§2)**, dev yêu cầu ghi lại ngày 03/12/2026. Các import chéo module chưa qua `facade.py` (sau khi plan `docs/plans/header-badge-counts.md` đã chuyển phần gọi shopping và `catalog → inventory`):
  - `ordering/service.py` → `catalog.service`, `inventory.service`, `promotion.service`
  - `promotion/router.py`, `promotion/service.py` → `catalog.service`
  - `shipping/service.py` → `ordering.service`
  - `shopping/service.py` → `inventory.service`, `promotion.service`
  - Cách làm: tạo `facade.py` cho `inventory` (bổ sung), `promotion`, `ordering`; chuyển các import trên sang facade; test monkeypatch `service` hiện có phải vẫn pass. Lập plan riêng trước khi làm.