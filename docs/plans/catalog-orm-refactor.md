# Plan: Refactor module catalog sang SQLModel ORM và một đối tượng service

> Dev đã duyệt toàn bộ plan 29/11/2026 (chat), gồm D1–D7 và giả định `register_validation_page`. Giao Codex thực thi.
> Nhánh: `feature/product_detail` (PR #25), worktree `D:/Workspace/sobie-pr25`.

## Goal

1. Repository catalog bỏ SQL thuần (`sqlalchemy.text`), truy vấn bằng ORM của `sqlmodel`. Model ORM nằm trong thư mục `app/modules/catalog/models/`.
2. `schemas.py` có model Pydantic để kiểm tra dữ liệu request của các endpoint catalog.
3. Các hàm service gom vào một lớp `CatalogService`, khởi tạo một lần và gắn vào `app.state`, giống cách module identity làm (`build_identity_services`, `app.state.identity`, dependency `...ServiceDep`).
4. Không đổi hành vi: URL, status code, HTML, JSON, thông báo lỗi giữ nguyên. Mọi test hiện có phải giữ kết quả.

## Hiện trạng

| Thành phần | Hiện tại |
|---|---|
| `models.py` | Rỗng ("Chưa triển khai"). |
| `repository.py` | Hàm rời, toàn bộ là `text("""SQL""")`, có `LEFT JOIN LATERAL`, `UNION ALL`, `CASE` sắp size, `ILIKE ANY`, `FOR SHARE`. |
| `service.py` | Hàm rời nhận `session_factory` hoặc `db`. |
| `router.py` | Đọc `request.app.state.catalog_session_factory` rồi gọi hàm service. |
| `schemas.py` | DTO đầu ra dạng `@dataclass(frozen=True)`; `CatalogGroupKind` là `Literal`. Chưa có model request. |
| Module khác dùng catalog | `shopping/service.py` import `get_cart_variants`, `get_product_key`; hai hàm này chạy trong transaction của shopping (nhận `db`). |
| Test | `tests/conftest.py` gán `catalog_session_factory` và `shopping_session_factory` vào `app.state`. |

## Quyết định

- **D1 (dev duyệt 29/11/2026) Facade.** Thêm `app/modules/catalog/facade.py` làm cửa công khai duy nhất của catalog, giống `identity/facade.py`. Module khác chỉ import từ file này, không import `catalog.service`, `catalog.repository` hay `catalog.models`.
  - Facade expose `get_cart_variants(db, variant_keys)` và `get_product_key(db, product_id, *, include_inactive=False)`, kèm khai báo `__all__`. Hai hàm nhận `db` từ transaction của bên gọi và chuyển tiếp sang một `CatalogService` dùng chung (tạo lười bằng `lru_cache`, không cần `session_factory`).
  - `shopping/service.py` đổi import sang `app.modules.catalog.facade`.
  - `AGENTS.md`: câu "Hiện `identity` và `notification` dùng facade" thêm `catalog`.
- **D2 (dev duyệt 29/11/2026) Thư mục `models/`, tên lớp trùng tên bảng.**
  - `models/__init__.py`: export tất cả model.
  - `models/taxonomy.py`: `Category`, `Collection`, `Gender`, `Size` (bảng `catalog.category`, `catalog.collection`, `catalog.gender`, `catalog.size`).
  - `models/product.py`: `Product`, `ProductCollection`, `Variant`, `Gallery` (bảng `catalog.product`, `catalog.product_collection`, `catalog.variant`, `catalog.gallery`).
  - Tên lớp là tên bảng viết theo PascalCase, `__tablename__` đúng tên bảng, `__table_args__ = {"schema": "catalog"}`. Khai báo cột khớp `infra/postgres/init.sql` (kiểu, độ dài, khóa ngoại, `server_default`, `timestamptz`, tiền `numeric(12,0)` ánh xạ `Decimal`). Không tạo bảng, không migration; model chỉ để truy vấn.
  - Lưu ý: SQLModel dùng chung một registry cho mọi module. Nếu sau này module khác cũng đặt lớp tên `Product` hay `Collection` thì SQLAlchemy sẽ cảnh báo trùng tên và tham chiếu quan hệ bằng chuỗi tên lớp sẽ mơ hồ. Hiện chưa module nào trùng; module khác vẫn không được import model catalog (D1).
- **D4 (dev duyệt 29/11/2026)** Viết truy vấn phức tạp bằng biểu thức ORM như mô tả bên dưới.
- **D3 (dev chốt 29/11/2026) Tách hẳn lớp kiểm tra dữ liệu và lớp ORM.**
  - `schemas.py`: mọi lớp kiểm tra dữ liệu đều kế thừa `pydantic.BaseModel` thuần, theo mẫu:
    - `ObjectBase(BaseModel)`: các cột người dùng nhập được.
    - `ObjectCreate(ObjectBase): pass`: request thêm và sửa.
    - `Object(ObjectBase)`: thêm khóa `*_key` (và các cột hệ thống sinh, theo D6); dùng khi đọc theo khóa và xóa theo khóa.
  - `models/`: lớp ORM luôn là `SQLModel, table=True`, tên trùng tên bảng (D2), khai báo đủ mọi cột của bảng. Lớp ORM **không kế thừa** lớp nào trong `schemas.py`.
  - Ví dụ với bảng `catalog.product`:

    ```python
    # schemas.py
    class ProductBase(BaseModel):
        product_name: str = Field(max_length=255)
        product_description: str | None = None
        product_status: Literal["ACTIVE", "INACTIVE"] = "INACTIVE"
        product_category_key: UUID
        product_gender_key: UUID

    class ProductCreate(ProductBase):
        pass

    class Product(ProductBase):
        model_config = ConfigDict(from_attributes=True)   # đọc được từ đối tượng ORM
        product_key: UUID
        product_id: str
        product_total_score_review: Decimal
        product_created_at: datetime
        product_updated_at: datetime

    # models/product.py
    class Product(SQLModel, table=True):
        __tablename__ = "product"
        __table_args__ = {"schema": "catalog"}
        product_key: UUID | None = Field(default=None, primary_key=True, ...)
        product_id: str = Field(max_length=10, unique=True)
        product_name: str = Field(max_length=255)
        ...                                                  # đủ mọi cột của bảng
    ```
  - Đổi từ ORM sang schema: `schemas.Product.model_validate(orm_product)`.
  - Hệ quả: mỗi cột khai báo ở hai nơi (schema và ORM), phải giữ khớp nhau và khớp `infra/postgres/init.sql`.
  - Ràng buộc `CHECK` trong `init.sql` đưa vào `ObjectBase` để Pydantic chặn trước khi tới DB: `product_status`, `variant_status` là `Literal["ACTIVE", "INACTIVE"]`; `variant_sell_price` là `Decimal | None` với `gt=0, max_digits=12, decimal_places=0`.
  - Cột `timestamptz` trong lớp ORM khai báo bằng `sa_type=DateTime(timezone=True)` hoặc `sa_column=Column(DateTime(timezone=True), ...)` như `identity/models.py`.
  - Request của các route đọc hiện có dùng model tham số riêng trong `schemas.py` (cũng kế thừa `BaseModel`), truyền thẳng vào router như tài liệu FastAPI:
    - `ProductDetailParams(product_id: str = Field(pattern=r"^SP-[0-9]{4}$"))`, dùng `Annotated[ProductDetailParams, Path()]`.
    - `CatalogGroupParams(kind: Literal["danh-muc", "bo-suu-tap"], group_key: UUID)`, dùng `Annotated[CatalogGroupParams, Path()]`.
    - `AccessoryQuery(nhom: str | None = None)`, chỉ nhận slug có trong `ACCESSORY_GROUPS`, dùng `Annotated[AccessoryQuery, Query()]`.
    - Đã thử trên FastAPI 0.165 của dự án: model Pydantic làm tham số `Path()` và `Query()` đều chạy.
  - Khi tham số sai, FastAPI trả JSON 422 trước khi vào handler. Để trang storefront vẫn ra **404 HTML với đúng thông báo hiện tại**, thêm handler `RequestValidationError` trong `app/error/handlers.py`:
    - Handler chỉ đổi sang trang HTML cho route đã đăng ký trang lỗi (theo tên route); mọi route khác vẫn đi qua handler mặc định của FastAPI (JSON 422), nên không đổi hành vi của module khác.
    - `app/error/handlers.py` có hàm `register_validation_page(route_name, title, message)`; router catalog đăng ký ba route: `storefront_product_detail` ("Không tìm thấy sản phẩm" / "Sản phẩm đã ngừng bán hoặc không tồn tại."), `storefront_catalog_group` ("Không tìm thấy nhóm sản phẩm" / "Danh mục hoặc bộ sưu tập này không tồn tại."), `storefront_accessories` (giống trang sản phẩm). Trang trả 404, header `Cache-Control: no-store`, `Referrer-Policy: strict-origin` như hiện tại.
  - DTO đầu ra hiện có (`ProductDetail`, `CatalogProductCard`, ...) giữ dạng dataclass. Route HTML render qua Jinja nên không dùng `response_model`.
- **D5 (dev chốt 29/11/2026) Phạm vi.** Phần thêm, sửa, xóa của catalog (UC-14 đến UC-17) làm ở PR khác.
  - Dev chốt: PR này **chưa tạo** `ObjectBase` / `ObjectCreate` / `Object` của 8 bảng; PR thêm/sửa/xóa sẽ tạo cùng route dùng chúng. PR này chỉ tạo lớp ORM trong `models/` và model tham số route.
- **D6 (dev chốt 29/11/2026) Cột khóa và cột hệ thống sinh.**
  - Cột khóa `*_key` có trong `Object` (schema) và lớp ORM, không có trong `ObjectBase`, nên `ObjectCreate` không nhận khóa từ người dùng.
  - Cột hệ thống sinh nhưng không phải khóa (`product_id`, `variant_id`, `product_total_score_review`, `product_created_at`, `product_updated_at`) cũng chỉ có trong `Object` và lớp ORM, không có trong `ObjectBase`.
  - Bảng `product_collection` không có khóa riêng: hai khóa ngoại là khóa chính trong lớp ORM.
- **D7 (dev chốt 29/11/2026) Trùng tên lớp giữa `schemas.py` và `models/`.** Giữ đúng mẫu (lớp đọc `Product` trong `schemas.py`, lớp ORM `Product` trong `models/`). Quy ước: file dùng lớp ORM import theo module (`from app.modules.catalog import models` rồi viết `models.Product`); file dùng cả hai thì viết `models.Product` và `schemas.Product`, không import thẳng tên lớp. Áp dụng ngay cho `repository.py` và `service.py` trong PR này.
- **Lưu ý cho PR thêm/sửa sau:**
  - Request luôn đi qua lớp trong `schemas.py`, không nhận thẳng lớp ORM làm body, vì lớp `table=True` của SQLModel không chạy kiểm tra Pydantic khi khởi tạo.
  - Sửa một phần cột: dùng lớp sửa có mọi cột tùy chọn và `model_dump(exclude_unset=True)` rồi `sqlmodel_update` trên đối tượng ORM (như `update_profile` của identity); id lấy từ path.
- **Truy vấn phức tạp bằng ORM (D4).** Viết bằng biểu thức SQLAlchemy dùng cùng `sqlmodel.select` và `db.exec`:
  - Ảnh đầu tiên và giá thấp nhất của thẻ sản phẩm: subquery tương quan (`scalar_subquery`) thay cho `LEFT JOIN LATERAL`.
  - Menu điều hướng: `union_all` của hai `select`, giữ thứ tự `kind, name, key`.
  - Thứ tự size: `case(...)` trên `split_part(size_name, ' ', 1)`.
  - Lọc tên phụ kiện: `or_(*[Product.product_name.ilike(p) for p in patterns])`.
  - Khóa sản phẩm khi thích: `.with_for_update(read=True)` (tương đương `FOR SHARE`).
  - Nếu truy vấn nào không thể viết tương đương mà vẫn giữ kết quả, Codex dừng và báo, không tự giữ SQL thuần.

## Thiết kế

### Repository — `app/modules/catalog/repository.py`

Lớp `CatalogRepository`, mỗi phương thức nhận `db: AsyncSession` và chỉ truy vấn bảng catalog. Giữ đúng các truy vấn hiện có: `find_product`, `find_product_key`, `find_product_images`, `find_product_variants`, `list_accessories`, `list_accessories_by_group`, `list_accessory_cards`, `list_navigation_groups`, `find_group_name`, `list_group_products`, `find_cart_variants`. Kết quả trả về giữ tên trường như hiện tại để service không phải đổi logic.

### Service — `app/modules/catalog/service.py`

```python
class CatalogService:
    def __init__(self, session_factory=None, repository: CatalogRepository | None = None): ...
    def get_home_page(self) -> HomePage
    async def get_accessory_index(self) -> tuple[CatalogProductCard, ...]
    async def get_accessories_by_group(self, group: AccessoryGroup) -> tuple[CatalogProductCard, ...]
    async def get_navigation_groups(self) -> tuple[CatalogGroup, ...]
    async def get_catalog_group(self, kind, group_key) -> tuple[str, tuple[CatalogProductCard, ...]] | None
    async def get_product_detail(self, product_id: str) -> ProductDetail | None
    # Dùng trong transaction của module khác (nhận db):
    async def get_cart_variants(self, db, variant_keys)
    async def get_product_key(self, db, product_id, *, include_inactive=False)
```

`get_product_detail` vẫn đọc tồn kho qua `app.modules.inventory.service.get_stock`. `product_stories.py`, `accessory_groups.py`, `home_sample.py` giữ là module hỗ trợ.

### Lắp ghép — `app/main.py`

- Thay `app.state.catalog_session_factory = session_factory` bằng `app.state.catalog = CatalogService(session_factory)`.

### Router — `app/modules/catalog/router.py`

- Thêm `get_catalog_service(request)` và `CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]`, giống `_web.py` của identity.
- Các handler nhận `catalog: CatalogServiceDep` và nhận thẳng model tham số theo D3, ví dụ:

  ```python
  @router.get("/san-pham/{kind}/{group_key}", response_class=HTMLResponse)
  async def storefront_catalog_group(
      request: Request,
      params: Annotated[CatalogGroupParams, Path()],
      catalog: CatalogServiceDep,
  ) -> Response:
      result = await catalog.get_catalog_group(params.kind, params.group_key)
      if result is None:
          return _group_not_found(request)      # có khóa hợp lệ nhưng không tồn tại trong DB
      ...
  ```
- Router đăng ký trang lỗi cho ba route bằng `register_validation_page` (D3).
- `storefront_product_detail` vẫn gọi `get_cart_count`, `is_product_liked` của shopping với `shopping_session_factory`.
- Giữ nguyên comment UC trên `storefront_product_detail`; comment UC-12 của `get_product_detail` chuyển theo phương thức.

### Module khác

- Theo D1: tạo `app/modules/catalog/facade.py`, `shopping/service.py` đổi import, `AGENTS.md` thêm `catalog` vào danh sách module dùng facade.

### Khác

- `app/modules/catalog/__init__.py`: cập nhật docstring (bỏ `catalog.color`, "biến thể màu × size"), vì màu đã bỏ.
- Sơ đồ sequence: endpoint không đổi logic và tên phương thức service giữ nguyên, nên không phải sửa. Nếu Codex đổi tên phương thức nào xuất hiện trong `docs/sequence/catalog/*.md` hay `docs/sequence/shopping/*.md` thì phải cập nhật sơ đồ đó.

## File → thay đổi

| File | Thay đổi |
|---|---|
| `app/modules/catalog/models.py` | Xóa, thay bằng thư mục `models/` (D2). |
| `app/modules/catalog/models/__init__.py`, `taxonomy.py`, `product.py` | Mới: lớp ORM `SQLModel, table=True` tên trùng tên bảng, khai báo đủ cột (D2, D3, D6). |
| `app/modules/catalog/repository.py` | Viết lại thành `CatalogRepository` dùng ORM (D4). |
| `app/modules/catalog/service.py` | Viết lại thành `CatalogService`. |
| `app/modules/catalog/schemas.py` | Thêm model tham số `ProductDetailParams`, `CatalogGroupParams`, `AccessoryQuery` (kế thừa `BaseModel`); giữ DTO dataclass. Chưa tạo `ObjectBase`/`ObjectCreate`/`Object` (D5). |
| `app/modules/catalog/router.py` | Dùng `CatalogServiceDep`, nhận thẳng model tham số, đăng ký trang lỗi (D3). |
| `app/error/handlers.py` | Thêm handler `RequestValidationError` và `register_validation_page`; route chưa đăng ký giữ JSON 422 mặc định (D3). |
| `app/modules/catalog/facade.py` | Mới (D1). |
| `app/modules/catalog/__init__.py` | Docstring. |
| `app/main.py` | `app.state.catalog`. |
| `app/modules/shopping/service.py` | Đổi import sang facade (D1). |
| `AGENTS.md` | Thêm `catalog` vào câu về facade (D1). |
| `tests/conftest.py` | Gán `app.state.catalog = CatalogService(sessions)` thay cho `catalog_session_factory`. |

## Test

Refactor không thêm AC nên không viết test AC mới. Kiểm bằng test hiện có:

```bash
<python> -m pytest -q -p no:cacheprovider tests/catalog tests/shopping
<python> -m pytest -q -p no:cacheprovider tests
```

Đạt khi: `tests/catalog tests/shopping` 24 passed; toàn bộ `tests` giữ **126 passed, 6 failed, 1 skipped** (6 ca `test_uc03_*` do `sobieDB` thiếu cột, ngoài phạm vi). Thêm: `grep -n "text(" app/modules/catalog` không còn kết quả; `from app.main import app` chạy được.

Kiểm tra thêm (script trong `.artifact/`, không phải test AC): `/products/abc`, `/san-pham/khac/<uuid>`, `/san-pham/danh-muc/abc`, `/phu-kien?nhom=khong-co` đều trả 404 HTML với đúng thông báo; một route API sai tham số (ví dụ `POST /api/v1/shopping/cart/items` thiếu `quantity`) vẫn trả JSON 422.

## Ràng buộc cho Codex

- Đọc `AGENTS.md` trước. Không dùng skill superpowers và gitnexus.
- Không commit, không push, không động DB/Docker/`infra/`/seed, không đổi `pyproject.toml`/`poetry.lock` (`sqlmodel` đã có sẵn).
- Giữ 3 tầng `router → service → repository`; repository chỉ truy vấn bảng catalog; tồn kho lấy qua service inventory.
- Không đổi hành vi, template, JS, CSS, spec. Bảo toàn comment và docstring không liên quan.
- Tiền giữ `int` VND hoặc `Decimal`, không `float`.

## Ngoài phạm vi

- Refactor shopping, inventory, ordering sang ORM.
- `ObjectBase`/`ObjectCreate`/`Object` của 8 bảng và route thêm, sửa, xóa của catalog (PR khác, D5).
- Đổi DTO đầu ra sang Pydantic.

## Câu hỏi mở

- `[GD]` D3: đăng ký trang lỗi theo tên route qua `register_validation_page` trong `app/error/handlers.py`.

## Kết quả

Codex thực thi ngày 29/11/2026; Claude kiểm chứng lại code và tự chạy lại các lệnh.

- File: sửa `AGENTS.md`, `app/error/handlers.py`, `app/main.py`, `app/modules/catalog/{__init__,repository,router,schemas,service}.py`, `app/modules/shopping/service.py`, `tests/conftest.py`; tạo `app/modules/catalog/facade.py`, `app/modules/catalog/models/{__init__,taxonomy,product}.py`; xóa `app/modules/catalog/models.py`. Script kiểm tra `.artifact/check_catalog_validation.py` (bị gitignore).
- `grep -rn "text(" app/modules/catalog`: không còn kết quả.
- `tests/catalog tests/shopping`: 24 passed. Toàn bộ `tests`: **126 passed, 6 failed, 1 skipped**, khớp baseline (6 ca `test_uc03_*` do `sobieDB` thiếu cột `account_country`).
- Script `.artifact/check_catalog_validation.py`: `/products/abc`, `/san-pham/khac/<uuid>`, `/san-pham/danh-muc/abc`, `/phu-kien?nhom=khong-co` trả 404 `error.html` với đúng tiêu đề, thông báo, `Cache-Control: no-store`, `Referrer-Policy: strict-origin`; `POST /api/v1/shopping/cart/items` thiếu `quantity` vẫn trả JSON 422.
- Lệch plan nhỏ: `root` trong `app/main.py` nhận thêm `CatalogServiceDep` để truyền service cho `storefront_home`; `CatalogGroupParams` chuyển chuỗi bằng `UUID(...)` trước khi Pydantic kiểm tra, để giữ các dạng UUID mà URL cũ chấp nhận.
- Không sửa sơ đồ sequence vì tên phương thức service giữ nguyên và logic endpoint không đổi.
