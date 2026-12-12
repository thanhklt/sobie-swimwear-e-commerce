import asyncio
import re
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import cache, models, schemas
from app.modules.catalog import gallery_storage
from app.modules.catalog._hard_code_value import SIZES_BY_TYPE
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.repository import products as product_repository
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.repository import variants as variant_repository
from app.modules.catalog.services import _common
from app.modules.inventory import facade as inventory


# UC-14 Quản lý sản phẩm — Bước 1, tìm kiếm và lọc sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def list_staff_products(
    session_factory: Callable[[], AsyncSession],
    query: schemas.StaffProductListQuery,
) -> dict:
    filters = query.model_dump(exclude={"page"}, exclude_none=True)
    async with _common._read_session(session_factory) as db:
        items = await product_repository.read_products(db, filters, staff=True)
        categories = await taxonomy_repository.read_taxonomies(db, "categories")
    page, pages, window = _common._pagination(len(items), query.page, page_size=20)
    return {
        "items": items[window],
        "filters": filters,
        "categories": categories,
        "total": len(items),
        "pages": pages,
        "page": page,
        "staff": True,
    }


async def _require_product(
    db: AsyncSession, product_key: UUID, *, lock: bool = False,
) -> models.Product:
    product = await product_repository.read_a_product_by_key(db, product_key, lock=lock)
    if product is None:
        raise CatalogError("Không tìm thấy sản phẩm", 404)
    return product


async def _require_editable(
    db: AsyncSession, product_key: UUID, *, variants: list[dict] | None = None,
) -> None:
    if variants is None:
        variants = await variant_repository.read_variants_by_product_key(db, product_key)
    if await inventory.has_confirmed_receipt(db, [row["variant_key"] for row in variants]):
        raise CatalogError("Sản phẩm đã nhập kho. Bạn có thể sửa mô tả, danh mục, giá bán và trạng thái bán.", 409)


# UC-14 Quản lý sản phẩm — Bước 2–3, mở form tạo sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def get_new_product_page(session_factory: Callable[[], AsyncSession]) -> dict:
    async with _common._read_session(session_factory) as db:
        taxa = {
            "genders": await taxonomy_repository.read_taxonomies(db, "genders"),
            "categories": await taxonomy_repository.read_taxonomies(db, "categories"),
        }
        return {"taxa": taxa, "product": None, "locked": False, "sizes": (), "size_type": None}


# UC-14 Quản lý sản phẩm — Bước 3, tải khối size và giá theo danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def get_product_size_options(
    session_factory: Callable[[], AsyncSession],
    category_key: UUID | None,
) -> dict:
    if category_key is None:
        return {"sizes": (), "size_type": None}
    async with _common._read_session(session_factory) as db:
        category = await _common._require_taxonomy_item(db, "categories", category_key)
        return {
            "sizes": await allowed_sizes(db, category.category_size_type),
            "size_type": category.category_size_type,
        }


# UC-14 Quản lý sản phẩm — Luồng 2a, mở trang sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def get_product_editor(session_factory: Callable[[], AsyncSession], product_key: UUID) -> dict:
    async with _common._read_session(session_factory) as db:
        product = await _require_product(db, product_key)
        variants = await variant_repository.read_variants_by_product_key(db, product_key)
        category = await _common._require_taxonomy_item(db, "categories", product.product_category_key)
        taxa = await _common._taxonomies(db)
        sizes = await allowed_sizes(db, category.category_size_type)
        prices = {variant["variant_size_key"]: variant["variant_sell_price"] for variant in variants}
        taxa["sizes"] = [
            {"key": key, "name": name, "existing": key in prices, "price": prices.get(key)}
            for key, name in sizes.items()
        ]
        collections = await taxonomy_repository.read_products_taxonomies(db, "collections", [product_key])
        return {
            "product": product,
            "variants": variants,
            "gallery": await product_repository.read_galleries(db, product_key),
            "taxa": taxa,
            "product_collections": collections.get(product_key, []),
            "locked": await inventory.has_confirmed_receipt(db, [row["variant_key"] for row in variants]),
        }


