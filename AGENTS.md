# Agent Rules

## 1. Nguyên tắc cốt lõi (Core Rules)
- **Không tự ý git commit hoặc git push**: Tuyệt đối không tự ý push hay commit code trừ khi có yêu cầu rõ ràng từ developer/user.
- **Nguồn đặc tả duy nhất**: Chỉ tham khảo thư mục `specs/` trong mã nguồn. Đọc các đặc tả liên quan khi bắt đầu phiên làm việc. Tài liệu API trên Google Drive là bản cũ.
- **Xử lý lệch thông tin**: Nếu phát hiện mâu thuẫn trong `specs/` hoặc quyết định hiện tại khác với đặc tả, hãy báo ngay cho developer để quyết định.
- **Xử lý vấn đề mơ hồ**: Khi gặp vấn đề mơ hồ, không tự ý giả định mà hãy báo cho developer biết để chờ developer quyết định.
- **Quy định gắn tag giả định [GD]**: Mọi thông tin, luồng xử lý hoặc quyết định mà agent giả định bắt buộc phải được gắn tag `[GD]` và tổng hợp đưa vào danh sách **câu hỏi mở** để chờ developer quyết định.
- **Không xài skill superpower và gitnexus**

## 2. Kiến trúc & Phân tầng (Architecture & Boundaries)
- **Tuân thủ nghiêm ngặt 3 tầng (3-Layer Pattern)**: Luôn đi theo luồng `Route` → `Service` → `Repository` → `Database`. Tuyệt đối không gọi tắt (Route không gọi trực tiếp Repository hoặc DB).
- **Ranh giới Modular Monolith**: mọi module chỉ expose hàm cho module khác qua `app/modules/<module>/facade.py`. Module khác chỉ được import `app.modules.<module>.facade`, không import trực tiếp `service`, `repository`, `router`, `models` hay `schemas` của module đó. Hàm trong facade gọi service qua tham chiếu module (`service.ham(...)`), không `from .service import ham`, để monkeypatch trong test vẫn có tác dụng. Repository và bảng chỉ được truy cập trong module sở hữu. Chỉ `app/main.py` (nơi lắp ráp ứng dụng) được import thẳng `router`, `jobs` và hàm khởi tạo service của module để đăng ký route, chạy job nền và dựng `app.state`.
- **Cấu trúc một module** (mẫu và lý do: `docs/plans/module-structure-sample.md`):
  - `facade.py`, `errors.py` (exception nghiệp vụ), `schemas.py`, `models/`, `jobs.py` (khi cần).
  - `routers/`: chia theo tầng + tài nguyên, tên `<storefront|portal|api|internal>_<tài-nguyên>.py`; `routers/__init__.py` gom thành một `router` duy nhất cho `main.py`.
  - `services/`: chia theo nhóm use case, chỉ dùng hàm cấp module; `repository/`: chia theo nhóm bảng, chỉ dùng hàm cấp module. Không re-export trong `__init__.py`; nơi dùng import theo module (`from app.modules.ordering.services import checkout`).
  - `presenters/` (khi cần): biến dữ liệu service thành dữ liệu hiển thị (định dạng, biểu đồ, PDF, Excel). Không nghiệp vụ, không DB, không nhận `Request`. Service không chọn tên template; chỉ router chọn.
  - `templates/storefront/<tài-nguyên>/`, `templates/portal/<tài-nguyên>/`; partial có tiền tố `_` đặt cạnh trang dùng nó; partial dùng cả hai tầng của module trong `templates/_common/`; component cho module khác include trong `templates/_public/`. Tên file `snake_case`.
  - Tên file trang: `list.html` (danh sách, kết quả tìm), `detail.html` (chi tiết một bản ghi), `form.html` (form tạo và sửa), `page.html` (tài nguyên chỉ có một trang); trang mang mục đích riêng đặt theo mục đích (`placed.html`, `invoice.html`, `profile.html`, `password.html`, `error.html`). Không lặp tên thư mục (`products/products.html`).
  - Router JSON đặt tên `api_<storefront|portal>_<tài-nguyên>.py`; router máy gọi máy `internal_<module>.py`.
  - File phụ dùng chung trong cùng thư mục (`routers/`, `services/`, `repository/`) đặt tên `_<tên>.py`, tên bên trong có tiền tố `_`.