async def _lock_unique_product_name(
    db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
) -> None:
    await taxonomy_repository.create_a_catalog_lock(db, "catalog.name.product")
    if await product_repository.read_a_product_by_name(db, name, exclude_key=exclude_key) is not None:
        message = "Tên sản phẩm đã tồn tại"
        raise CatalogError(message, 409, errors={"name": message})


# UC-14 Quản lý sản phẩm — Bước 4–6, tạo sản phẩm, biến thể có giá theo size và bộ ảnh (specs/use-cases/catalog/UC-14-manage-products.md)
async def create_product(session_factory: Callable[[], AsyncSession], body: schemas.ProductCreate) -> UUID:
    images = await gallery_storage.validate_images(body.gallery_image)
    async with _gallery_transaction(session_factory) as (db, attempted):
        await _common._lock_category_sizes(db)
        category = await _common._require_taxonomy_item(db, "categories", body.category_key)
        sizes = await allowed_sizes(db, category.category_size_type)
        selected = set(body.size_key)
        if category.category_size_type == "FREE" and not selected:
            if len(sizes) != 1:
                raise CatalogError("Thiếu size của danh mục", 409)
            selected = set(sizes)
        await _validate_selected_sizes(db, sizes, selected)
        prices = {
            key: price for key, price in body.sell_prices.items() if key in selected and price is not None
        }
        if missing_prices := selected - prices.keys():
            raise CatalogError(
                "Vui lòng nhập giá bán cho các size đã chọn",
                errors={f"sell_price_{key}": "Giá bán là bắt buộc" for key in missing_prices},
            )
        await _lock_unique_product_name(db, body.name)
        code = await product_repository.read_a_product_next_code(db)
        if code > 9999:
            raise CatalogError("Đã hết dải mã sản phẩm", 409)
        product_id = f"SP-{code:04d}"
        product_key = await product_repository.create_a_product(
            db,
            models.Product(
                product_id=product_id,
                product_name=body.name,
                product_description=body.description,
                product_gender_key=body.gender_key,
                product_category_key=body.category_key,
            ),
        )
        await _insert_variants(db, product_key, product_id, sizes, selected, prices)
        urls = await gallery_storage.upload_images(product_id, images, attempted)
        if urls:
            await product_repository.update_galleries(
                db, product_key, [(None, order, url) for order, url in enumerate(urls, 1)],
            )
    await cache.invalidate(cache.PRODUCTS)
    return product_key


# UC-14 Quản lý sản phẩm — Luồng 2a và E10, sửa thông tin sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def update_product(
    session_factory: Callable[[], AsyncSession],
    product_key: UUID, body: schemas.ProductUpdate,
) -> UUID:
    async with _common._write_transaction(session_factory) as db:
        await _common._lock_category_sizes(db)
        product = await _require_product(db, product_key, lock=True)
        changed = body.name != product.product_name or body.gender_key != product.product_gender_key
        changes = {"product_description": body.description}
        if changed:
            await _require_editable(db, product_key)
            await _lock_unique_product_name(db, body.name, exclude_key=product_key)
            changes.update(
                product_name=body.name,
                product_gender_key=body.gender_key,
            )
        if body.category_key != product.product_category_key:
            category = await _common._require_taxonomy_item(db, "categories", body.category_key)
            names = await variant_repository.read_sizes_for_variants(db, product_keys=[product_key])
            _common._check_size_type(category.category_size_type, names, field="category_key")
            changes["product_category_key"] = body.category_key
        product.sqlmodel_update(changes)
        await product_repository.update_a_product(db, product)
    await cache.invalidate(cache.PRODUCTS)
    return product_key


# UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
async def change_product_status(
    session_factory: Callable[[], AsyncSession],
    product_key: UUID, body: schemas.ProductStatusForm,
) -> None:
    async with _common._write_transaction(session_factory) as db:
        product = await _require_product(db, product_key, lock=True)
        product.sqlmodel_update({"product_status": body.status})
        await product_repository.update_a_product(db, product)
    await cache.invalidate(cache.PRODUCTS, cache.TAXA)


@asynccontextmanager
async def _gallery_transaction(
    session_factory: Callable[[], AsyncSession],
) -> AsyncIterator[tuple[AsyncSession, dict[str, str]]]:
    attempted: dict[str, str] = {}
    try:
        async with _common._write_transaction(session_factory) as db:
            yield db, attempted
    except (Exception, asyncio.CancelledError):
        # Một lỗi commit có thể đến sau khi PostgreSQL đã lưu giao dịch.
        await _remove_unused_gallery_images(session_factory, attempted)
        raise


async def _remove_unused_gallery_images(
    session_factory: Callable[[], AsyncSession],
    candidates: Mapping[str, str | None],
) -> None:
    managed = {url: write_id for url, write_id in candidates.items() if gallery_storage.is_managed_url(url)}
    if not managed:
        return
    try:
        async with _common._read_session(session_factory) as db:
            referenced = await product_repository.read_galleries_referenced_urls(db, managed)
    except CatalogError:
        _common._logger.warning("Chưa xác minh được tham chiếu của %d ảnh Gallery trên R2", len(managed))
        return
    for url in managed.keys() - referenced:
        await gallery_storage.delete_owned_image(url, managed[url])


# UC-14 Quản lý sản phẩm — Luồng 2d, cập nhật bộ ảnh và xếp chung ảnh đã lưu với ảnh mới (specs/use-cases/catalog/UC-14-manage-products.md)
async def replace_gallery(
    session_factory: Callable[[], AsyncSession],
    product_key: UUID, body: schemas.GalleryForm,
) -> None:
    uploads = await gallery_storage.validate_images(body.gallery_image)
    async with _gallery_transaction(session_factory) as (db, attempted):
        product = await _require_product(db, product_key, lock=True)
        await _require_editable(db, product_key)
        current = {
            image.gallery_key: image.gallery_url
            for image in await product_repository.read_galleries(db, product_key)
        }
        if not set(body.gallery_key).issubset(current):
            raise CatalogError("Ảnh không thuộc sản phẩm hoặc đã được thay đổi. Vui lòng tải lại.")
        if product.product_status == "ACTIVE" and current and not (body.gallery_key or uploads):
            raise CatalogError("Không thể xóa ảnh cuối cùng khi đang bán", 409)

        uploaded = await gallery_storage.upload_images(product.product_id, uploads, attempted)
        ordered_images: list[tuple[int, UUID | None, str]] = [
            (order, key, current[key]) for order, key in zip(body.order_no, body.gallery_key, strict=True)
        ]
        next_order = max(body.order_no, default=0) + 1
        upload_orders = body.upload_order_no or range(next_order, next_order + len(uploaded))
        ordered_images.extend((order, None, url) for order, url in zip(upload_orders, uploaded, strict=True))
        ordered_images.sort(key=lambda image: image[0])
        await product_repository.update_galleries(
            db, product_key, [(key, order, url) for order, (_, key, url) in enumerate(ordered_images, 1)],
        )
    await cache.invalidate(cache.PRODUCTS)
    removed = set(current.values()) - {url for _, _, url in ordered_images}
    await _remove_unused_gallery_images(session_factory, dict.fromkeys(removed))