- **Phần dùng chung**: hạ tầng giữ ở `app/database`, `app/redis`, `app/config`, `app/security`, `app/error`. Tiện ích và giao diện không mang nghiệp vụ ở `app/shared/` (`money.py`, `formatting.py`, `web/schemas.py`, `web/templates/layouts/`, `web/templates/components/`). `app/shared` không import `app.modules` và template của nó không include template module. Thứ mang nghiệp vụ ở lại module chủ: Python qua `facade.py`, template qua `<module>/templates/_public/`. Không lập module "common".
- **Route** (phương án B, `docs/plans/route-contract-b.md`): trang HTML, form POST, mảnh HTMX và file tải về của storefront là `/<tài-nguyên>`, của portal là `/portal/<module>/<tài-nguyên>`; JSON là `/api/v1/<storefront|portal>/<module>/<tài-nguyên>`; máy gọi máy là `/api/v1/internal/<module>/...`. Tài nguyên là danh từ số nhiều `kebab-case`, hành động là đoạn con sau khóa (`/{order_code}/confirm`), form tạo `/new`, form sửa `/{key}/edit`. Không đổi `name=` của route khi đổi URL.
- **Session DB**: `app.state.session_factory` tạo một lần trong `app/main.py`; router nhận qua `SessionFactoryDep` (`app/database/dependencies.py`) rồi truyền xuống service, service mở session bằng `async with session_factory() as db`. Code trong `app/modules/**` không đọc `request.app.state` và không import `app.database.engine`; chỉ `app/main.py`, `app/database`, `app/security`, `app/error` được đọc `app.state`. Job nền nhận `session_factory` trực tiếp từ `main.py`. Test thay bằng `app.dependency_overrides[get_session_factory]`.
- **Không class nghiệp vụ** trong `services/` và `repository/` (chỉ exception, dataclass, model dữ liệu); phụ thuộc hạ tầng (Redis, gửi mail, OIDC) lấy bằng hàm cấp module, test thay bằng `monkeypatch.setattr` trên module.
- **Kiểm tra tự động**: `python .artifact/structure-check/check_structure.py` (thêm `--module <m> --verbose` để xem chi tiết).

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
  - **Mọi đầu vào request** (path, query, form, JSON body) đi qua một model trong `schemas.py`. Router không đọc `request.form()`, `request.json()`, `request.query_params` và không nhận tham số trần (`q: str`, `key: str`). Đầu vào sai giữ đúng hành vi cũ (về mặc định bằng `BeforeValidator`, hoặc trang lỗi đã đăng ký), không tự đổi thành 422.
  - **Mọi JSON trả về** đi qua một model trong `schemas.py`: trả instance của model (khai báo kiểu trả về), hoặc `JSONResponse(Model.model_validate(data).model_dump(mode="json"), ...)` khi cần status/header riêng. FastAPI không kiểm tra `response_model` khi route trả thẳng `JSONResponse`. Body lỗi `{"message": ...}` dùng `app.shared.web.schemas.ErrorMessage`.
- **Tên hàm repository**: bắt đầu bằng `create_`, `read_`, `update_`, `delete_` hoặc `soft_delete_`. Hàm trả về một bản ghi là `<động-từ>_a_<thực-thể>`, trả về nhiều bản ghi là `<động-từ>_<thực-thể>s` (luôn `_a_`, kể cả trước nguyên âm). `<thực-thể>` là tên bảng số ít bỏ schema; được thêm hậu tố mô tả sau thực thể (`read_a_order_for_update`, `read_orders_for_account`). Hàm không trả bản ghi đặt theo số bản ghi tác động (`delete_a_invoice_job`); hàm trả giá trị vô hướng là `read_a_<thực-thể>_<giá-trị>` (`read_a_staff_order_count`); khóa advisory là `create_a_<thực-thể>_lock`. Áp dụng cả kho Redis trong `repository/`.

## 4. Kiểm thử & Toàn vẹn dữ liệu (Testing & Data Integrity)
- Chỉ sinh test ứng với AC trong UC. Đối với những test để valid code thì tạo trong .artifact/
- **Toàn vẹn Transaction**: Các thao tác nhạy cảm như trừ tồn kho, kiểm tra/áp mã giảm giá và tạo đơn hàng phải luôn chạy trong cùng một Database Transaction để chống race condition.

## 5. Bảo mật & Quản lý Source Code
- **Bảo vệ Secret & Cấu hình**: Không bao giờ hardcode credentials, tokens, secrets vào mã nguồn. Luôn nạp qua biến môi trường (`.env`, `pydantic-settings`).
- **Phạm vi tác động tối thiểu**: Chỉ chỉnh sửa đúng phạm vi task được yêu cầu; bảo toàn comments, docstrings và cấu trúc code có sẵn không liên quan.
- Mỗi 1 endpoint phải gắn liền với 1 sơ đồ sequence. Vị trí của lược đồ sequence: `docs/sequence/<module>/<router>/<method>-<đường-dẫn>.md` (mỗi file một khối mermaid cho đúng một endpoint; luồng không phải endpoint đặt ở `docs/sequence/<module>/_jobs/`, `_shared/` hoặc `_external/` (luồng nằm hẳn ở hệ thống ngoài như GHTK)), nếu logic của endpoint bị thay đổi, phải cập nhật lại lược đồ sequence.

## 6. Việc tồn đọng (thực hiện sau)
- (Không còn việc tồn đọng. Refactor facade đã làm theo `docs/plans/facade-layering-cleanup.md`, 12/12/2026.)