# UC-15 Quản lý biến thể theo size — Main Flow, 5a, 5b, E1, E7; giá theo UC-16 E1 (specs/use-cases/catalog/UC-15-manage-variants.md)
async def create_variants(
    session_factory: Callable[[], AsyncSession],
    product_key: UUID, submission: schemas.VariantBatchSubmission,
) -> tuple[int, int, int]:
    selected = set(submission.size_key)
    async with _common._write_transaction(session_factory) as db:
        if selected:
            await _common._lock_category_sizes(db)
        product = await _require_product(db, product_key, lock=True)
        variants = await variant_repository.read_variants_by_product_key(db, product_key)
        current = {variant["variant_size_key"]: variant for variant in variants}
        sizes = {}
        if selected:
            category = await _common._require_taxonomy_item(db, "categories", product.product_category_key)
            sizes = await allowed_sizes(db, category.category_size_type)
            await _validate_selected_sizes(db, sizes, selected)
        new_sizes = selected - current.keys()
        skipped = len(selected) - len(new_sizes)
        body = schemas.VariantBatchForm.model_validate({
            "size_key": submission.size_key,
            "sell_prices": {
                str(key): price for key, price in submission.sell_prices.items() if key in selected or key in current
            },
        })
        new_prices = {key: price for key, price in body.sell_prices.items() if key in new_sizes and price is not None}
        errors = {f"sell_price_{key}": "Giá bán là bắt buộc" for key in new_sizes - new_prices.keys()}
        changed: dict[UUID, int] = {}
        for key, price in body.sell_prices.items():
            if key not in current:
                continue
            variant = current[key]
            current_price = variant["variant_sell_price"]
            if price is None and current_price is not None:
                errors[f"sell_price_{key}"] = "Giá bán không được để trống"
            elif price is not None and price != current_price:
                changed[variant["variant_key"]] = price
        if errors:
            raise CatalogError("Vui lòng kiểm tra lại giá bán", errors=errors)
        if not new_sizes and not changed:
            if not selected:
                message = "Vui lòng chọn ít nhất một size hoặc sửa giá"
                raise CatalogError(message, errors={"size_key": message})
            return 0, skipped, 0
        if new_sizes:
            await _require_editable(db, product_key, variants=variants)
            await _insert_variants(db, product_key, product.product_id, sizes, new_sizes, new_prices)
        if changed:
            await variant_repository.update_variants_prices(db, changed)
    await cache.invalidate(cache.PRODUCTS)
    return len(new_sizes), skipped, len(changed)


async def allowed_sizes(db: AsyncSession, size_type: schemas.SizeType) -> dict[UUID, str]:
    names = SIZES_BY_TYPE[size_type]
    sizes = await variant_repository.read_sizes_by_name(db, names)
    keys_by_name = {name: key for key, name in sizes.items()}
    return {keys_by_name[name]: name for name in names if name in keys_by_name}


async def _validate_selected_sizes(
    db: AsyncSession, sizes: dict[UUID, str], selected: set[UUID],
) -> None:
    if not selected:
        message = "Vui lòng chọn ít nhất một size"
        raise CatalogError(message, errors={"size_key": message})
    if selected.issubset(sizes):
        return
    known = {size["key"] for size in await taxonomy_repository.read_taxonomies(db, "sizes")}
    if not selected.issubset(known):
        raise CatalogError("Vui lòng kiểm tra lại danh sách size", 404)
    message = "Size đã chọn không thuộc loại size của danh mục"
    raise CatalogError(message, errors={"size_key": message})


async def _insert_variants(
    db: AsyncSession, product_key: UUID, product_id: str, sizes: dict[UUID, str], selected: set[UUID],
    prices: Mapping[UUID, int],
) -> None:
    variants = []
    for size_key in sorted(selected):
        # Bỏ dấu, viết hoa, chỉ giữ A-Z0-9: "Free size" -> "FREESIZE" (UC-15, dev chốt 10/12/2026).
        size_code = re.sub(r"[^A-Z0-9]", "", _common._fold_accents(sizes[size_key]).upper())
        sku = f"{product_id}-{size_code}"
        variants.append(models.Variant(
            variant_id=sku, variant_product_key=product_key, variant_size_key=size_key,
            variant_sell_price=prices[size_key],
        ))
    variant_ids = [variant.variant_id for variant in variants]
    seen = await variant_repository.read_variants_existing_ids(db, variant_ids)
    for sku in variant_ids:
        if sku in seen or len(sku) > 60 or not re.fullmatch(r"SP-[0-9]{4}-[A-Z0-9]+", sku):
            raise CatalogError(
                f"Mã SKU sinh ra ({sku}) đã tồn tại, không hợp lệ hoặc vượt quá độ dài tối đa "
                "60 ký tự. Vui lòng kiểm tra lại danh sách size.",
                409,
            )
        seen.add(sku)
    await variant_repository.create_variants(db, variants)
